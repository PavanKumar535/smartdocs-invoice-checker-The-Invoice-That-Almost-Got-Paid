"""Evaluate sample invoices against a running server on an EMPTY database with MOCK_AI=0.

Writes VERIFICATION_LOG.md using actual API extraction results only.
Never claim mock mode results as real AI extraction.
"""
import json
import os
import httpx
from dotenv import load_dotenv

from app.rules import dec

load_dotenv()

BASE_URL = os.getenv("BASE_URL", "http://localhost:8000")
USER = os.environ["CLERK_USER"]
PASS = os.environ["CLERK_PASS"]


def main():
    c = httpx.Client(base_url=BASE_URL, auth=(USER, PASS), timeout=120)
    meta = c.get("/api/meta").raise_for_status().json()
    if meta.get("mock_ai"):
        raise SystemExit("MOCK_AI=1 is active. Set MOCK_AI=0 with a real GEMINI_API_KEY and restart before running verify.py.")

    existing = c.get("/api/invoices").raise_for_status().json()
    if existing:
        raise SystemExit("Database is not empty. Start with a clean empty database before running verify.py.")

    with open("samples/truth.json", encoding="utf-8") as f:
        truth = json.load(f)

    lines = [
        "# Verification Log",
        "",
        f"- **Model:** `{meta.get('model')}` (real Gemini API extraction, `MOCK_AI=0`)",
        f"- **Samples evaluated:** {len(truth)}",
        "- **Rule:** Also inspect every file visually alongside the app UI and record manual checks.",
        "",
        "| File | Type | Expected (Vendor / # / Date / Total / Status) | Actual Extracted | Validation Issues | Duplicates | Final Status | Human Fix Needed? | Result | Notes / What Was Wrong |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]

    passed = 0
    for name, want in truth.items():
        with open(os.path.join("samples", name), "rb") as fh:
            v = c.post("/api/invoices", files={"file": (name, fh)}).raise_for_status().json()

        data = v.get("data") or {}
        if data.get("mock"):
            raise SystemExit("Server returned mock data. Aborting verification log.")

        actual = {
            "vendor_name": data.get("vendor_name"),
            "invoice_number": data.get("invoice_number"),
            "invoice_date": data.get("invoice_date"),
            "total": data.get("total"),
            "status": v.get("status"),
        }

        def same(key):
            if key == "total":
                return dec(actual.get(key)) == dec(want.get(key))
            return actual.get(key) == want.get(key)

        bad = [f"{k}: expected {want.get(k)!r}, got {actual.get(k)!r}" for k in ("vendor_name", "invoice_number", "invoice_date", "total", "status") if not same(k)]
        ok = not bad
        if ok:
            passed += 1

        exp_str = f"{want['vendor_name']} / {want['invoice_number']} / {want['invoice_date']} / {want['total']} / {want['status']}"
        act_str = f"{actual['vendor_name']} / {actual['invoice_number']} / {actual['invoice_date']} / {actual['total']}"
        issues_str = "; ".join(f"{i['severity']} {i['field']}" for i in v.get("issues") or []) or "None"
        dups_str = "; ".join(f"{d['kind']} #{d['id']} ({d['reason']})" for d in v.get("duplicates") or []) or "None"
        fix_needed = "Yes" if (v.get("issues") or v.get("uncertain_fields") or not ok) else "No"
        notes = "; ".join(bad) if bad else "Matched truth.json (verify visually)"

        lines.append(
            f"| `{name}` | {want.get('type', '-')} | {exp_str} | {act_str} | {issues_str} | {dups_str} | `{v.get('status')}` | {fix_needed} | {'PASS' if ok else 'FAIL'} | {notes} |"
        )

    lines.extend([
        "",
        f"**Summary:** {passed} / {len(truth)} samples matched `samples/truth.json` automatically.",
    ])

    report = "\n".join(lines) + "\n"
    with open("VERIFICATION_LOG.md", "w", encoding="utf-8") as f:
        f.write(report)
    print(report)


if __name__ == "__main__":
    main()
