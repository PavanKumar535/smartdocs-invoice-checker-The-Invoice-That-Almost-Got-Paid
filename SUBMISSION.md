# Submission Content (Copy-Paste Ready)

## Repo link
`https://github.com/PavanKumar535/smartdocs-invoice-checker-The-Invoice-That-Almost-Got-Paid`
*(Original baseline preserved on `main`; all improvements, Demo Mode, split-screen responsive UI, blur detection, 9/9 live Gemini verification, Render config, and docs on branch `improvements-and-testing`.)*

## Demo video link
*Add your unlisted YouTube / Loom / Drive link after recording the 3–5 minute demo (script is in `README.md`).*

## Other link (deployed app)
*Deploy via `render.yaml` on Render (steps in `README.md`) and paste your live `https://<service>.onrender.com` URL here. Not yet deployed publicly because Render account login is required.*

## Demo access for reviewers
Open the deployed URL (or `http://localhost:8000` locally) and click **"Explore Demo Application"**. This starts an isolated read-only demo session containing all 9 synthetic invoices verified with Gemini — **no clerk username/password required**, and write endpoints return `403`.

## Summary (under 800 words)
I built **SmartDocs Invoice Checker**, a human-in-the-loop web application for a city council accounts team processing supplier PDFs and scans. Its core principle is simple: **AI reads the invoice, Python checks the maths, scan quality, and duplicates, and the human clerk decides.** The tool never auto-approves an invoice and never executes payments.

A clerk signs in securely (HTTP Basic Auth or signed `HttpOnly` cookie), uploads a PDF, PNG, or JPG (magic-byte check, 10 MB limit), and inspects the original document alongside extracted vendor details, invoice metadata, line items, and totals inside a responsive **55%/45% viewport-locked split-screen workbench** with independent scrolling, image zoom/rotate/reset, open/download controls, and 8 ordered review sections. Interviewers can click **"Explore Demo Application"** to inspect all 9 synthetic invoices in an isolated read-only sandbox without needing clerk credentials.

Gemini multimodal (`gemini-3.5-flash-lite`, verified live) extracts PDFs and scans directly without Tesseract. Deterministic Python `Decimal` rules (`app/rules.py`) validate required fields, ISO dates, line-item math, subtotal, discount, tax, and grand total (`±0.02` rounding tolerance) while parsing currency symbols (`₹`, `$`, `£`, `€`) and rejecting ambiguous formats like `100,50`. Pure-Pillow Laplacian edge-variance blur detection (`BLUR_THRESHOLD=200.0`) catches low-quality scans deterministically even when Gemini reads every word without flagging uncertainty.

Duplicate detection catches both exact matches (SHA-256 hash or normalized vendor + invoice number) and potential matches (same invoice number + total, or vendor + date + total). Exact duplicates cannot be approved, a database `UNIQUE` constraint (`approved_key`) blocks concurrent double approvals, potential duplicates and uncertain/blurry scans require a written review comment, every approval requires an explicit checkbox, and all actions are recorded in `audit_logs`.

What reviewers should look at:
- `app/rules.py` — strict `Decimal` currency/math validation, duplicate matching, and pure-Pillow Laplacian blur check.
- `app/main.py` — clerk auth vs. isolated read-only demo session (`403` on mutations), `/health`, PostgreSQL URL normalization, `approved_key` uniqueness, and 2-query list optimization.
- `app/demo_seed.py` — isolated 9-invoice synthetic demo dataset with live Python checks.
- `app/extract.py` — prompt-injection defence, `"Total Due"` mapping fix, and `mock` flag stripping.
- `app/static/index.html` — enterprise light-theme SaaS UI, Demo/Sign-In landing screen, responsive split-screen workspace, and XSS-safe DOM rendering.
- `VERIFICATION_LOG.md` — **24/24 automated tests** plus honest Run #1 (`6/9`) → Run #2 (`8/9`) → Run #3 (**`9/9`**) real Gemini extraction results.

## Assumptions you made
No council stakeholder answered questions yet, so I assumed: synthetic/fake data only sent to Gemini until privacy/DPA approval; PDF/PNG/JPG under 10 MB; one currency per invoice; `subtotal + tax - discount == total` within `0.02` tolerance; invoice numbers unique per normalized vendor; no credit notes/negative totals; single clerk login with one confirmation checkbox; no ERP/historical payment database integration; no automatic payment execution. Full 14-question table with consequences is in `QUESTIONS_AND_ASSUMPTIONS.md`.

## How you used AI tools
I separated development tools from runtime AI. Claude wrote the initial baseline (`main`), ChatGPT helped plan requirements, and Antigravity assisted with auditing, bug fixes, Demo Mode, responsive split-screen UI, blur detection, Render config, testing, and documentation (`improvements-and-testing`). Inside the app, Gemini only extracts JSON from untrusted invoice documents — it never validates math, checks scan quality, detects duplicates, approves invoices, or sends payments. Real fixes from live testing include strict currency parsing, `"Total Due"` → `total` (`6/9` → `8/9`), and deterministic Laplacian blur detection (`8/9` → `9/9`). Full disclosure is in `AI_USAGE.md`.

## Hours spent
*Fill in your actual hours spent before submitting.*
