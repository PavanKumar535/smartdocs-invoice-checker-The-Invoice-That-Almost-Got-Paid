# The Invoice That Almost Got Paid: Pavan Kumar Bapatla

## The problem, in my words

A city council accounts team processes hundreds of supplier invoices every week as PDFs and scans. Staff retype values into the payment system by hand, so typos slip through — and last month an invoice was paid twice.

This tool takes a conservative, auditable approach: **AI reads the invoice. Python validates the maths and flags duplicates. The human clerk decides.** The tool never auto-approves an invoice and never sends money.

---

## Questions I asked (and the answers), and questions I'd still ask

No council stakeholder answered questions yet, so **none are presented as answered**. Below is a summary — see [QUESTIONS_AND_ASSUMPTIONS.md](QUESTIONS_AND_ASSUMPTIONS.md) for the full 13-question table (including *what changes if the answer differs*).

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

- **Backend:** Python 3.12, **FastAPI**, **SQLAlchemy**, **PyMySQL** (MySQL 8 default via `docker-compose.yml`; SQLite also works for tests/local runs).
- **AI Extraction:** **Gemini REST API** (`gemini-3.5-flash-lite` default, configurable via `GEMINI_MODEL`) reading PDFs/images directly (no Tesseract dependency), plus a clearly flagged `MOCK_AI=1` mode for offline tests.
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
| `GET` | `/api/meta` | Logged-in user, `mock_ai` flag, and configured model |
| `POST` | `/api/invoices` | Upload PDF/PNG/JPG, validate magic bytes & size, run extraction, store invoice |
| `GET` | `/api/invoices` | List all invoices with live validation issues, duplicates, and audit history |
| `GET` | `/api/invoices/{id}/file` | Serve original file inline with `X-Content-Type-Options: nosniff` |
| `PUT` | `/api/invoices/{id}` | Save clerk edits (preserving `original` AI JSON) and re-validate |
| `POST` | `/api/invoices/{id}/decision` | Approve or reject with backend safeguard checks |

### Environment Variables

See `.env.example`:

| Variable | Description |
|---|---|
| `DATABASE_URL` | SQLAlchemy DB URL, e.g. `mysql+pymysql://root:devpass@localhost:3306/invoices` |
| `CLERK_USER` | Basic Auth username |
| `CLERK_PASS` | Basic Auth password (never commit real values) |
| `GEMINI_API_KEY` | Google AI Studio / Gemini API key (required when `MOCK_AI=0`) |
| `GEMINI_MODEL` | Optional model override (default: `gemini-3.5-flash-lite`) |
| `MOCK_AI` | `1` for offline placeholder extraction, `0` for live Gemini API |

### Setup & Run Locally

```powershell
docker compose up -d          # start MySQL 8 (wait ~30s)
pip install -r requirements.txt
copy .env.example .env        # edit password; set GEMINI_API_KEY & MOCK_AI=0 for live AI
uvicorn app.main:app --reload
```

Open `http://localhost:8000` and sign in with `CLERK_USER` / `CLERK_PASS`.

*(Tip: for a quick local test without Docker/MySQL, set `DATABASE_URL=sqlite:///./local.db` in `.env` — `.gitignore` ignores `*.db` files.)*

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
- Slight vendor spelling variations (e.g., `"Riverbend Civic Maintenance"` vs `"Riverbend Civic Maintenance Ltd"`) are caught as `POTENTIAL` duplicates only when invoice number and total match.

---

## How I checked it works

- **Automated tests:** `python -m pytest -v` → **21 passed, 0 failed** (`tests/test_rules.py` + `tests/test_api.py` using a portable temp SQLite DB).
- **Live HTTP smoke test:** Verified against a running `uvicorn` server in both `MOCK_AI=1` (auth, upload, duplicate mutual blocking, reject, approve, `nosniff` file serving) and `MOCK_AI=0` without API key (clean `PROCESSING_FAILED`, approval blocked `409`).
- **Synthetic sample suite (9 invoices):** `python make_samples.py` creates 9 synthetic invoices covering clean PDF, rotated re-scan duplicate, wrong total, missing invoice number, blurry scan, prompt injection, GBP multi-line discount/VAT/PO, INR `DD/MM/YYYY` date, and vendor-name variant duplicate.
- **Full log:** See [VERIFICATION_LOG.md](VERIFICATION_LOG.md). Live Gemini extraction results are marked **PENDING LIVE RUN** until run locally with a real `GEMINI_API_KEY` via `python verify.py`.

---

## How I used AI tools

See [AI_USAGE.md](AI_USAGE.md) for the full honest breakdown separating development tools (Claude, ChatGPT, Antigravity) from the runtime Gemini API, plus the specific bugs caught and fixed after reviewing generated code (currency symbol parsing, `5_blurry.jpg` truth mismatch, Windows test DB path, $O(N^2)$ query loop, deprecated UTC timestamps, and mutual duplicate behavior).

---

## What I'd do next with more time

1. Run and publish live Gemini results across the 9 sample invoices + real anonymized messy scans.
2. Add Alembic migrations, normalized `vendors` / `line_items` tables, and server-side pagination.
3. Add RBAC user accounts, SSO, and dual approval above a value threshold.
4. Add PO / 3-way matching, line-level tax checks, and credit note support.
5. Move uploaded files to encrypted object storage and use a background worker queue for batch uploads.

---

## Demo: *(not yet recorded — see plan below)*

### 3–5 Minute Screen-Recording Plan

1. **Login & banner (20s):** Sign in via HTTP Basic Auth; point out `Gemini Live` vs `MOCK AI MODE` banner and "no payments executed" principle.
2. **Dashboard (25s):** Show clickable KPI summary cards and search/status queue.
3. **Clean invoice upload (35s):** Drag-and-drop `1_clean.pdf`; show structured extraction, line items, and `READY_FOR_APPROVAL`.
4. **Error & prompt-injection handling (45s):** Upload `3_wrong_total.pdf` (HIGH total issue) and `6_trick_text.pdf` (shows printed `9540.00` despite prompt-injection text).
5. **Duplicate detection (45s):** Upload `2_same_invoice_new_scan.jpg` (`EXACT`) and `9_vendor_variant_dup.pdf` (`POTENTIAL` after `7_currency_discount_multiline.pdf`).
6. **Human correction & safeguards (45s):** Fix a field, show `Edited (AI: ...)` badge, show approval blocked until saved and checkbox ticked, then reject a duplicate with a reason.
7. **Audit history (20s):** Walk through `UPLOAD` → `CORRECT` → `APPROVED` / `REJECTED` timeline.

### Free Deployment Guide

1. Provision a free MySQL 8 database (e.g., Aiven) or check SSL query params required by SQLAlchemy.
2. Create a free Docker web service (e.g., Render) connected to branch `improvements-and-testing` (or `main` once merged).
3. Configure environment variables securely in the host dashboard (never in Git): `DATABASE_URL`, `CLERK_USER`, `CLERK_PASS`, `GEMINI_API_KEY`, `GEMINI_MODEL`, `MOCK_AI=0`.
4. Open the deployed URL, verify `/api/meta` shows `Gemini Live`, and run one smoke upload with a fake invoice.
