# SmartDocs Invoice Checker – Submission

## Repo link

https://github.com/PavanKumar535/smartdocs-invoice-checker-The-Invoice-That-Almost-Got-Paid

The completed implementation, Demo Mode, responsive split-screen UI, blur detection, verification results, and documentation are merged into the `main` branch.

Latest deployment commit: `c296715`

## Demo video link

https://drive.google.com/file/d/1NDkbJaU6VZGnz8xbtJGmgJ35iV25iMIj/view?usp=drivesdk

## Other link – Deployed application

https://smartdocs-invoice-checker-8yl1.onrender.com

**Deployment status:** Successfully deployed on Render.

## AI conversation transcript links

These shared conversations document my AI-assisted development process:

- **ChatGPT:** https://chatgpt.com/share/6b31138c-dcd8-83ee-985e-beed35cb0590
- **Claude:** https://claude.ai/share/58837913-2fef-4595-b795-e949572b6575

## Demo access for reviewers

Open the deployed application:

https://smartdocs-invoice-checker-8yl1.onrender.com

Click **Explore Demo Application**.

This starts an isolated, read-only demo session containing nine synthetic invoices. No clerk username or password is required.

Demo Mode allows reviewers to explore invoice extraction, validation, duplicate detection, and review results. Uploading, editing, approving, and rejecting are disabled in this mode, and mutation endpoints return `403`.

The demo uses synthetic data and does not expose production invoice records.

## Summary

I built **SmartDocs Invoice Checker**, a human-in-the-loop web application for a city council accounts team processing supplier PDFs and scanned invoices.

Its core principle is:

**AI reads the invoice, Python checks the maths and document quality, and the human clerk decides.**

The application never automatically approves an invoice or executes payments.

A clerk can sign in securely using HTTP Basic Authentication or a signed `HttpOnly` cookie, upload a PDF, PNG, or JPG, and inspect the original document alongside extracted vendor details, invoice metadata, line items, and totals.

The application includes a responsive split-screen workbench with independent scrolling, image zoom, rotation, reset, open and download controls, and eight ordered review sections.

Reviewers can click **Explore Demo Application** to inspect nine synthetic invoices in an isolated, read-only environment without requiring clerk credentials.

### AI extraction and validation

Google Gemini multimodal (`gemini-3.5-flash-lite`) extracts information directly from PDFs and scanned images.

Deterministic Python validation in `app/rules.py` uses `Decimal` to check:

- Required invoice fields.
- Invoice dates.
- Line-item calculations.
- Subtotal, discount, tax, and grand total.
- Currency symbols such as ₹, $, £, and €.
- Arithmetic differences within a ±0.02 rounding tolerance.
- Ambiguous number formats such as `100,50`.

Pillow-based Laplacian edge-variance blur detection (`BLUR_THRESHOLD=200.0`) identifies low-quality scans deterministically, even when Gemini successfully reads the document.

### Duplicate detection and approval safeguards

The application detects:

- Exact duplicates using SHA-256 hashes or normalized vendor and invoice numbers.
- Potential duplicates using invoice number and total, or vendor, date, and total.

Additional safeguards include:

- Exact duplicates cannot be approved.
- A database `UNIQUE` constraint on `approved_key` helps prevent concurrent double approvals.
- Potential duplicates and uncertain or blurry scans require a written review comment.
- Approval requires an explicit confirmation checkbox.
- Important actions are recorded in the `audit_logs` table.

### Important implementation files

Reviewers can inspect the following files in the GitHub repository:

- `app/rules.py` — Decimal-based financial validation, currency parsing, duplicate matching, and blur detection.
- `app/main.py` — Authentication, isolated Demo Mode, mutation restrictions, health endpoint, PostgreSQL URL normalization, and database safeguards.
- `app/demo_seed.py` — Nine-invoice synthetic demo dataset.
- `app/extract.py` — Gemini extraction, prompt-injection defence, total-field mapping, and mock-mode handling.
- `app/static/index.html` — Responsive interface, Demo/Sign-In landing page, split-screen workspace, and safe DOM rendering.
- `VERIFICATION_LOG.md` — Automated tests and real Gemini verification results.
- `QUESTIONS_AND_ASSUMPTIONS.md` — Stakeholder questions and development assumptions.
- `AI_USAGE.md` — Detailed disclosure of AI-assisted development.

### Verification results

The project includes:

- **24/24 automated tests passed.**
- JavaScript syntax validation completed successfully.
- Three documented real Gemini verification runs:
  - Run #1: 6/9.
  - Run #2: 8/9.
  - Run #3: 9/9.

The verification log preserves earlier failures and explains the improvements made, including the `Total Due` mapping correction and deterministic blur detection.

## Assumptions you made

As no council stakeholder answers were available, I made the following assumptions:

1. Synthetic or fake data only should be sent to Gemini until privacy and data-processing approval is obtained.
2. Supported uploads are PDF, PNG, and JPG files under 10 MB.
3. Each invoice contains one currency.
4. The financial calculation follows `subtotal + tax - discount = total`, within a 0.02 tolerance.
5. Invoice numbers should be unique per normalized vendor.
6. Credit notes and negative invoice totals are outside the initial scope.
7. The initial implementation uses a single clerk login and an explicit approval confirmation.
8. ERP and historical payment database integration are outside the initial scope.
9. The application must never execute payments automatically.
10. Uncertain, incomplete, duplicate, or poor-quality invoices should require human review.

The full stakeholder question table and consequences of these assumptions are documented in `QUESTIONS_AND_ASSUMPTIONS.md`.

## How you used AI tools

I used multiple AI tools during development and separated development assistance from runtime AI.

- **Claude:** Assisted with the initial project baseline.
- **ChatGPT:** Helped understand the requirements, plan implementation, review approaches, and prepare documentation.
- **Antigravity:** Assisted with code auditing, debugging, implementation improvements, Demo Mode, responsive UI, blur detection, deployment configuration, testing, and documentation.
- **Google Gemini:** Integrated into the application for invoice information extraction.

Gemini only extracts structured information from untrusted invoice documents. It does not independently validate financial calculations, detect duplicates, check scan quality, approve invoices, or execute payments.

Live testing helped identify and fix issues such as strict currency parsing, mapping `Total Due` to the correct total field, and deterministic Laplacian blur detection.

The verification results and development process are documented in `VERIFICATION_LOG.md` and `AI_USAGE.md`.

Shared AI conversation transcripts:

- ChatGPT: https://chatgpt.com/share/6b31138c-dcd8-83ee-985e-beed35cb0590
- Claude: https://claude.ai/share/58837913-2fef-4595-b795-e949572b6575

## Hours spent

**Total development time:** [Enter your actual approximate hours before submitting.]
