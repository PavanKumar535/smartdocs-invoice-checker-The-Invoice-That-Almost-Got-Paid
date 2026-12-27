# Submission Content (Copy-Paste Ready)

## Repo link
`https://github.com/PavanKumar535/smartdocs-invoice-checker-The-Invoice-That-Almost-Got-Paid`
*(Original baseline preserved on `main`; reviewed improvements, tests, frontend upgrade, and docs on branch `improvements-and-testing`.)*

## Demo video link
*Add your unlisted YouTube / Loom / Drive link after recording the 3–5 minute demo (plan is in `README.md`).*

## Other link (deployed app)
*Add your live Render/hosting URL after deploying with your credentials.*

## Summary (under 800 words)
I built **SmartDocs Invoice Checker**, a small human-in-the-loop web tool designed for a city council accounts team processing supplier PDFs and scans. Its core principle is simple: **AI reads the invoice, Python checks the maths and flags duplicates, and the human clerk decides.** The tool never auto-approves an invoice and never executes payments.

A clerk signs in via HTTP Basic Auth, uploads a PDF, PNG, or JPG (validated by magic bytes and capped at 10 MB), and inspects the original document side-by-side with the extracted vendor details, invoice metadata, line items, and totals. Gemini multimodal (`gemini-3.5-flash-lite`, configurable via `GEMINI_MODEL`) reads PDFs and images directly without Tesseract. Deterministic Python `Decimal` rules (`app/rules.py`) then check required fields, ISO dates, line-item math, subtotal, discount, tax, and grand total with a `0.02` rounding tolerance — supporting currency symbols (`₹`, `$`, `£`, `€`) while rejecting ambiguous formats like `100,50` and preserving the original extracted values untouched for human review.

Duplicate detection checks both exact matches (SHA-256 file hash or normalized vendor + invoice number) and potential matches (same invoice number + total, or vendor + date + total). An exact duplicate cannot be approved at all, and a database-level `UNIQUE` constraint (`approved_key`) blocks concurrent double approvals. Potential duplicates and AI `uncertain_fields` require a written review comment, every approval requires an explicit confirmation checkbox, and all actions (`UPLOAD`, `CORRECT` with before/after diffs, `APPROVED`, `REJECTED`) are recorded in `audit_logs`.

What reviewers should look at:
- `app/rules.py` — strict `Decimal` currency/number validation and duplicate matching.
- `app/main.py` — backend approval safeguards, `approved_key` uniqueness, deferred BLOB list query optimization, and audit logging.
- `app/extract.py` — prompt-injection defence, `mock` flag stripping, and clear separation between `MOCK_AI=1` and live Gemini extraction.
- `app/static/index.html` — clean, accessible, XSS-safe zero-build review workbench with inline `(AI: ...)` edit badges.
- `tests/` — 21 automated tests passing (`python -m pytest -v`) plus live `uvicorn` smoke test results documented in `VERIFICATION_LOG.md`.

**Verification status:** All 21 automated tests and live local HTTP smoke tests pass. Nine synthetic test invoices (including blurry scan, wrong total, missing number, prompt injection, currency/discount multi-line, `DD/MM/YYYY` date, and vendor-variant duplicate) are ready in `samples/`; live Gemini extraction results are clearly marked pending in `VERIFICATION_LOG.md` until run with a `GEMINI_API_KEY`.

## Assumptions you made
No council stakeholder has answered my questions yet, so I assumed: test/fake data only sent to Gemini until privacy/DPA approval; PDF/PNG/JPG under 10 MB; one currency per invoice; `subtotal + tax - discount == total` within `0.02` tolerance; invoice numbers unique per normalized vendor; no credit notes or negative totals; single clerk login with one confirmation checkbox; no ERP/historical payment database integration; no automatic payment execution. Full 13-question table with consequences is in `QUESTIONS_AND_ASSUMPTIONS.md`.

## How you used AI tools
I separated development tools from runtime AI. Claude wrote the initial baseline (preserved on `main`), ChatGPT helped with planning/requirements, and Antigravity assisted with auditing, fixing bugs, upgrading the frontend, expanding tests/samples, running local tests, and writing docs on `improvements-and-testing`. Inside the app, the Gemini API only extracts structured JSON from untrusted invoice documents — it never validates math, detects duplicates, approves invoices, or sends payments. Key fixes made after review include strict currency parsing, aligning `5_blurry.jpg` to `NEEDS_REVIEW`, Windows-portable test DB setup, timezone-aware UTC timestamps, removing an $O(N^2)$ list query loop, and keeping verification reporting strictly honest. Full details are in `AI_USAGE.md`.

## Hours spent
*Fill in your actual hours spent before submitting.*
