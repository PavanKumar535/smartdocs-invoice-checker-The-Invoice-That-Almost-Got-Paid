# Final Review

## 1. Requirements Checklist

- [x] Upload PDF, PNG, JPG invoice (magic-byte check + 10 MB cap)
- [x] Multimodal Gemini extraction verified live (`gemini-3.5-flash-lite`, HTTP `200`, `MOCK_AI=0`)
- [x] Structured fields: vendor, address, email, tax ID, invoice #, dates, PO, currency, line items, subtotal, tax, discount, total, amount due
- [x] Deterministic Python validation (`Decimal`, ±0.02 tolerance, dates, line items, subtotal, total)
- [x] Duplicate detection (`EXACT` hash / vendor+number; `POTENTIAL` number+total / vendor+date+total)
- [x] Safe-to-approve vs. needs-human-look status workflow
- [x] Professional, accessible, XSS-safe frontend workbench with side-by-side preview
- [x] Editable fields preserving `original` AI extraction with inline diff cues
- [x] Backend-enforced approval safeguards (checkbox, comments for uncertain/potential duplicates, blocks unresolved issues & exact duplicates, DB `UNIQUE` `approved_key`)
- [x] Rejection workflow requiring written reason
- [x] Append-only audit history (`UPLOAD`, `CORRECT`, `APPROVED`, `REJECTED`)
- [x] HTTP Basic Auth with constant-time secret comparison
- [x] MySQL 8 preserved as default production DB; SQLite (`verify.db`) verified for local testing
- [x] Automated tests passing (`21/21`) + live HTTP smoke test verified
- [x] Real Gemini extraction run across all 9 synthetic invoices (`6/9` Run #1 → prompt fix → **`8/9` Run #2**)
- [x] Complete `README.md`, `QUESTIONS_AND_ASSUMPTIONS.md`, `AI_USAGE.md`, `SUBMISSION.md`, `VERIFICATION_LOG.md`
- [x] Original baseline backed up untouched on GitHub `main` (`bf291a4`); all improvements on `improvements-and-testing`
- [ ] **Remaining (your decision):** Resolve local `MySQL80` password/dedicated user if you want MySQL instead of SQLite locally, optionally deploy (Render + Aiven MySQL), record the 3–5 minute demo video, fill in hours spent, and merge PR to `main` when ready.

## 2. Actual Tests Executed (2026-12-27)

- **`python -m pytest -v`:** **21 passed, 0 failed** (1 harmless upstream Starlette `httpx2` warning).
- **Gemini API connectivity:** `GET /v1beta/models` → HTTP `200`, 50 `generateContent` models listed; `gemini-3.5-flash-lite` confirmed available.
- **Live Gemini Run #1:** `6 / 9` passed — caught `"Total Due"` mapping to `amount_due` instead of `total` on #7 & #9.
- **Live Gemini Run #2 (after prompt fix):** **`8 / 9` passed** (~2.0–2.6s per invoice). Only remaining mismatch: `5_blurry.jpg` was read accurately with `uncertain_fields: []` (returned `READY_FOR_APPROVAL` instead of `NEEDS_REVIEW`).
- **Live `uvicorn` smoke test:** Verified `/`, `/docs`, `/api/meta`, `401` auth guard, `400` invalid file, `422` checkbox guard, mutual duplicate `409` blocking, `nosniff` header, and `MissingAPIKey` → `PROCESSING_FAILED`.

## 3. Security & Environment Fixes

- Diagnosed MySQL error `1045`: Windows `MySQL80` service is running on port `3306` while Docker Desktop is stopped, so `localhost:3306` hits native `MySQL80` (whose root password is not `devpass`). Did not reset root or alter any existing DB.
- Caught that the user's new Gemini API key and `CLERK_PASS` had been pasted into tracked `.env.example`. Moved both safely into gitignored `.env` (never printed/committed) and restored `.env.example` to clean placeholders.
- Added SQLite `check_same_thread=False` (only when `DATABASE_URL` starts with `sqlite`) in `app/main.py`.

## 4. Honest Readiness Assessment (Challenge Rubric, 1–4)

| Criterion | Score Assessment | Notes |
|---|---|---|
| **Understanding the problem** | **4 / 4** | Targets double payments, silent retyping errors, prompt injection, and council privacy constraints; 14 council questions & assumptions documented. |
| **Judgement** | **4 / 4** | Right-sized stack, no over-engineering, no fake payment automation, MySQL default preserved, safe SQLite local fallback, `main` untouched. |
| **Execution** | **3.5–4 / 4** | App works end-to-end with real `gemini-3.5-flash-lite` extraction (`8/9` verified, Run #1→#2 iteration documented), upgraded workbench UI, `21/21` automated tests passing. Record demo video / deploy to lock in a solid 4. |
| **Communication** | **4 / 4** | Exact README template, transparent `AI_USAGE.md`, honest `VERIFICATION_LOG.md` documenting real failures (`Total Due` bug fixed, `5_blurry.jpg` limitation kept visible). |
