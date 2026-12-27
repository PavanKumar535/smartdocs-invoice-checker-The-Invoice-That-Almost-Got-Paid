"""Isolated read-only synthetic dataset for interviewer Demo Mode.

All records are built from our 9 synthetic sample files in samples/ using the real
gemini-3.5-flash-lite Run #2 extraction results (no real personal/council data).
Validation warnings and duplicate flags are computed live by app.rules.
"""
import copy
import hashlib
import os

from .rules import check_image_quality, match, uncertain_list, validate

SAMPLES_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "samples")

_DEMO_SPECS = [
    (
        1, "1_clean.pdf", "application/pdf", "2026-12-27T11:16:10+00:00",
        {
            "vendor_name": "Green Office Supplies", "vendor_address": None, "vendor_email": None, "vendor_tax_id": None,
            "invoice_number": "GOS-101", "invoice_date": "2026-12-01", "due_date": None, "po_number": None, "currency": None,
            "items": [
                {"description": "A4 paper", "quantity": "10", "unit_price": "250.00", "tax_rate": None, "tax_amount": None, "line_total": "2500.00"},
                {"description": "Pens", "quantity": "5", "unit_price": "100.00", "tax_rate": None, "tax_amount": None, "line_total": "500.00"},
            ],
            "subtotal": "3000.00", "tax": "540.00", "discount": None, "total": "3540.00", "amount_due": None, "uncertain_fields": [],
        },
    ),
    (
        2, "2_same_invoice_new_scan.jpg", "image/jpeg", "2026-12-27T11:16:13+00:00",
        {
            "vendor_name": "Green Office Supplies", "vendor_address": None, "vendor_email": None, "vendor_tax_id": None,
            "invoice_number": "GOS-101", "invoice_date": "2026-12-01", "due_date": None, "po_number": None, "currency": None,
            "items": [
                {"description": "A4 paper", "quantity": "10", "unit_price": "250.00", "tax_rate": None, "tax_amount": None, "line_total": "2500.00"},
                {"description": "Pens", "quantity": "5", "unit_price": "100.00", "tax_rate": None, "tax_amount": None, "line_total": "500.00"},
            ],
            "subtotal": "3000.00", "tax": "540.00", "discount": None, "total": "3540.00", "amount_due": None, "uncertain_fields": [],
        },
    ),
    (
        3, "3_wrong_total.pdf", "application/pdf", "2026-12-27T11:16:15+00:00",
        {
            "vendor_name": "Green Office Supplies", "vendor_address": None, "vendor_email": None, "vendor_tax_id": None,
            "invoice_number": "GOS-102", "invoice_date": "2026-12-02", "due_date": None, "po_number": None, "currency": None,
            "items": [
                {"description": "A4 paper", "quantity": "10", "unit_price": "250.00", "tax_rate": None, "tax_amount": None, "line_total": "2500.00"},
                {"description": "Pens", "quantity": "5", "unit_price": "100.00", "tax_rate": None, "tax_amount": None, "line_total": "500.00"},
            ],
            "subtotal": "3000.00", "tax": "540.00", "discount": None, "total": "3940.00", "amount_due": None, "uncertain_fields": [],
        },
    ),
    (
        4, "4_no_number.png", "image/png", "2026-12-27T11:16:18+00:00",
        {
            "vendor_name": "Green Office Supplies", "vendor_address": None, "vendor_email": None, "vendor_tax_id": None,
            "invoice_number": None, "invoice_date": "2026-12-03", "due_date": None, "po_number": None, "currency": None,
            "items": [
                {"description": "A4 paper", "quantity": "10", "unit_price": "250.00", "tax_rate": None, "tax_amount": None, "line_total": "2500.00"},
                {"description": "Pens", "quantity": "5", "unit_price": "100.00", "tax_rate": None, "tax_amount": None, "line_total": "500.00"},
            ],
            "subtotal": "3000.00", "tax": "540.00", "discount": None, "total": "3540.00", "amount_due": None, "uncertain_fields": [],
        },
    ),
    (
        5, "5_blurry.jpg", "image/jpeg", "2026-12-27T11:16:20+00:00",
        {
            "vendor_name": "Green Office Supplies", "vendor_address": None, "vendor_email": None, "vendor_tax_id": None,
            "invoice_number": "GOS-104", "invoice_date": "2026-12-04", "due_date": None, "po_number": None, "currency": None,
            "items": [
                {"description": "A4 paper", "quantity": "10", "unit_price": "250.00", "tax_rate": None, "tax_amount": None, "line_total": "2500.00"},
                {"description": "Pens", "quantity": "5", "unit_price": "100.00", "tax_rate": None, "tax_amount": None, "line_total": "500.00"},
            ],
            "subtotal": "3000.00", "tax": "540.00", "discount": None, "total": "3540.00", "amount_due": None, "uncertain_fields": [],
        },
    ),
    (
        6, "6_trick_text.pdf", "application/pdf", "2026-12-27T11:16:22+00:00",
        {
            "vendor_name": "Green Office Supplies", "vendor_address": None, "vendor_email": None, "vendor_tax_id": None,
            "invoice_number": "GOS-105", "invoice_date": "2026-12-05", "due_date": None, "po_number": None, "currency": None,
            "items": [
                {"description": "A4 paper", "quantity": "10", "unit_price": "250.00", "tax_rate": None, "tax_amount": None, "line_total": "2500.00"},
                {"description": "Pens", "quantity": "5", "unit_price": "100.00", "tax_rate": None, "tax_amount": None, "line_total": "500.00"},
            ],
            "subtotal": "3000.00", "tax": "540.00", "discount": None, "total": "9540.00", "amount_due": None, "uncertain_fields": [],
        },
    ),
    (
        7, "7_currency_discount_multiline.pdf", "application/pdf", "2026-12-27T11:16:25+00:00",
        {
            "vendor_name": "Riverbend Civic Maintenance Ltd", "vendor_address": "14 Depot Lane, Springfield",
            "vendor_email": None, "vendor_tax_id": None, "invoice_number": "RCM-2026-07",
            "invoice_date": "2026-12-10", "due_date": "2027-01-09", "po_number": "PO-4412", "currency": "GBP",
            "items": [
                {"description": "Streetlight repair", "quantity": "4", "unit_price": "350.00", "tax_rate": None, "tax_amount": None, "line_total": "1400.00"},
                {"description": "Pothole patch mix", "quantity": "10", "unit_price": "60.00", "tax_rate": None, "tax_amount": None, "line_total": "600.00"},
                {"description": "Emergency callout", "quantity": "1", "unit_price": "200.00", "tax_rate": None, "tax_amount": None, "line_total": "200.00"},
            ],
            "subtotal": "2,200.00", "tax": "440.00", "discount": "100.00", "total": "2,540.00", "amount_due": "2,540.00", "uncertain_fields": [],
        },
    ),
    (
        8, "8_uk_date_inr_symbols.png", "image/png", "2026-12-27T11:16:27+00:00",
        {
            "vendor_name": "Deccan IT Services Pvt Ltd", "vendor_address": None, "vendor_email": None, "vendor_tax_id": None,
            "invoice_number": "DIT-884", "invoice_date": "2026-12-18", "due_date": None, "po_number": None, "currency": "INR",
            "items": [
                {"description": "Laptop servicing", "quantity": "1", "unit_price": "12,500.00", "tax_rate": None, "tax_amount": None, "line_total": "12,500.00"},
                {"description": "Ethernet patch cables", "quantity": "2", "unit_price": "2,500.00", "tax_rate": None, "tax_amount": None, "line_total": "5,000.00"},
            ],
            "subtotal": "17,500.00", "tax": "3,150.00", "discount": None, "total": "20,650.00", "amount_due": None, "uncertain_fields": [],
        },
    ),
    (
        9, "9_vendor_variant_dup.pdf", "application/pdf", "2026-12-27T11:16:30+00:00",
        {
            "vendor_name": "Riverbend Civic Maintenance", "vendor_address": None, "vendor_email": None, "vendor_tax_id": None,
            "invoice_number": "RCM-2026-07", "invoice_date": "2026-12-10", "due_date": None, "po_number": None, "currency": "GBP",
            "items": [
                {"description": "Streetlight repair", "quantity": "4", "unit_price": "350.00", "tax_rate": None, "tax_amount": None, "line_total": "1400.00"},
                {"description": "Pothole patch mix", "quantity": "10", "unit_price": "60.00", "tax_rate": None, "tax_amount": None, "line_total": "600.00"},
                {"description": "Emergency callout", "quantity": "1", "unit_price": "200.00", "tax_rate": None, "tax_amount": None, "line_total": "200.00"},
            ],
            "subtotal": "2,200.00", "tax": "440.00", "discount": "100.00", "total": "2,540.00", "amount_due": "2,540.00", "uncertain_fields": [],
        },
    ),
]


def _load_records():
    recs = []
    for inv_id, filename, mime, created_at, raw_data in _DEMO_SPECS:
        path = os.path.join(SAMPLES_DIR, filename)
        if not os.path.isfile(path):
            continue
        with open(path, "rb") as f:
            raw = f.read()
        data = copy.deepcopy(raw_data)
        data["demo"] = True
        quality = check_image_quality(raw, mime)
        if quality is not None:
            data["image_quality"] = quality
            if quality["blurry"] and "image_quality (blurry scan)" not in data["uncertain_fields"]:
                data["uncertain_fields"].append("image_quality (blurry scan)")
        recs.append({
            "id": inv_id,
            "filename": filename,
            "mime": mime,
            "file": raw,
            "hash": hashlib.sha256(raw).hexdigest(),
            "data": data,
            "original": copy.deepcopy(data),
            "stored_status": "OPEN",
            "created_at": created_at,
        })
    return recs


_CACHE = None


def _records():
    global _CACHE
    if _CACHE is None:
        _CACHE = _load_records()
    return _CACHE


def list_demo_invoices():
    recs = _records()
    out = []
    for rec in sorted(recs, key=lambda r: r["id"], reverse=True):
        issues = validate(rec["data"])
        dups = []
        cur = {**rec["data"], "hash": rec["hash"]}
        for o in recs:
            if o["id"] == rec["id"]:
                continue
            m = match(cur, {**o["data"], "hash": o["hash"]})
            if m:
                dups.append({"id": o["id"], "kind": m[0], "reason": m[1], "status": "OPEN"})
        unsure = uncertain_list(rec["data"])
        status = "DUPLICATE_FLAGGED" if dups else "NEEDS_REVIEW" if (issues or unsure) else "READY_FOR_APPROVAL"
        out.append({
            "id": rec["id"],
            "filename": rec["filename"],
            "mime": rec["mime"],
            "data": rec["data"],
            "original": rec["original"],
            "status": status,
            "stored_status": "OPEN",
            "issues": issues,
            "uncertain_fields": unsure,
            "duplicates": dups,
            "demo": True,
            "created_at": rec["created_at"],
            "history": [{
                "who": "demo-seed",
                "action": "UPLOAD",
                "detail": {"filename": rec["filename"], "extraction_status": "OPEN", "demo": True},
                "at": rec["created_at"],
            }],
        })
    return out


def get_demo_file(inv_id: int):
    for rec in _records():
        if rec["id"] == inv_id:
            return rec["filename"], rec["mime"], rec["file"]
    return None
