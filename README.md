# The Invoice That Almost Got Paid: Pavan Kumar Bapatla

## The problem, in my words

A city council accounts team processes hundreds of supplier invoices every week as PDFs and scans. Staff retype values into the payment system by hand, so typos slip through — and last month an invoice was paid twice.

This tool takes a conservative, auditable approach: **AI reads the invoice. Python validates the maths, scan quality, and duplicates. The human clerk decides.** The tool never auto-approves an invoice and never sends money.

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
- One clerk login (HTTP Basic Auth or signed `HttpOnly` cookie), one confirmation checkbox, no automatic payment execution.

---

## What I built and how to run it

### Architecture & Tech Stack

- **Backend:** Python 3.12, **FastAPI**, **SQLAlchemy**, **PyMySQL** (MySQL 8 default via `docker-compose.yml`), **psycopg2-binary** (for Render PostgreSQL), and SQLite local fallback (`DATABASE_URL=sqlite:///./verify.db`).
- **AI Extraction:** **Gemini REST API** (`gemini-3.5-flash-lite`, verified live via `/v1beta/models`) reading PDFs/images directly (no Tesseract dependency), plus a clearly flagged `MOCK_AI=1` mode for offline tests.
- **Deterministic Rules (`app/rules.py`):** Pure Python `Decimal` arithmetic, strict currency parsing (`₹`, `$`, `£`, `€`, ISO codes, Indian/standard comma grouping), exact/potential duplicate matching, and **pure-Pillow Laplacian edge-variance blur detection** (`BLUR_THRESHOLD=200.0`).
- **Interviewer Demo Mode (`app/demo_seed.py`):** Clicking **"Explore Demo Application"** creates a signed read-only `HttpOnly` demo session showing all 9 synthetic invoices with live Python checks and duplicate links — zero clerk credentials revealed and all write endpoints blocked with `403`.
- **Frontend (`app/static/index.html`):** Zero-build, XSS-safe enterprise light-theme SaaS workspace with sidebar navigation (`Overview`, `Invoice Inbox`, `Needs Review`, `Duplicates`, `Vendors`, `Processing History`, `Settings`), global search (`/`), notifications popover, upload modal (`U`) with honest elapsed-time processing states, and a **viewport-locked responsive split-screen review workbench** (`55%/45%` desktop, `50%/50%` tablet, vertical stack on mobile) with zoom, rotate, reset, open, download, jump chips, ordered sections (`1 → 8`), and independent scrolling.
- **Container & Blueprint:** `Dockerfile` (includes `samples/` for demo previews), `docker-compose.yml` (MySQL 8), and `render.yaml` (Render Blueprint with `/health` check).

### Database Design

- **`invoices` table:** `id`, `filename`, `mime`, `file` (`LONGBLOB` on MySQL / `LargeBinary` fallback), SHA-256 `hash` (indexed), `data` (JSON, clerk-edited), `original` (JSON, untouched AI output), `status`, `approved_key` (`UNIQUE` constraint blocking concurrent double approval), `created_at` (UTC).
- **`audit_logs` table:** `id`, `invoice_id` (indexed), `who`, `action` (`UPLOAD`, `CORRECT`, `APPROVED`, `REJECTED`), `detail` (JSON diff/comment), `at` (UTC).
- **Production DB note:** Local SQLite is fine for development, **not** persistent on ephemeral free hosting. `render.yaml` provisions Render's free PostgreSQL (`smartdocs-db`), and `app/main.py` automatically normalizes `postgres://` / `postgresql://` to `postgresql+psycopg2://`. *(Render free PostgreSQL databases expire after **30 days**, with a 14-day grace period.)*

### Core API Endpoints

| Method | Path | Auth | Purpose |
|---|---|---|---|
| `GET` | `/health` | Public | Health check (`{"status": "ok"}`) |
| `GET` | `/` | Public | Sign-in / Demo landing + SPA shell (contains zero invoice data) |
| `GET` | `/api/session` | Public | Safe auth status (`authenticated`, `role`, `demo_enabled`, `mock_ai`, `model`) |
| `POST` | `/api/auth/login` | Public | Verifies clerk credentials (`compare_digest`) & sets `HttpOnly` signed cookie |
| `POST` | `/api/auth/logout` | Public | Clears session cookie |
| `POST` | `/api/demo/start` | Public (if `DEMO_ENABLED=1`) | Starts isolated read-only demo session (`role="demo"`) |
| `GET` | `/api/meta` | Clerk or Demo | Active account, role, `demo_mode`, `mock_ai`, and model |
| `GET` | `/api/invoices` | Clerk or Demo | Lists DB invoices (clerk) or 9 isolated synthetic demo invoices (demo) |
| `GET` | `/api/invoices/{id}/file` | Clerk or Demo | Serves original PDF/PNG/JPG with `X-Content-Type-Options: nosniff` |
| `POST` | `/api/invoices` | **Clerk only (`403` demo)** | Uploads PDF/PNG/JPG, runs Gemini extraction + blur check + saves invoice |
| `PUT` | `/api/invoices/{id}` | **Clerk only (`403` demo)** | Saves clerk edits (preserving `original` AI JSON) & re-validates |
| `POST` | `/api/invoices/{id}/decision` | **Clerk only (`403` demo)** | Approves/rejects with backend safeguard checks |

### Setup & Run Locally (Windows PowerShell)

```powershell
pip install -r requirements.txt
copy .env.example .env        # set CLERK_PASS, GEMINI_API_KEY, and MOCK_AI=0
python -m uvicorn app.main:app --reload
```

*(Note: on Windows with Application Control enabled, use `python -m uvicorn app.main:app --reload` instead of bare `uvicorn`.)*

- **Database:** MySQL 8 is the default in `.env.example` / `docker-compose.yml`. For local dev without Docker/MySQL, set `DATABASE_URL=sqlite:///./verify.db` in `.env`.
- **Demo access:** Open `http://localhost:8000` and click **"Explore Demo Application"** (no clerk password required; set `DEMO_ENABLED=0` to disable).
- **Environment variables:** `DATABASE_URL`, `CLERK_USER`, `CLERK_PASS`, `GEMINI_API_KEY`, `GEMINI_MODEL` (default `gemini-3.5-flash-lite`), `MOCK_AI` (`0` live / `1` mock), `DEMO_ENABLED` (`1` on / `0` off), `SESSION_SECRET` (auto-generated if omitted), `BLUR_THRESHOLD` (default `200`).

### Security & Integrity Safeguards

- Real clerk authentication uses `secrets.compare_digest`, HTTP Basic Auth or `HttpOnly` `SameSite=Lax` signed cookies (`Secure` over HTTPS).
- Demo users are completely isolated to read-only synthetic data in memory — **zero** access to production rows and `403` on all write endpoints.
- Invoice text is treated as untrusted data; prompt defends against injection; `mock` flag returned by AI JSON is stripped server-side.
- Magic-byte MIME verification + 10 MB upload cap + sanitized filename headers + `X-Content-Type-Options: nosniff`.
- XSS-safe DOM rendering (strictly `createElement` + `textContent`; single `innerHTML` usage is static internal SVG paths).
- Database `UNIQUE` constraint on `approved_key` prevents race-condition double approval.

### Known Limits

- Single shared clerk login (no SSO/RBAC or two-person approval threshold).
- No Alembic migrations, pagination, or separate vendor/line-item relational tables.
- Duplicate matching loads non-rejected invoices in memory per request (2 queries total).
- Original files are stored in the database rather than object storage (S3/Azure Blob).
- Tax per line item, credit notes, PO matching, and bank-detail change detection are not implemented.
- Image blur detection runs on PNG/JPEG scans only (not embedded PDF raster images yet).
- Render free PostgreSQL expires after 30 days and free web services spin down after inactivity.

## Deployment (Render)

**Status: Successfully deployed and live.**

- Hosting: Render Web Service (Docker)
- Database: Render PostgreSQL
- GitHub repository: https://github.com/PavanKumar535/smartdocs-invoice-checker-The-Invoice-That-Almost-Got-Paid
- Deployment branch: `main`
- Latest deployment commit: `c296715`
- Health check: `/health`
- Application URL: https://smartdocs-invoice-checker-8yl1.onrender.com

### Accessing the Demo

1. Open https://smartdocs-invoice-checker-8yl1.onrender.com.
2. Click **Explore Demo Application**.
3. The application opens in isolated, read-only Demo Mode.
4. Explore all 9 synthetic invoices without requiring clerk credentials.

Demo Mode does not expose production invoice records or permit uploads, edits, approvals, or rejections.

### Deployment Configuration

Render is configured for automatic deployment when changes are pushed to the `main` branch.

The application uses Docker and Render PostgreSQL. The `/health` endpoint is configured for service health checks.

**Free-tier limitations:** The web service may spin down after inactivity, causing cold-start delays. The free PostgreSQL database has a limited lifetime, so persistent production use requires an appropriate database plan.
---

## How I checked it works

- **Automated tests (`python -m pytest -v`):** **24 passed, 0 failed** (`tests/test_rules.py` 15/15 + `tests/test_api.py` 9/9 — covering rules, currency parsing, Laplacian blur detection, auth, demo isolation, `403` write blocks, DB URL normalization, and mocked Gemini failures).
- **JavaScript & XSS check:** `node --check` exited `0`; verified single static SVG `innerHTML` usage.
- **Real Gemini extraction (`MOCK_AI=0`, `gemini-3.5-flash-lite`):**
  - **Run #1:** `6 / 9` passed — caught `"Total Due"` → `amount_due` mapping gap (`total: null`) on #7 & #9.
  - **Run #2:** `8 / 9` passed — fixed prompt mapping in `app/extract.py`; `5_blurry.jpg` was read accurately with `uncertain_fields: []`.
  - **Run #3:** **`9 / 9` passed** (~1.73–2.95s per invoice) — added deterministic Pillow Laplacian blur check (`BLUR_THRESHOLD=200.0`: sharp `424.27–603.52` vs. blurry `112.85`), flagging `5_blurry.jpg` as `NEEDS_REVIEW` and blocking approval (`422`) without a clerk comment.
- **Full evidence (all 3 runs preserved honestly):** See [VERIFICATION_LOG.md](VERIFICATION_LOG.md).

---

## How I used AI tools

See [AI_USAGE.md](AI_USAGE.md) for the full honest breakdown separating development tools (Claude, ChatGPT, Antigravity) from the runtime Gemini API (`gemini-3.5-flash-lite`), including every bug caught and fixed after reviewing generated code and running live Gemini tests.

---

## What I'd do next with more time

1. Extend deterministic blur/quality detection to rasterized pages inside scanned PDFs.
2. Test against real anonymized messy council PDFs and scans (multi-page, handwritten notes, crinkled receipts).
3. Add Alembic migrations, normalized `vendors` / `line_items` tables, and server-side pagination.
4. Add RBAC user accounts, SSO, and dual approval above a value threshold.
5. Add PO / 3-way matching, line-level tax checks, credit note support, and encrypted object storage.

---

## Demo: *(not yet recorded — see 3–5 minute script below)*

1. **Landing & Demo Access (20s):** Open the app (no personal credentials needed) and click **Explore Demo Application**; highlight `DEMO MODE (Read-Only Synthetic Data)`.
2. **Overview Dashboard (25s):** Point out real KPIs, per-currency Value Under Review (GBP & INR kept separate), breakdown bars, and Recent Activity.
3. **Upload & Live AI vs Rules (40s):** Briefly explain (as clerk) drag-and-drop upload with elapsed-time stages and *"AI reads, Python checks, the clerk decides."*
4. **Error, Blur & Prompt-Injection Checks (60s):** Open `3_wrong_total.pdf` (`HIGH total`), `5_blurry.jpg` (`sharpness 112.85 < 200` → `NEEDS_REVIEW`), `4_no_number.png` (`null` invoice #), and `6_trick_text.pdf` (`9540.00` kept despite prompt injection).
5. **Exact & Potential Duplicate Detection (45s):** Open `2_same_invoice_new_scan.jpg` (`EXACT #1`) and `9_vendor_variant_dup.pdf` (`POTENTIAL #7`, click **Open `#7`** side-by-side).
6. **Split-Screen Safeguards & Audit History (45s):** Show the 55/45 independent scrolling layout, zoom/rotate/download controls, ordered sections `1 → 8`, disabled approve rules, and Audit Timeline.
