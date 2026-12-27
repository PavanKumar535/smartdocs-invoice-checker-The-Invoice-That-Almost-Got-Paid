# AI Usage Disclosure

I keep two uses of AI clearly separated in this project:

1. **AI tools used to help develop the application** (coding assistants).
2. **Gemini API used inside the application** at runtime to read uploaded invoices.

---

## 1. AI Tools Used During Development

- **Claude:** Generated the initial baseline codebase (`invoice-checker-v2`), initial tests, sample script, and draft documentation from my requirements. That original baseline is preserved untouched on the `main` branch (`bf291a4`) for transparency.
- **ChatGPT:** Used for planning discussions, clarifying challenge requirements, and structuring project documentation/checklists.
- **Antigravity (coding agent):** Audited the existing project on branch `improvements-and-testing`, helped fix bugs, expanded automated tests and synthetic samples, upgraded the frontend HTML/CSS/JS workbench, ran local `pytest` and live `uvicorn` smoke tests, and updated documentation.

## 2. Gemini API Used Inside the Application

- **Model:** Configurable via `GEMINI_MODEL` (default: `gemini-3.5-flash-lite`), called directly over HTTPS with `GEMINI_API_KEY` from `.env`.
- **Role:** Multimodal extraction **only** — reading printed text from PDFs, PNGs, and JPGs into structured JSON (`vendor_name`, `invoice_number`, dates, line items, totals, `uncertain_fields`).
- **Boundaries:** Gemini **never** validates math, checks duplicates, approves invoices, or executes payments. All invoice text is treated as untrusted data to defend against prompt injection.
- **Mock mode vs. real AI:** Setting `MOCK_AI=1` returns clearly labelled placeholder data (`"mock": true` plus a prominent UI warning banner) so tests and offline demos never pretend mock output is real AI extraction.

## 3. What I Reviewed, Tested, and Changed After AI Generation

Reviewing the original baseline caught several concrete issues that were fixed on `improvements-and-testing`:

1. **Currency parsing bug in `app/rules.py`:** The original `dec()` only stripped commas, so valid printed amounts like `£3,540.00`, `₹1,500.00`, `$100.00`, or `€250.50` failed validation as invalid numbers. Fixed with strict regex parsing that preserves original extracted strings and rejects ambiguous formats like `100,50` or `12.34.56`.
2. **Blurry sample expectation mismatch:** `samples/truth.json` originally marked `5_blurry.jpg` as `READY_FOR_APPROVAL`, contradicting `README.md` (`Needs review`) and the safety principle that uncertain fields require human review. Aligned `truth.json` to `NEEDS_REVIEW`.
3. **Windows portability & missing dependencies:** `tests/test_api.py` hardcoded `sqlite:////tmp/test.db` (Unix-only) and `httpx`, `python-dotenv`, and `pillow` were missing from the local environment. Fixed to use `tempfile.gettempdir()` and installed dependencies from `requirements.txt`.
4. **Performance & Python 3.12 cleanup in `app/main.py`:** Replaced deprecated `datetime.utcnow` with timezone-aware UTC timestamps, used safer `.get()` dictionary access, and eliminated the $O(N^2)$ per-invoice database query loop in `all_invoices()` by loading invoices (deferring raw file BLOBs) and audit logs in 2 queries total.
5. **Mutual duplicate blocking discovered in live smoke test:** During live `uvicorn` testing, uploading a duplicate file before approving the first copy caused **both** invoices to return `409` on approval until the duplicate copy was rejected — confirming the safeguard works fail-closed.
6. **Frontend clarity:** Upgraded the minimal HTML form into a clean, accessible Accounts Payable review workbench with clear mode indicators (`MOCK AI MODE` vs `Gemini Live`), inline diff cues (`Edited (AI: ...)`), drag-and-drop upload, filterable queue, pre-approval check pills, and an audit timeline — still zero-build HTML/CSS/JS so I can explain every line.
7. **Honest verification tracking:** Refused to fabricate live Gemini results when no `GEMINI_API_KEY` was configured; recorded verified `pytest` (21/21) and live HTTP smoke-test results separately from pending live Gemini sample runs in `VERIFICATION_LOG.md`.
