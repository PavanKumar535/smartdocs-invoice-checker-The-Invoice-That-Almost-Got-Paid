import re
from datetime import date
from decimal import Decimal, InvalidOperation
TOL = Decimal("0.02")

def dec(v):
    try:
        d = Decimal(str(v).replace(",", "").strip())
        return d if d.is_finite() else None
    except InvalidOperation:
        return None

def norm(s):
    return re.sub(r"[^a-z0-9]", "", str(s or "").lower())

def validate(d):
    out = []
    def add(sev, field, msg): out.append({"severity": sev, "field": field, "message": msg})
    for f in ("vendor_name", "invoice_number", "invoice_date", "total"):
        if not d.get(f): add("HIGH", f, "Missing value. Check the invoice and type it.")
    dates = {}
    for f in ("invoice_date", "due_date"):
        if d.get(f):
            try: dates[f] = date.fromisoformat(d[f])
            except (ValueError, TypeError): add("HIGH", f, "Invalid date. Use YYYY-MM-DD.")
    inv, due = dates.get("invoice_date"), dates.get("due_date")
    if inv and inv > date.today(): add("MEDIUM", "invoice_date", "Date is in the future.")
    if inv and due and due < inv: add("MEDIUM", "due_date", "Due date is before invoice date.")
    lines = d.get("items") or []
    if not lines: add("HIGH", "items", "No line items.")
    total_lines, complete = Decimal(0), bool(lines)
    for i, it in enumerate(lines, 1):
        q, p, t = (dec(it.get(k)) for k in ("quantity", "unit_price", "line_total"))
        if None in (q, p, t):
            add("HIGH", f"line {i}", "Quantity, price or total is missing or not a number."); complete = False
            continue
        total_lines += t
        if abs(q * p - t) > TOL: add("HIGH", f"line {i}", f"{q} x {p} = {q*p}, but invoice says {t}.")
    sub, tax, disc, total = (dec(d.get(k)) for k in ("subtotal", "tax", "discount", "total"))
    for name, v in (("subtotal", sub), ("tax", tax)):
        if v is None: add("MEDIUM", name, "Missing value. Type 0 if there is none.")
    if complete and sub is not None and abs(total_lines - sub) > TOL:
        add("HIGH", "subtotal", f"Lines add to {total_lines}, but subtotal is {sub}.")
    if total is not None and total <= 0: add("HIGH", "total", "Total must be more than 0.")
    if d.get("total") and total is None: add("HIGH", "total", "Not a number.")
    if None not in (sub, tax, total):
        exp = sub + tax - (disc or 0)
        if abs(exp - total) > TOL: add("HIGH", "total", f"Subtotal + tax - discount = {exp}, but total is {total}.")
    return out

def match(a, b):
    """Return (kind, reason) if invoice b may be the same as a."""
    if a["hash"] == b["hash"]: return "EXACT", "Same file"
    same_vendor = norm(a.get("vendor_name")) == norm(b.get("vendor_name")) != ""
    na, nb = norm(a.get("invoice_number")), norm(b.get("invoice_number"))
    if same_vendor and na and na == nb: return "EXACT", "Same vendor and invoice number"
    t = dec(a.get("total"))
    if t is not None and t == dec(b.get("total")):
        if na and na == nb: return "POTENTIAL", "Same number and total"
        if same_vendor and a.get("invoice_date") == b.get("invoice_date"): return "POTENTIAL", "Same vendor, date and total"
