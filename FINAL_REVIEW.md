# Final Review

## 1. Requirements Checklist

- [x] Upload PDF, PNG, JPG invoice (magic-byte check + 10 MB cap)
- [x] Multimodal Gemini extraction (configurable model, PDFs + scans without Tesseract)
- [x] Structured fields: vendor, invoice number, dates, PO, currency, line items, subtotal, tax, discount, total, amount due
- [x] Deterministic Python validation (`Decimal`, ±0.02 tolerance, dates, line items, subtotal, total)
- [x] Duplicate detection (`EXACT` hash / vendor+number; `POTENTIAL` number+total / vendor+date+total)
- [x] Safe-to-approve vs. needs-human-look status workflow (`READY_FOR_APPROVAL`, `NEEDS_REVIEW`, `DUPLICATE_FLAGGED`, `PROCESSING_FAILED`, `APPROVED`, `REJECTED`)
- [x] Professional, accessible, XSS-safe frontend workbench with side-by-side preview
- [x] Editable fields preserving `original` AI extraction with inline diff cues
- [x] Backend-enforced approval safeguards (checkbox, comments for uncertain/potential duplicates, blocks unresolved issues & exact duplicates, DB `UNIQUE` `approved_key`)
- [x] Rejection workflow requiring written reason
- [x] Append-only audit history (`UPLOAD`, `CORRECT`, `APPROVED`, `REJECTED`)
- [x] HTTP Basic Auth with constant-time secret comparison
- [x] MySQL 8 preserved as default DB (SQLite portable for tests)
- [x] Automated tests passing (`21/21`) + live HTTP smoke test verified
- [x] Expanded 9 synthetic sample invoices + aligned `truth.json`
- [x] Complete `README.md`, `QUESTIONS_AND_ASSUMPTIONS.md`, `AI_USAGE.md`, `SUBMISSION.md`, `VERIFICATION_LOG.md`
- [x] Original baseline backed up untouched on GitHub `main` (`bf291a4`); improvements isolated on branch `improvements-and-testing`
- [ ] **Remaining (needs your credentials/account):** Run `python verify.py` with a real `GEMINI_API_KEY`, update `VERIFICATION_LOG.md` with real extraction output, optionally deploy to Render + Aiven MySQL, and record 3–5 minute demo video.

## 2. Key Bugs Fixed on `improvements-and-testing`

1. Installed missing dependencies (`httpx`, `python-dotenv`, `pillow`) from `requirements.txt`.
2. Replaced Unix-only `sqlite:////tmp/test.db` in `tests/test_api.py` with portable `tempfile.gettempdir()`.
3. Upgraded `dec()` in `app/rules.py` to accept `₹`, `$`, `£`, `€`, ISO codes, and standard/Indian comma grouping while rejecting ambiguous formats (`100,50`, `12.34.56`, `abc`, `NaN`) and preserving raw printed strings.
4. Aligned `samples/5_blurry.jpg` expectation to `NEEDS_REVIEW` in `samples/truth.json`.
5. Replaced deprecated `datetime.utcnow` with timezone-aware UTC timestamps and guarded dictionary access in `app/main.py`.
6. Eliminated the $O(N^2)$ query pattern in `all_invoices()` by loading invoices once (deferring raw file BLOBs) and audit logs once (2 queries total).
7. Hardened `app/extract.py`: missing-key error handling, markdown-fence stripping, `mock` flag stripping so untrusted AI JSON can never impersonate mock mode, and explicit prompt-injection wording.
8. Added `/api/meta` and a prominent `MOCK AI MODE` vs `Gemini Live` indicator in the upgraded frontend workbench.

## 3. Actual Tests Executed

- `python -m pytest -v`: **21 passed, 0 failed** in `2.44s` (1 upstream Starlette deprecation warning for `httpx2`).
- Live `uvicorn` smoke test (`MOCK_AI=1` and `MOCK_AI=0` missing key): **All checks passed**, including confirming mutual duplicate blocking (`409` on both copies while duplicate is unresolved), `401` auth guard, `400` bad file rejection, `422` missing checkbox, `nosniff` header, and `PROCESSING_FAILED` fail-closed handling.

## 4. Honest Readiness Assessment (Challenge Rubric, 1–4)

| Criterion | Honest Assessment | What Would Push It to a Solid 4 |
|---|---|---|
| **Understanding the problem** | **Strong (3.5–4):** Directly targets double payments, silent retyping errors, untrusted invoice prompt injection, and council privacy constraints. 13 realistic questions & assumptions documented. | — |
| **Judgement** | **Strong (3.5–4):** Right-sized stack (FastAPI + MySQL + Gemini + zero-build HTML), no over-engineering, no fake payment automation, MySQL kept, `main` preserved. | Add a brief note explaining why HTTP Basic Auth / JSON columns were accepted for MVP. |
| **Execution** | **Solid now (3), ready for 4 after live run:** App, upgraded UI, safeguards, and 21 automated tests + live HTTP smoke test all work. | Run `verify.py` with a real `GEMINI_API_KEY` and record genuine Gemini errors/results in `VERIFICATION_LOG.md`, plus deploy or record the 3–5 min video. |
| **Communication** | **Strong (3.5–4):** Exact README headings, transparent `AI_USAGE.md`, honest `VERIFICATION_LOG.md` with zero fabricated claims. | Paste final repo/video/live links and actual hours spent into `SUBMISSION.md`. |
