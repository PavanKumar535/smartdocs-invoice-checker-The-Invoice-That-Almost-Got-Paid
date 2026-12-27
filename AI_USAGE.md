# AI Usage Disclosure

I keep two uses of AI clearly separated in this project:

1. **AI tools used to help develop the application** (coding assistants).
2. **Gemini API used inside the application** at runtime to read uploaded invoices.

---

## 1. AI Tools Used During Development

- **Claude:** Generated the initial baseline codebase (`invoice-checker-v2`), initial tests, sample script, and draft documentation from my requirements. That original baseline is preserved untouched on the `main` branch (`bf291a4`) for transparency.
- **ChatGPT:** Used for planning discussions, clarifying challenge requirements, and structuring project documentation/checklists.
- **Antigravity (coding agent):** Audited the existing project on branch `improvements-and-testing`, diagnosed the Windows `MySQL80` error `1045`, moved an accidentally placed key from `.env.example` into gitignored `.env`, fixed bugs, expanded tests and synthetic samples, upgraded the frontend HTML/CSS/JS workbench, ran live `gemini-3.5-flash-lite` verification across all 9 samples (Run #1 and Run #2), and updated documentation.

## 2. Gemini API Used Inside the Application

- **Model:** Configurable via `GEMINI_MODEL` (default & verified live: **`gemini-3.5-flash-lite`** via `GET /v1beta/models` → HTTP `200`, 50 `generateContent` models available).
- **Role:** Multimodal extraction **only** — reading printed text from PDFs, PNGs, and JPGs into structured JSON (`vendor_name`, `invoice_number`, dates, line items, totals, `uncertain_fields`).
- **Boundaries:** Gemini **never** validates math, checks duplicates, approves invoices, or executes payments. All invoice text is treated as untrusted data to defend against prompt injection (verified on `6_trick_text.pdf`).
- **Mock mode vs. real AI:** Setting `MOCK_AI=1` returns clearly labelled placeholder data (`"mock": true` plus a prominent UI warning banner) so offline tests never pretend mock output is real AI extraction.

## 3. What I Reviewed, Tested, and Changed After AI Generation

1. **Currency parsing bug (`app/rules.py`):** Original `dec()` only stripped commas, failing on `£3,540.00`, `₹1,500.00`, `$100.00`, `€250.50`. Fixed with strict regex parsing that preserves original extracted strings and rejects ambiguous formats (`100,50`, `12.34.56`).
2. **Real Gemini `"Total Due"` mapping bug (`app/extract.py`):** Live Run #1 scored `6/9` because Gemini mapped `"Total Due: GBP 2,540.00"` into `amount_due` and left `total: null` on samples #7 and #9. Updating the extraction prompt to copy `"Total Due"` into both `total` and `amount_due` raised Run #2 to **`8/9`**.
3. **Blurry-scan limitation (`5_blurry.jpg`):** Gemini read every field on `5_blurry.jpg` accurately in `2.08s` and returned `uncertain_fields: []` (failing the `NEEDS_REVIEW` expectation). Kept the failure reported honestly in `VERIFICATION_LOG.md` as a real limitation: production needs deterministic Python blur scoring rather than relying only on LLM self-doubt.
4. **Windows portability & SQLite fallback (`app/main.py`, `tests/test_api.py`):** Replaced `/tmp/test.db` with `tempfile.gettempdir()`, installed missing packages (`httpx`, `python-dotenv`, `pillow`), and added `check_same_thread=False` strictly for SQLite URLs without altering MySQL 8 defaults.
5. **Security catch (`.env.example`):** Caught that a newly generated Gemini key and `CLERK_PASS` had been pasted into tracked `.env.example` instead of gitignored `.env`. Moved both into `.env` without printing secrets and restored `.env.example` to empty defaults before anything was committed.
6. **Performance & Python 3.12 cleanup (`app/main.py`):** Replaced deprecated `datetime.utcnow` with timezone-aware UTC timestamps, added safe `.get()` checks, and eliminated the $O(N^2)$ per-invoice database query loop in `all_invoices()` (now 2 queries total, deferring raw file BLOBs).
7. **Mutual duplicate blocking (live smoke test):** Uploading a duplicate before approving the original blocked **both** copies with `409` until one was rejected.
8. **Frontend upgrade & split-screen workspace (`app/static/index.html`):** Built an enterprise light-theme SaaS workbench with a viewport-locked 55/45 split-screen review layout, independent scrolling, zoom/rotate/reset/download controls, ordered sections `1 → 8`, and mobile/tablet responsive breakpoints.
9. **Deterministic blur detection (`app/rules.py`):** Added pure-Pillow Laplacian edge-variance sharpness scoring (`BLUR_THRESHOLD=200.0`: sharp `424.27–603.52` vs. blurry `112.85`), turning Run #2 (`8/9`) into Run #3 (**`9/9`**) without trusting LLM self-doubt alone.
10. **Isolated Demo Mode & Render config (`app/demo_seed.py`, `app/main.py`, `render.yaml`, `Dockerfile`):** Added one-click **"Explore Demo Application"** with read-only synthetic data (`403` on writes, zero personal credentials leaked), `/health`, `HttpOnly` signed cookie auth, and PostgreSQL URL normalization.
