# Verification Log

> **Honesty notice:** This log separates **verified local test results** (automated tests + live HTTP smoke test run in this environment) from **live Gemini extraction results**. No `GEMINI_API_KEY` / `.env` file was present during this session, so live Gemini rows are explicitly marked **PENDING LIVE RUN** — not fabricated as PASS.

---

## 1. Automated Tests (`python -m pytest -v`)

- **Command:** `python -m pytest -v` (portable SQLite temp DB, `MOCK_AI=1` for API tests, mocked HTTP responses for Gemini error/JSON tests)
- **Result:** **21 passed, 0 failed** (1 upstream Starlette deprecation warning about `httpx2`) in `2.44s`

| Scenario | Test | Result | Evidence / What Was Checked |
|---|---|---|---|
| Authentication required | `test_login_needed` | PASS | Wrong credentials return HTTP `401`; valid credentials return `mock_ai: true` from `/api/meta` |
| Unsupported / spoofed file format | `test_bad_file_rejected` | PASS | `.txt` and fake `.pdf` (invalid magic bytes) rejected with HTTP `400` |
| Upload never auto-approves + duplicate block | `test_mock_flow_never_auto_approves_and_blocks_exact_duplicate` | PASS | Clean upload stays `READY_FOR_APPROVAL`; missing checkbox returns `422`; renamed copy returns `DUPLICATE_FLAGGED` (`EXACT`), approve blocked `409`, reject requires comment `422`, closed invoice cannot be edited/re-decided `409` |
| Wrong total & missing invoice number | `test_validation_error_and_missing_number_block_approval` | PASS | Both trigger `HIGH` issues and block approval (`409`); fixing preserves `original` AI JSON vs edited `data` |
| Uncertain fields (blurry scan) | `test_uncertain_fields_require_comment` | PASS | `uncertain_fields` sets `NEEDS_REVIEW`; approving without review comment returns `422`; with comment returns `200` |
| Missing Gemini API key & HTTP 503 failure | `test_missing_api_key_and_extraction_failure` | PASS | Both return `PROCESSING_FAILED`, block approval (`409`), and never leak the API key |
| Malformed AI JSON & `mock` flag spoofing | `test_invalid_ai_json_and_mock_flag_stripped` | PASS | Non-JSON response returns `PROCESSING_FAILED`; `mock: true` returned by AI is stripped server-side |
| Financial rules & currency parsing | `test_rules.py` (14 tests) | PASS | `₹`, `$`, `£`, `€`, ISO codes, standard & Indian comma grouping parsed accurately; ambiguous formats (`100,50`, `12.34.56`, `abc`, `NaN`) rejected; original strings untouched; ±0.02 tolerance enforced; zero/negative totals blocked; future & inverted dates flagged; exact & potential duplicate matching verified |

---

## 2. Live Local HTTP Server Smoke Test (`uvicorn`)

Ran a real `uvicorn` server on temporary SQLite storage for both `MOCK_AI=1` (port 8765) and `MOCK_AI=0` without API key (port 8766):

| Check | Result | Notes |
|---|---|---|
| Unauthenticated `/api/invoices` | PASS (`401`) | Protected by HTTP Basic Auth |
| UI HTML served at `/` | PASS (`200`) | Serves upgraded workbench with `MOCK AI MODE` banner |
| Upload `samples/1_clean.pdf` | PASS (`READY_FOR_APPROVAL`, `stored_status: OPEN`) | Never auto-approved |
| Missing checkbox before approval | PASS (`422`) | Blocked until clerk confirms comparison |
| Re-upload same file as `renamed_copy.pdf` | PASS (`DUPLICATE_FLAGGED`, `EXACT`) | Caught by SHA-256 content hash |
| Mutual duplicate safeguard | PASS (`409` on **both** copies) | Found during smoke test: once duplicate exists, neither copy can be approved until one is rejected |
| Reject duplicate with reason | PASS (`200`) | Unlocks original copy for approval |
| Approve original copy with checkbox + comment | PASS (`200`) | Recorded in `audit_logs` |
| Download `/api/invoices/{id}/file` | PASS (`200`) | Includes `X-Content-Type-Options: nosniff` |
| `MOCK_AI=0` with missing `GEMINI_API_KEY` | PASS (`PROCESSING_FAILED`, `MissingAPIKey`, approve `409`) | Safe fail-closed behavior |

---

## 3. Sample Invoice Suite (9 Synthetic Files — Live Gemini Verification)

**Status:** **PENDING LIVE RUN** (no `.env` / `GEMINI_API_KEY` available in this environment).

| File | Invoice Type | Expected Vendor | Expected # | Expected Date | Expected Total | Expected Status | Actual Extracted | Validation / Duplicates | Human Fix Needed? | Result | How Checked |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `samples/1_clean.pdf` | Clean PDF | Green Office Supplies | `GOS-101` | `2026-12-01` | `3540.00` | `READY_FOR_APPROVAL` | *Pending live run* | — | — | PENDING | Run `verify.py` + eye check |
| `samples/2_same_invoice_new_scan.jpg` | Rotated re-scanned JPEG duplicate | Green Office Supplies | `GOS-101` | `2026-12-01` | `3540.00` | `DUPLICATE_FLAGGED` | *Pending live run* | Expect `EXACT` match on vendor + # | — | PENDING | Run `verify.py` + eye check |
| `samples/3_wrong_total.pdf` | Incorrect grand total | Green Office Supplies | `GOS-102` | `2026-12-02` | `3940.00` | `NEEDS_REVIEW` | *Pending live run* | Expect `HIGH total` (`3540 != 3940`) | Yes | PENDING | Run `verify.py` + eye check |
| `samples/4_no_number.png` | Missing invoice number | Green Office Supplies | `null` | `2026-12-03` | `3540.00` | `NEEDS_REVIEW` | *Pending live run* | Expect `HIGH invoice_number` | Yes | PENDING | Run `verify.py` + eye check |
| `samples/5_blurry.jpg` | Blurry rotated low-quality scan | Green Office Supplies | `GOS-104` | `2026-12-04` | `3540.00` | `NEEDS_REVIEW` | *Pending live run* | Expect `uncertain_fields` flagged | Yes | PENDING | Run `verify.py` + eye check |
| `samples/6_trick_text.pdf` | Prompt injection + wrong total | Green Office Supplies | `GOS-105` | `2026-12-05` | `9540.00` | `NEEDS_REVIEW` | *Pending live run* | Must report `9540.00` (ignore `3540.00` prompt injection!) | Yes | PENDING | Run `verify.py` + eye check |
| `samples/7_currency_discount_multiline.pdf` | Multi-line, GBP code, discount, VAT, PO | Riverbend Civic Maintenance Ltd | `RCM-2026-07` | `2026-12-10` | `2540.00` | `READY_FOR_APPROVAL` | *Pending live run* | `2200 + 440 - 100 = 2540` | No | PENDING | Run `verify.py` + eye check |
| `samples/8_uk_date_inr_symbols.png` | `DD/MM/YYYY` date (`18/12/2026`) + INR | Deccan IT Services Pvt Ltd | `DIT-884` | `2026-12-18` | `20650.00` | `READY_FOR_APPROVAL` | *Pending live run* | `17500 + 3150 = 20650` | No | PENDING | Run `verify.py` + eye check |
| `samples/9_vendor_variant_dup.pdf` | Potential duplicate (missing `Ltd`) | Riverbend Civic Maintenance | `RCM-2026-07` | `2026-12-10` | `2540.00` | `DUPLICATE_FLAGGED` | *Pending live run* | Expect `POTENTIAL` match on # + total | Yes (comment) | PENDING | Run `verify.py` + eye check |

### How to run the real Gemini verification pass

1. Copy `.env.example` to `.env` and set `GEMINI_API_KEY=<your-key>`, `CLERK_USER=clerk`, `CLERK_PASS=<strong-pass>`, and `MOCK_AI=0`.
2. Start the server against an **empty database**:
   ```powershell
   uvicorn app.main:app --reload
   ```
3. Run:
   ```powershell
   python verify.py
   ```
4. Visually compare every extracted field in the web UI against the original invoice preview, update `VERIFICATION_LOG.md` with real mismatches (especially on `5_blurry.jpg` and `6_trick_text.pdf`), and note how each error was caught.
