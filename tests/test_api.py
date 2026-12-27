import os
os.environ.update(DATABASE_URL=os.getenv("TEST_DATABASE_URL", "sqlite:////tmp/test.db"), CLERK_USER="c", CLERK_PASS="p", MOCK_AI="1")
from fastapi.testclient import TestClient
from app.main import app, Base, engine
Base.metadata.drop_all(engine); Base.metadata.create_all(engine)
c = TestClient(app); c.auth = ("c", "p")
def up(body=b"%PDF-a"): return c.post("/api/invoices", files={"file": ("a.pdf", body)})
def decide(i, **k): return c.post(f"/api/invoices/{i}/decision", json=k).status_code
def test_login_needed(): assert c.get("/api/invoices", auth=("c", "no")).status_code == 401
def test_bad_file(): assert up(b"hello").status_code == 400
def test_flow():
    a = up().json()
    assert a["status"] == "READY_FOR_APPROVAL"
    assert decide(a["id"], approve=True) == 422
    assert decide(a["id"], approve=True, confirmed=True) == 200
    b = up().json()
    assert b["status"] == "DUPLICATE_FLAGGED"
    assert decide(b["id"], approve=True, confirmed=True) == 409
    assert decide(b["id"], approve=False) == 422
    assert decide(b["id"], approve=False, comment="copy") == 200
