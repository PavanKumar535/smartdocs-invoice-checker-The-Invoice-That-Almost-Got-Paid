# The Invoice That Almost Got Paid: Pavan Kumar Bapatla
## The problem, in my words
Clerks type invoices by hand, so there are mistakes and one double payment. AI reads, Python checks, the clerk decides. Nothing is paid.
## Questions I'd ask (no answers yet) and Assumptions I made
| Question | Assumption |
|---|---|
| Which currencies and tax rules? | One currency per invoice; only subtotal + tax - discount is checked |
| What rounding difference is OK? | 0.02 |
| Are invoice numbers unique per vendor? | Yes |
| Who can approve? Two people for big amounts? | One clerk login, one approval |
| Are credit notes used? | No; total must be above 0 |
| Can invoices go to Google's AI? | Only test invoices; free tier may use data to improve products |
| Is there old payment data? | No; duplicates are checked only inside this tool |

## What I built and how to run it
FastAPI, MySQL, Gemini, one HTML page. Gemini reads PDFs and scans directly, so no Tesseract.

    docker compose up -d      # wait about 30 seconds
    pip install -r requirements.txt
    cp .env.example .env      # set password; add key and MOCK_AI=0 for real reading
    uvicorn app.main:app --reload

Open http://localhost:8000. Tests: `python -m pytest`
## Known limits
No React, migrations, separate vendor or line-item tables, pagination, search or role control. Invoice data is JSON; files are in the database. Tax per line is not checked. A vendor name spelled differently can be only a "potential" match or be missed. Two copies approved together are blocked by a unique key.
## How I checked it works
Automatic tests cover the rules only. Fill this log with real results:

| Test invoice | Expected | What the tool got wrong | How I checked |
|---|---|---|---|
| Clean PDF | Ready | | |
| Blurry phone photo | Needs review | | |
| Wrong total | HIGH total issue | | |
| Same file twice | Exact duplicate | | |
| Same invoice, new scan | Exact duplicate | | |
| Missing invoice number | HIGH issue | | |

## How I used AI tools
Claude wrote the first version of the code from my requirements. Transcript: (add link). (Add what you tested and changed.)
## What I'd do next with more time
Alembic, vendor matching, tax checks, search, real user accounts.
## Demo: (add video link)

## Test invoices and log
`python make_samples.py` makes 6 fake invoices (same file twice is covered in tests). Start the app on an empty database with a real key, then `python verify.py`.
## Deploy (free hosting)
1. Make a free MySQL database (for example Aiven). Check whether it needs SSL.
2. Make a free Docker web service (for example Render) from the GitHub repo.
3. Set DATABASE_URL (mysql+pymysql://...), CLERK_USER, CLERK_PASS, GEMINI_API_KEY, MOCK_AI=0 there. Never put them in GitHub.
