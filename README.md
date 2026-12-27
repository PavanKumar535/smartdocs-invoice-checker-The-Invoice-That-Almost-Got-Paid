# The Invoice That Almost Got Paid: Pavan Kumar Bapatla

## The problem, in my words

A city council accounts team processes hundreds of supplier invoices every week as PDFs and scans. Staff retype values into the payment system by hand, so typos slip through — and last month an invoice was paid twice.

This tool takes a conservative, auditable approach: **AI reads the invoice. Python validates the maths and flags duplicates. The human clerk decides.** The tool never auto-approves an invoice and never sends money.

---

## Questions I asked (and the answers), and questions I'd still ask

No council stakeholder answered questions yet, so **none are presented as answered**. See [QUESTIONS_AND_ASSUMPTIONS.md](QUESTIONS_AND_ASSUMPTIONS.md) for the full 14-question table (including *what changes if the answer differs*).

- How did last month's double payment actually happen? (Same file re-uploaded, re-scan, or vendor spelling variation?)
- Which invoice formats, languages, currencies, and weekly volumes must be supported?
- Is there a master vendor database, PO/3-way matching system, or historical paid-invoice export?
- What tax rules, credit notes, and rounding tolerances apply?
- How are supplier bank detail changes verified?
- Who can approve invoices, and is dual approval required above a value threshold?
- Can invoices be sent to an external AI provider, and what are data residency / retention requirements?
- Which payment/ERP system is used downstream?

## Assumptions I made

- Only **synthetic/fake test invoices** are sent to Gemini until the council approves a privacy/DPA-compliant AI endpoint.
- Supported inputs: single-file **PDF, PNG, or JPG under 10 MB** (verified by magic bytes).
- One currency per invoice; `subtotal + tax - discount == total` checked with **`0.02`** rounding tolerance.
- Invoice numbers are unique per normalized vendor name (`norm(vendor_name)|norm(invoice_number)`).
- No integration with historical payment records or ERP; duplicate checks run inside this tool only.
- Credit notes / negative totals are out of scope (`total` must be `> 0`).
- One clerk login (HTTP Basic Auth), one confirmation checkbox, no automatic payment execution.

---

## What I built and how to run it

### Architecture & Tech Stack

- **Backend:** Python 3.12, **FastAPI**, **SQLAlchemy**, **PyMySQL** (MySQL 8 default via `docker-compose.yml`; SQLite supported as local fallback via `DATABASE_URL=sqlite:///./verify.db`).
- **AI Extraction:** **Gemini REST API** (`gemini-3.5-flash-lite`, verified live via `/v1beta/models`) reading PDFs/images directly (no Tesseract dependency), plus a clearly flagged `MOCK_AI=1` mode for offline tests.
- **Validation & Matching:** Pure Python `Decimal` rules (`app/rules.py`) — never floating-point arithmetic.
- **Frontend:** Single-page zero-build HTML/CSS/JS workbench (`app/static/index.html`) — drag-and-drop upload, clickable KPI filters, search/status queue, PDF/image side-by-side preview, grouped editable fields with inline `(AI: ...)` diff badges, line-item editor, pre-approval safeguard checklist, and audit timeline.
- **Containerization:** `Dockerfile` + `docker-compose.yml` (MySQL 8).

### Database Design

- **`invoices` table:** `id`, `filename`, `mime`, `file` (`LONGBLOB` on MySQL / `LargeBinary` fallback), SHA-256 `hash` (indexed), `data` (JSON, clerk-edited), `original` (JSON, untouched AI output), `status`, `approved_key` (`UNIQUE` constraint blocking concurrent double approval of the same vendor + invoice number), `created_at` (UTC).
- **`audit_logs` table:** `id`, `invoice_id` (indexed), `who`, `action` (`UPLOAD`, `CORRECT`, `APPROVED`, `REJECTED`), `detail` (JSON diff/comment), `at` (UTC).

### Core API Endpoints (all require HTTP Basic Auth)

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/` | Review workbench UI |
| `GET` | `/docs` | FastAPI interactive OpenAPI docs |
| `GET` | `/api/meta` | Logged-in user, `mock_ai` flag, and configured model |
| `POST` | `/api/invoices` | Upload PDF/PNG/JPG, validate magic bytes & size, run extraction, store invoice |
| `GET` | `/api/invoices` | List all invoices with live validation issues, duplicates, and audit history |
| `GET` | `/api/invoices/{id}/file` | Serve original file inline with `X-Content-Type-Options: nosniff` |
| `PUT` | `/api/invoices/{id}` | Save clerk edits (preserving `original` AI JSON) and re-validate |
| `POST` | `/api/invoices/{id}/decision` | Approve or reject with backend safeguard checks |

### Setup & Run Locally (Windows PowerShell)

```powershell
pip install -r requirements.txt
copy .env.example .env        # add your GEMINI_API_KEY, CLERK_PASS, and MOCK_AI=0
python -m uvicorn app.main:app --reload
```

*(Note: on Windows with Application Control enabled, use `python -m uvicorn app.main:app --reload` instead of bare `uvicorn`.)*

- **With MySQL 8 (default):** start Docker (`docker compose up -d`) or create an `invoices` database and dedicated app user on your local `MySQL80` service, then set `DATABASE_URL=mysql+pymysql://...` in `.env`.
- **With SQLite fallback (local testing):** set `DATABASE_URL=sqlite:///./verify.db` in `.env` (`*.db` is ignored by `.gitignore`).

Open `http://localhost:8000` (app) or `http://localhost:8000/docs` (API docs).

### Security & Integrity Safeguards

- Invoice text is treated as untrusted data; prompt instructs Gemini to ignore embedded instructions.
- `mock` flag returned by AI JSON is stripped server-side.
- Magic-byte MIME verification + 10 MB upload cap + sanitized filename headers + `X-Content-Type-Options: nosniff`.
- Constant-time credential check (`secrets.compare_digest`).
- XSS-safe DOM rendering (strictly `createElement` + `textContent`, zero `innerHTML`).
- Database `UNIQUE` constraint on `approved_key` prevents race-condition double approval.
- API keys are never hardcoded, logged, or returned in error payloads.

### Known Limits

- Single shared clerk login (no SSO/RBAC or two-person approval threshold).
- No Alembic migrations, pagination, or separate vendor/line-item relational tables.
- Duplicate matching loads non-rejected invoices in memory per request (2 queries total for the list view, fine for prototype scale, not millions of rows).
- Original files are stored in the database rather than object storage (S3/Azure Blob).
- Tax per line item, credit notes, PO matching, and bank-detail change detection are not implemented.
- Relying on LLM self-reported `uncertain_fields` did not flag `5_blurry.jpg` even though values were read accurately; production should add deterministic image blur scoring in Python.
- Slight vendor spelling variations (e.g., `"Riverbend Civic Maintenance"` vs `"Riverbend Civic Maintenance Ltd"`) are caught as `POTENTIAL` duplicates only when invoice number and total match.

---

## How I checked it works

- **Automated tests:** `python -m pytest -v` → **21 passed, 0 failed** (`tests/test_rules.py` 14/14 + `tests/test_api.py` 7/7 on portable temp SQLite DB).
- **Live HTTP smoke test:** Verified against running `uvicorn` processes in `MOCK_AI=1` (auth, upload, mutual duplicate blocking, reject, approve, `nosniff`) and `MOCK_AI=0` missing key (`PROCESSING_FAILED`, approve blocked `409`).
- **Real Gemini extraction (`MOCK_AI=0`, `gemini-3.5-flash-lite`):**
  - Run #1: **6 / 9 passed** — caught `"Total Due"` mapping gap on samples #7 and #9 (`amount_due` populated, `total: null`).
  - Prompt fix applied in `app/extract.py`.
  - Run #2: **8 / 9 passed** (~2.0–2.6s per invoice) — clean PDF, rotated JPEG duplicate (`EXACT`), wrong total (`HIGH`), missing invoice # (`null`), prompt injection (`9540.00` preserved, `3540.00` injection ignored), multi-line GBP + discount + VAT + PO, INR + `DD/MM/YYYY` date, and vendor-variant duplicate (`POTENTIAL`) all passed. Only `5_blurry.jpg` returned `READY_FOR_APPROVAL` (read accurately, no `uncertain_fields` flagged).
- **Full evidence:** See [VERIFICATION_LOG.md](VERIFICATION_LOG.md).

---

## How I used AI tools

See [AI_USAGE.md](AI_USAGE.md) for the full honest breakdown separating development tools (Claude, ChatGPT, Antigravity) from the runtime Gemini API (`gemini-3.5-flash-lite`), including every bug caught and fixed after reviewing generated code and running real Gemini tests.

---

## What I'd do next with more time

1. Add deterministic Python blur/image-quality scoring (e.g., Laplacian variance) so low-quality scans always trigger `NEEDS_REVIEW` regardless of LLM confidence.
2. Test against real anonymized messy council PDFs and scans (multi-page, handwritten notes, crinkled receipts).
3. Add Alembic migrations, normalized `vendors` / `line_items` tables, and server-side pagination.
4. Add RBAC user accounts, SSO, and dual approval above a value threshold.
5. Add PO / 3-way matching, line-level tax checks, credit note support, and encrypted object storage.

---

## Demo: *(not yet recorded — see plan below)*

### 3–5 Minute Screen-Recording Plan

1. **Login & banner (20s):** Sign in; point out `Gemini Live (gemini-3.5-flash-lite)` pill and "no payments executed" rule.
2. **Dashboard (25s):** Click KPI cards and filter the pre-loaded 9 real Gemini-extracted invoices.
3. **Error & prompt-injection handling (45s):** Open `3_wrong_total.pdf` (`HIGH total`) and `6_trick_text.pdf` (shows `9540.00` despite embedded injection text).
4. **Duplicate detection (45s):** Show `2_same_invoice_new_scan.jpg` (`EXACT #1`) and `9_vendor_variant_dup.pdf` (`POTENTIAL #7`).
5. **Human correction & safeguards (45s):** Edit a field, show `Edited (AI: ...)` badge, show Approve blocked until saved & checkbox ticked, then reject a duplicate with a reason.
6. **Audit history (20s):** Show `UPLOAD` → `CORRECT` → `APPROVED` / `REJECTED` timeline.

### Free Deployment Guide

1. Provision a free MySQL 8 database (e.g., Aiven) and verify SSL settings if required.
2. Create a free Docker web service (e.g., Render) connected to branch `improvements-and-testing` (or `main` once merged).
3. Set `DATABASE_URL`, `CLERK_USER`, `CLERK_PASS`, `GEMINI_API_KEY`, `GEMINI_MODEL`, and `MOCK_AI=0` in the host dashboard (never in Git).
4. Verify `/api/meta` reports `Gemini Live` and smoke-test one synthetic invoice.
