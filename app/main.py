import base64
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import hmac
import json
import os
import re
import secrets

from dotenv import load_dotenv
load_dotenv()

from fastapi import Depends, FastAPI, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel
from sqlalchemy import JSON, Column, DateTime, Integer, LargeBinary, String, create_engine
from sqlalchemy.dialects.mysql import LONGBLOB
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, declarative_base, defer

from .demo_seed import get_demo_file, list_demo_invoices
from .extract import current_model, extract, is_mock_mode
from .rules import check_image_quality, match, norm, uncertain_list, validate


def utc_now():
    return datetime.now(timezone.utc)


def _normalize_db_url(url: str) -> str:
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+psycopg2://", 1)
    if url.startswith("postgresql://") and "+psycopg" not in url:
        return url.replace("postgresql://", "postgresql+psycopg2://", 1)
    return url


def _demo_enabled() -> bool:
    return os.getenv("DEMO_ENABLED", "1").strip() == "1"


SESSION_COOKIE = "smartdocs_session"
_SESSION_SECRET = os.getenv("SESSION_SECRET", "").strip() or secrets.token_hex(32)

db_url = _normalize_db_url(os.environ["DATABASE_URL"])
connect_args = {"check_same_thread": False} if db_url.startswith("sqlite") else {}
engine = create_engine(db_url, pool_pre_ping=True, connect_args=connect_args)
Base = declarative_base()


class Invoice(Base):
    __tablename__ = "invoices"
    id = Column(Integer, primary_key=True)
    filename = Column(String(255))
    mime = Column(String(50))
    file = Column(LargeBinary().with_variant(LONGBLOB, "mysql"))
    hash = Column(String(64), index=True)
    data = Column(JSON)
    original = Column(JSON)
    status = Column(String(20), default="OPEN")
    approved_key = Column(String(255), unique=True)  # DB constraint blocks double approval
    created_at = Column(DateTime(timezone=True), default=utc_now)


class Audit(Base):
    __tablename__ = "audit_logs"
    id = Column(Integer, primary_key=True)
    invoice_id = Column(Integer, index=True)
    who = Column(String(50))
    action = Column(String(20))
    detail = Column(JSON)
    at = Column(DateTime(timezone=True), default=utc_now)


Base.metadata.create_all(engine)

basic_scheme = HTTPBasic(auto_error=False)


def _sign_session(role: str, user: str) -> str:
    payload = base64.urlsafe_b64encode(json.dumps({"r": role, "u": user}).encode()).decode()
    sig = hmac.new(_SESSION_SECRET.encode(), payload.encode(), hashlib.sha256).hexdigest()
    return f"{payload}.{sig}"


def _verify_session(token: str):
    if not token or "." not in token:
        return None
    payload, sig = token.rsplit(".", 1)
    expected = hmac.new(_SESSION_SECRET.encode(), payload.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected):
        return None
    try:
        data = json.loads(base64.urlsafe_b64decode(payload.encode()).decode())
        role, who = data.get("r"), data.get("u")
        if role not in ("clerk", "demo") or not who:
            return None
        if role == "demo" and not _demo_enabled():
            return None
        return {"role": role, "user": str(who)}
    except Exception:
        return None


def _check_basic_creds(username: str, password: str) -> bool:
    ok = secrets.compare_digest(username.encode(), os.environ["CLERK_USER"].encode())
    ok &= secrets.compare_digest(password.encode(), os.environ["CLERK_PASS"].encode())
    return ok


def _current_identity(request: Request, creds: HTTPBasicCredentials = Depends(basic_scheme)):
    if creds is not None:
        if _check_basic_creds(creds.username, creds.password):
            return {"role": "clerk", "user": creds.username}
        raise HTTPException(401, "Wrong login", {"WWW-Authenticate": "Basic"})
    cookie_id = _verify_session(request.cookies.get(SESSION_COOKIE, ""))
    if cookie_id:
        return cookie_id
    return None


def require_viewer(identity=Depends(_current_identity)):
    if not identity:
        raise HTTPException(401, "Authentication required", {"WWW-Authenticate": "Basic"})
    return identity


def require_clerk(identity=Depends(_current_identity)):
    if not identity:
        raise HTTPException(401, "Authentication required", {"WWW-Authenticate": "Basic"})
    if identity["role"] != "clerk":
        raise HTTPException(403, "Demo mode is read-only. Sign in as a clerk to upload, edit, or approve invoices.")
    return identity["user"]


app = FastAPI(title="SmartDocs Invoice Checker")


def db():
    with Session(engine) as s:
        yield s


def get_invoice(s: Session, i: int) -> Invoice:
    inv = s.get(Invoice, i)
    if not inv:
        raise HTTPException(404, "Not found")
    return inv


def _safe_data(raw) -> dict:
    return raw if isinstance(raw, dict) else {}


def _safe_filename(name: str) -> str:
    base = os.path.basename(name or "invoice")
    return re.sub(r"[^A-Za-z0-9._-]", "_", base)[:120] or "invoice"


def _build_view(inv: Invoice, others: list, history: list) -> dict:
    data = _safe_data(inv.data)
    original = _safe_data(inv.original)
    issues = validate(data) if inv.status != "PROCESSING_FAILED" else [
        {"severity": "HIGH", "field": "extraction", "message": "AI could not read this invoice. Enter values manually or reject."}
    ]

    dups = []
    cur = {**data, "hash": inv.hash}
    for o in others:
        if o.id == inv.id or o.status == "REJECTED":
            continue
        m = match(cur, {**_safe_data(o.data), "hash": o.hash})
        if m:
            dups.append({"id": o.id, "kind": m[0], "reason": m[1], "status": o.status})

    status = inv.status
    if status == "OPEN":
        if dups:
            status = "DUPLICATE_FLAGGED"
        elif issues or uncertain_list(data):
            status = "NEEDS_REVIEW"
        else:
            status = "READY_FOR_APPROVAL"

    return {
        "id": inv.id,
        "filename": inv.filename,
        "mime": inv.mime,
        "data": data,
        "original": original,
        "status": status,
        "stored_status": inv.status,
        "issues": issues,
        "uncertain_fields": uncertain_list(data),
        "duplicates": dups,
        "demo": False,
        "created_at": str(inv.created_at) if inv.created_at else None,
        "history": [
            {"who": a.who, "action": a.action, "detail": a.detail, "at": str(a.at)}
            for a in history
        ],
    }


def view(s: Session, inv: Invoice) -> dict:
    others = (
        s.query(Invoice.id, Invoice.hash, Invoice.data, Invoice.status)
        .filter(Invoice.id != inv.id, Invoice.status != "REJECTED")
        .all()
    )
    history = s.query(Audit).filter_by(invoice_id=inv.id).order_by(Audit.id.asc()).all()
    return _build_view(inv, others, history)


def log(s: Session, i: int, who: str, action: str, detail=None):
    s.add(Audit(invoice_id=i, who=who, action=action, detail=detail))


def _set_cookie(resp: Response, request: Request, role: str, username: str):
    is_https = request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https"
    resp.set_cookie(
        SESSION_COOKIE,
        _sign_session(role, username),
        httponly=True,
        samesite="lax",
        secure=is_https,
        max_age=60 * 60 * 8,
    )


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def home():
    return FileResponse(os.path.join(os.path.dirname(__file__), "static/index.html"))


@app.get("/api/session")
def session_info(identity=Depends(_current_identity)):
    return {
        "authenticated": identity is not None,
        "role": identity["role"] if identity else None,
        "user": identity["user"] if identity else None,
        "demo_enabled": _demo_enabled(),
        "mock_ai": is_mock_mode(),
        "model": "mock" if is_mock_mode() else current_model(),
    }


class LoginPayload(BaseModel):
    username: str
    password: str


@app.post("/api/auth/login")
def login(payload: LoginPayload, request: Request):
    if not _check_basic_creds(payload.username, payload.password):
        raise HTTPException(401, "Invalid clerk username or password")
    resp = JSONResponse({"ok": True, "role": "clerk", "user": payload.username})
    _set_cookie(resp, request, "clerk", payload.username)
    return resp


@app.post("/api/auth/logout")
def logout():
    resp = JSONResponse({"ok": True})
    resp.delete_cookie(SESSION_COOKIE)
    return resp


@app.post("/api/demo/start")
def start_demo(request: Request):
    if not _demo_enabled():
        raise HTTPException(403, "Demo mode is disabled on this server")
    resp = JSONResponse({"ok": True, "role": "demo", "user": "demo-reviewer"})
    _set_cookie(resp, request, "demo", "demo-reviewer")
    return resp


@app.get("/api/meta")
def meta(identity=Depends(require_viewer)):
    return {
        "user": identity["user"],
        "role": identity["role"],
        "demo_mode": identity["role"] == "demo",
        "mock_ai": is_mock_mode(),
        "model": "mock" if is_mock_mode() else current_model(),
    }


@app.post("/api/invoices")
def upload(file: UploadFile, who=Depends(require_clerk), s=Depends(db)):
    raw = file.file.read(10_000_001)
    mime = (
        "application/pdf" if raw[:5] == b"%PDF-"
        else "image/png" if raw[:4] == b"\x89PNG"
        else "image/jpeg" if raw[:3] == b"\xff\xd8\xff"
        else None
    )
    if not mime or len(raw) > 10_000_000:
        raise HTTPException(400, "Use a PDF, PNG or JPG under 10 MB")

    try:
        data, status = extract(raw, mime), "OPEN"
    except RuntimeError as e:
        if str(e) == "MissingAPIKey":
            data = {"error": "MissingAPIKey", "error_detail": "GEMINI_API_KEY is not configured on the server."}
        else:
            data = {"error": type(e).__name__, "error_detail": "AI extraction failed."}
        status = "PROCESSING_FAILED"
    except Exception as e:
        data = {"error": type(e).__name__, "error_detail": "AI could not read this file. Try again, enter values manually, or reject."}
        status = "PROCESSING_FAILED"

    # Deterministic image sharpness check (catches blurry scans even if AI does not self-flag)
    quality = check_image_quality(raw, mime)
    if quality is not None:
        data["image_quality"] = quality
        if quality["blurry"]:
            cur_unsure = uncertain_list(data)
            if "image_quality (blurry scan)" not in cur_unsure:
                cur_unsure.append("image_quality (blurry scan)")
            data["uncertain_fields"] = cur_unsure

    inv = Invoice(
        filename=os.path.basename(file.filename or "file")[:255],
        mime=mime,
        file=raw,
        hash=hashlib.sha256(raw).hexdigest(),
        data=data,
        original=data,
        status=status,
    )
    s.add(inv)
    s.flush()
    log(s, inv.id, who, "UPLOAD", {
        "filename": inv.filename,
        "extraction_status": status,
        "mock": bool(data.get("mock")),
        "image_quality": quality,
    })
    s.commit()
    return view(s, inv)


@app.get("/api/invoices")
def all_invoices(identity=Depends(require_viewer), s=Depends(db)):
    if identity["role"] == "demo":
        return list_demo_invoices()
    # Load invoices once (deferring raw file BLOB) and all audit logs once -> 2 queries total
    invoices = (
        s.query(Invoice)
        .options(defer(Invoice.file))
        .order_by(Invoice.id.desc())
        .all()
    )
    history_map = defaultdict(list)
    for a in s.query(Audit).order_by(Audit.id.asc()).all():
        history_map[a.invoice_id].append(a)
    active = [inv for inv in invoices if inv.status != "REJECTED"]
    return [_build_view(inv, active, history_map[inv.id]) for inv in invoices]


@app.get("/api/invoices/{i}/file")
def original_file(i: int, identity=Depends(require_viewer), s=Depends(db)):
    if identity["role"] == "demo":
        found = get_demo_file(i)
        if not found:
            raise HTTPException(404, "Not found")
        fname, mime, raw = found
        safe = _safe_filename(fname)
        return Response(
            raw,
            media_type=mime,
            headers={
                "X-Content-Type-Options": "nosniff",
                "Content-Disposition": f'inline; filename="{safe}"',
            },
        )
    inv = get_invoice(s, i)
    safe = _safe_filename(inv.filename)
    return Response(
        inv.file,
        media_type=inv.mime,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Content-Disposition": f'inline; filename="{safe}"',
        },
    )


@app.put("/api/invoices/{i}")
def correct(i: int, data: dict, who=Depends(require_clerk), s=Depends(db)):
    inv = get_invoice(s, i)
    if inv.status in ("APPROVED", "REJECTED"):
        raise HTTPException(409, "Already closed")
    if not isinstance(data, dict):
        raise HTTPException(422, "Invalid payload")
    items = data.get("items") or []
    if not isinstance(items, list) or not all(isinstance(x, dict) for x in items):
        raise HTTPException(422, "Bad items")

    cleaned = {k: v for k, v in data.items() if k not in ("error", "error_detail")}
    orig = _safe_data(inv.original)
    if orig.get("mock"):
        cleaned["mock"] = True
    if orig.get("image_quality"):
        cleaned["image_quality"] = orig["image_quality"]
    log(s, i, who, "CORRECT", {"before": inv.data, "after": cleaned})
    inv.data = cleaned
    inv.status = "OPEN"
    s.commit()
    return view(s, inv)


class Decision(BaseModel):
    approve: bool
    confirmed: bool = False
    comment: str = ""


@app.post("/api/invoices/{i}/decision")
def decide(i: int, d: Decision, who=Depends(require_clerk), s=Depends(db)):
    inv = get_invoice(s, i)
    v = view(s, inv)
    if inv.status in ("APPROVED", "REJECTED"):
        raise HTTPException(409, "Already closed")

    note = d.comment.strip()
    data = _safe_data(inv.data)

    if not d.approve:
        if not note:
            raise HTTPException(422, "Write a reason")
        inv.status = "REJECTED"
    else:
        if inv.status == "PROCESSING_FAILED" or v["issues"]:
            raise HTTPException(409, "Fix all issues first")
        if any(x["kind"] == "EXACT" for x in v["duplicates"]):
            raise HTTPException(409, "Duplicate: cannot approve")
        vendor = norm(data.get("vendor_name"))
        number = norm(data.get("invoice_number"))
        if not vendor or not number:
            raise HTTPException(409, "Vendor and invoice number are required")
        if not d.confirmed:
            raise HTTPException(422, "Tick the check box")
        if (v["duplicates"] or uncertain_list(data)) and not note:
            raise HTTPException(422, "Write what you checked")
        inv.status = "APPROVED"
        inv.approved_key = f"{vendor}|{number}"[:255]

    log(s, i, who, inv.status, {"comment": note})
    try:
        s.commit()
    except IntegrityError:
        s.rollback()
        raise HTTPException(409, "This invoice number is already approved")
    return view(s, inv)
