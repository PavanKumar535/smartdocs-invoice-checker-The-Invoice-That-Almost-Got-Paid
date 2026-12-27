"""Run with the app started on an EMPTY database and MOCK_AI=0. Writes VERIFICATION_LOG.md."""
import json, os, httpx
from dotenv import load_dotenv
load_dotenv()
c = httpx.Client(base_url=os.getenv("BASE_URL", "http://localhost:8000"), auth=(os.environ["CLERK_USER"], os.environ["CLERK_PASS"]), timeout=120)
if c.get("/api/invoices").raise_for_status().json(): raise SystemExit("Use an empty database first.")
rows = ["# Verification log", "Compared with samples/truth.json. Also check each file by eye.", "", "| File | Result | What was wrong |", "|---|---|---|"]
for name, want in json.load(open("samples/truth.json")).items():
    v = c.post("/api/invoices", files={"file": (name, open("samples/" + name, "rb"))}).raise_for_status().json()
    if v["data"].get("mock"): raise SystemExit("Set MOCK_AI=0 and restart.")
    got = {**v["data"], "status": v["status"]}
    def same(k):
        if k == "total" and got.get(k) is not None: return float(str(got[k]).replace(",", "")) == float(want[k])
        return got.get(k) == want[k]
    bad = [f"{k}: expected {want[k]}, got {got.get(k)}" for k in want if not same(k)]
    rows.append(f"| {name} | {'FAIL' if bad else 'PASS'} | {'; '.join(bad) or '-'} |")
open("VERIFICATION_LOG.md", "w").write("\n".join(rows) + "\n"); print("\n".join(rows))
