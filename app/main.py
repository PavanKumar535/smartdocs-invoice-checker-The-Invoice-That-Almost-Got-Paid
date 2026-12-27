import hashlib, os, secrets
from datetime import datetime
from dotenv import load_dotenv
load_dotenv()
from fastapi import Depends, FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel
from sqlalchemy import JSON, Column, DateTime, Integer, LargeBinary, String, create_engine
from sqlalchemy.dialects.mysql import LONGBLOB
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, declarative_base
from .rules import validate, match, norm
from .extract import extract

engine = create_engine(os.environ["DATABASE_URL"], pool_pre_ping=True)
Base = declarative_base()
class Invoice(Base):
    __tablename__ = "invoices"
    id = Column(Integer, primary_key=True)
    filename = Column(String(255)); mime = Column(String(50))
    file = Column(LargeBinary().with_variant(LONGBLOB, "mysql"))
    hash = Column(String(64), index=True)
    data = Column(JSON); original = Column(JSON)
    status = Column(String(20), default="OPEN")
    approved_key = Column(String(255), unique=True)  # database blocks paying twice
class Audit(Base):
    __tablename__ = "audit_logs"
    id = Column(Integer, primary_key=True); invoice_id = Column(Integer, index=True)
    who = Column(String(50)); action = Column(String(20)); detail = Column(JSON)
    at = Column(DateTime, default=datetime.utcnow)
Base.metadata.create_all(engine)

def user(c: HTTPBasicCredentials = Depends(HTTPBasic())):
    ok = secrets.compare_digest(c.username.encode(), os.environ["CLERK_USER"].encode())
    ok &= secrets.compare_digest(c.password.encode(), os.environ["CLERK_PASS"].encode())
    if not ok: raise HTTPException(401, "Wrong login", {"WWW-Authenticate": "Basic"})
    return c.username
app = FastAPI(dependencies=[Depends(user)])
def db():
    with Session(engine) as s: yield s

def get(s, i):
    inv = s.get(Invoice, i)
    if not inv: raise HTTPException(404, "Not found")
    return inv

def view(s, inv):
    issues = validate(inv.data or {})
    dups = []
    for o in s.query(Invoice.id, Invoice.hash, Invoice.data, Invoice.status).filter(Invoice.id != inv.id, Invoice.status != "REJECTED"):
        m = match({**(inv.data or {}), "hash": inv.hash}, {**(o.data or {}), "hash": o.hash})
        if m: dups.append({"id": o.id, "kind": m[0], "reason": m[1], "status": o.status})
    status = inv.status
    if status == "OPEN":
        status = "DUPLICATE_FLAGGED" if dups else "NEEDS_REVIEW" if issues or (inv.data or {}).get("uncertain_fields") else "READY_FOR_APPROVAL"
    return {"id": inv.id, "filename": inv.filename, "data": inv.data, "original": inv.original, "status": status, "issues": issues, "duplicates": dups,
            "history": [{"who": a.who, "action": a.action, "detail": a.detail, "at": str(a.at)} for a in s.query(Audit).filter_by(invoice_id=inv.id)]}

def log(s, i, who, action, detail=None): s.add(Audit(invoice_id=i, who=who, action=action, detail=detail))

@app.get("/")
def home(): return FileResponse(os.path.join(os.path.dirname(__file__), "static/index.html"))

@app.post("/api/invoices")
def upload(file: UploadFile, who=Depends(user), s=Depends(db)):
    raw = file.file.read(10_000_001)
    mime = "application/pdf" if raw[:5] == b"%PDF-" else "image/png" if raw[:4] == b"\x89PNG" else "image/jpeg" if raw[:3] == b"\xff\xd8\xff" else None
    if not mime or len(raw) > 10_000_000: raise HTTPException(400, "Use a PDF, PNG or JPG under 10 MB")
    try: data, status = extract(raw, mime), "OPEN"
    except Exception as e: data, status = {"error": type(e).__name__}, "PROCESSING_FAILED"
    inv = Invoice(filename=os.path.basename(file.filename or "file")[:255], mime=mime, file=raw, hash=hashlib.sha256(raw).hexdigest(), data=data, original=data, status=status)
    s.add(inv); s.flush(); log(s, inv.id, who, "UPLOAD"); s.commit()
    return view(s, inv)

@app.get("/api/invoices")
def all_invoices(s=Depends(db)): return [view(s, i) for i in s.query(Invoice).order_by(Invoice.id.desc())]

@app.get("/api/invoices/{i}/file")
def original_file(i: int, s=Depends(db)):
    inv = get(s, i)
    return Response(inv.file, media_type=inv.mime, headers={"X-Content-Type-Options": "nosniff"})

@app.put("/api/invoices/{i}")
def correct(i: int, data: dict, who=Depends(user), s=Depends(db)):
    inv = get(s, i)
    if inv.status in ("APPROVED", "REJECTED"): raise HTTPException(409, "Already closed")
    items = data.get("items") or []
    if not isinstance(items, list) or not all(isinstance(x, dict) for x in items): raise HTTPException(422, "Bad items")
    log(s, i, who, "CORRECT", {"before": inv.data, "after": data})
    inv.data, inv.status = data, "OPEN"; s.commit()
    return view(s, inv)

class Decision(BaseModel):
    approve: bool
    confirmed: bool = False
    comment: str = ""

@app.post("/api/invoices/{i}/decision")
def decide(i: int, d: Decision, who=Depends(user), s=Depends(db)):
    inv = get(s, i); v = view(s, inv)
    if inv.status in ("APPROVED", "REJECTED"): raise HTTPException(409, "Already closed")
    note = d.comment.strip()
    if not d.approve:
        if not note: raise HTTPException(422, "Write a reason")
        inv.status = "REJECTED"
    else:
        if inv.status == "PROCESSING_FAILED" or v["issues"]: raise HTTPException(409, "Fix all issues first")
        if any(x["kind"] == "EXACT" for x in v["duplicates"]): raise HTTPException(409, "Duplicate: cannot approve")
        if not d.confirmed: raise HTTPException(422, "Tick the check box")
        if (v["duplicates"] or inv.data.get("uncertain_fields")) and not note: raise HTTPException(422, "Write what you checked")
        inv.status = "APPROVED"
        inv.approved_key = f"{norm(inv.data['vendor_name'])}|{norm(inv.data['invoice_number'])}"[:255]
    log(s, i, who, inv.status, {"comment": note})
    try: s.commit()
    except IntegrityError: s.rollback(); raise HTTPException(409, "This invoice number is already approved")
    return view(s, inv)
