import io
import os
import re
from datetime import date
from decimal import Decimal, InvalidOperation

TOL = Decimal("0.02")
# Laplacian variance threshold calibrated against synthetic scans (sharp PNGs: 424–604,
# rotated q=60 JPEG: 462, blurred q=40 JPEG 5_blurry.jpg: 113). Configurable via env var.
BLUR_THRESHOLD = float(os.getenv("BLUR_THRESHOLD", "200"))


def check_image_quality(raw: bytes, mime: str):
    """Measure grayscale Laplacian edge variance for PNG/JPEG scans using Pillow.

    Returns dict {sharpness, threshold, blurry} or None for PDFs / unreadable bytes.
    """
    if not raw or mime not in ("image/png", "image/jpeg"):
        return None
    try:
        from PIL import Image, ImageFilter, ImageStat

        im = Image.open(io.BytesIO(raw)).convert("L")
        im.thumbnail((900, 900))
        edges = im.filter(ImageFilter.Kernel((3, 3), [0, 1, 0, 1, -4, 1, 0, 1, 0], scale=1, offset=128))
        score = round(float(ImageStat.Stat(edges).var[0]), 2)
        return {"sharpness": score, "threshold": BLUR_THRESHOLD, "blurry": score < BLUR_THRESHOLD}
    except Exception:
        return None

# Accept optional sign, optional single currency symbol/code, and either:
# - plain digits: 1500, 1500.00
# - international grouping: 1,500.00 or 1,234,567.89
# - Indian grouping: 1,50,000.00
_MONEY_RE = re.compile(
    r"^(?P<sign1>-)?\s*(?:(?:[₹$£€]|USD|GBP|EUR|INR)\s*)?(?P<sign2>-)?\s*"
    r"(?P<num>\d+(?:\.\d+)?|\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d{1,2}(?:,\d{2})*,\d{3}(?:\.\d+)?)$",
    re.IGNORECASE,
)


def dec(v):
    """Parse printed money/number strings safely without mutating source data.

    Supports common currency symbols (₹, $, £, €), ISO codes (INR, USD, GBP, EUR),
    and comma thousands separators. Rejects ambiguous formats like '100,50' or '12.34.56'.
    """
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, Decimal)):
        d = Decimal(v)
        return d if d.is_finite() else None
    if isinstance(v, float):
        try:
            d = Decimal(str(v))
            return d if d.is_finite() else None
        except InvalidOperation:
            return None

    s = str(v).strip()
    if not s:
        return None
    m = _MONEY_RE.fullmatch(s)
    if not m or (m.group("sign1") and m.group("sign2")):
        return None

    num = m.group("num").replace(",", "")
    sign = "-" if (m.group("sign1") or m.group("sign2")) else ""
    try:
        d = Decimal(sign + num)
        return d if d.is_finite() else None
    except InvalidOperation:
        return None


def norm(s):
    return re.sub(r"[^a-z0-9]", "", str(s or "").lower())


def uncertain_list(d):
    """Return AI uncertain_fields as a safe list of non-empty strings."""
    raw = (d or {}).get("uncertain_fields")
    if not isinstance(raw, list):
        return []
    return [str(x).strip() for x in raw if str(x).strip()]


def validate(d):
    d = d if isinstance(d, dict) else {}
    out = []

    def add(sev, field, msg):
        out.append({"severity": sev, "field": field, "message": msg})

    for f in ("vendor_name", "invoice_number", "invoice_date"):
        if not d.get(f) or not str(d.get(f)).strip():
            add("HIGH", f, "Missing value. Check the invoice and type it.")

    raw_total = d.get("total")
    if raw_total is None or str(raw_total).strip() == "":
        add("HIGH", "total", "Missing value. Check the invoice and type it.")

    dates = {}
    for f in ("invoice_date", "due_date"):
        raw = d.get(f)
        if raw is not None and str(raw).strip() != "":
            if not isinstance(raw, str):
                add("HIGH", f, "Invalid date. Use YYYY-MM-DD.")
                continue
            try:
                dates[f] = date.fromisoformat(raw.strip())
            except ValueError:
                add("HIGH", f, "Invalid date. Use YYYY-MM-DD.")

    inv, due = dates.get("invoice_date"), dates.get("due_date")
    if inv and inv > date.today():
        add("MEDIUM", "invoice_date", "Date is in the future.")
    if inv and due and due < inv:
        add("MEDIUM", "due_date", "Due date is before invoice date.")

    lines = d.get("items") or []
    if not isinstance(lines, list) or not lines:
        add("HIGH", "items", "No line items.")
        lines = []

    total_lines, complete = Decimal(0), bool(lines)
    for i, it in enumerate(lines, 1):
        if not isinstance(it, dict):
            add("HIGH", f"line {i}", "Line item format is invalid.")
            complete = False
            continue
        q, p, t = (dec(it.get(k)) for k in ("quantity", "unit_price", "line_total"))
        if None in (q, p, t):
            add("HIGH", f"line {i}", "Quantity, price or total is missing or not a number.")
            complete = False
            continue
        total_lines += t
        if abs(q * p - t) > TOL:
            add("HIGH", f"line {i}", f"{q} x {p} = {q * p}, but invoice says {t}.")

    sub, tax, disc, total = (dec(d.get(k)) for k in ("subtotal", "tax", "discount", "total"))
    for name, v in (("subtotal", sub), ("tax", tax)):
        if v is None:
            add("MEDIUM", name, "Missing or invalid value. Type 0 if there is none.")

    if d.get("discount") not in (None, "") and disc is None:
        add("MEDIUM", "discount", "Discount is not a valid number.")

    if complete and sub is not None and abs(total_lines - sub) > TOL:
        add("HIGH", "subtotal", f"Lines add to {total_lines}, but subtotal is {sub}.")

    if raw_total is not None and str(raw_total).strip() != "" and total is None:
        add("HIGH", "total", "Not a valid number.")
    elif total is not None and total <= 0:
        add("HIGH", "total", "Total must be more than 0.")

    if None not in (sub, tax, total):
        exp = sub + tax - (disc or Decimal(0))
        if abs(exp - total) > TOL:
            add("HIGH", "total", f"Subtotal + tax - discount = {exp}, but total is {total}.")

    return out


def match(a, b):
    """Return (kind, reason) if invoice b may be the same as a."""
    if a.get("hash") and a.get("hash") == b.get("hash"):
        return "EXACT", "Same file"
    same_vendor = norm(a.get("vendor_name")) == norm(b.get("vendor_name")) != ""
    na, nb = norm(a.get("invoice_number")), norm(b.get("invoice_number"))
    if same_vendor and na and na == nb:
        return "EXACT", "Same vendor and invoice number"
    t = dec(a.get("total"))
    if t is not None and t == dec(b.get("total")):
        if na and na == nb:
            return "POTENTIAL", "Same number and total"
        if same_vendor and a.get("invoice_date") and a.get("invoice_date") == b.get("invoice_date"):
            return "POTENTIAL", "Same vendor, date and total"
    return None
