import copy
import os
import tempfile
import httpx

TEST_DB_PATH = os.path.join(tempfile.gettempdir(), "smartdocs_invoice_checker_test.db").replace("\\", "/")
os.environ.update(
    DATABASE_URL=os.getenv("TEST_DATABASE_URL", f"sqlite:///{TEST_DB_PATH}"),
    CLERK_USER="c",
    CLERK_PASS="p",
    MOCK_AI="1",
)

from fastapi.testclient import TestClient
from app import extract as extract_mod
from app.main import Base, app, engine

Base.metadata.drop_all(engine)
Base.metadata.create_all(engine)
client = TestClient(app)
client.auth = ("c", "p")


def up(name="a.pdf", body=b"%PDF-1.4 sample"):
    return client.post("/api/invoices", files={"file": (name, body)})


def decide(i, **k):
    return client.post(f"/api/invoices/{i}/decision", json=k)


def test_login_needed():
    assert client.get("/api/invoices", auth=("c", "no")).status_code == 401
    assert client.get("/api/meta", auth=("c", "p")).json()["mock_ai"] is True


def test_bad_file_rejected():
    assert up("notes.txt", b"hello").status_code == 400
    assert up("fake.pdf", b"not-actually-a-pdf").status_code == 400


def test_mock_flow_never_auto_approves_and_blocks_exact_duplicate():
    a = up("first.pdf", b"%PDF-1.4 invoice-A").json()
    assert a["status"] == "READY_FOR_APPROVAL"
    assert a["data"]["mock"] is True
    assert decide(a["id"], approve=True).status_code == 422
    assert decide(a["id"], approve=True, confirmed=True).status_code == 200

    # Same file uploaded again under a different filename
    b = up("renamed_copy.pdf", b"%PDF-1.4 invoice-A").json()
    assert b["status"] == "DUPLICATE_FLAGGED"
    assert any(d["kind"] == "EXACT" for d in b["duplicates"])
    assert decide(b["id"], approve=True, confirmed=True).status_code == 409
    assert decide(b["id"], approve=False).status_code == 422
    assert decide(b["id"], approve=False, comment="Duplicate copy").status_code == 200

    # Closed invoice cannot be edited or re-decided
    assert client.put(f"/api/invoices/{a['id']}", json=a["data"]).status_code == 409
    assert decide(a["id"], approve=False, comment="too late").status_code == 409


def test_validation_error_and_missing_number_block_approval(monkeypatch):
    bad_data = {
        "vendor_name": "Civic Printers",
        "invoice_number": None,
        "invoice_date": "2026-12-01",
        "items": [{"description": "Flyers", "quantity": "10", "unit_price": "10", "line_total": "100"}],
        "subtotal": "100",
        "tax": "20",
        "total": "999",
        "uncertain_fields": [],
    }
    monkeypatch.setattr("app.main.extract", lambda content, mime: copy.deepcopy(bad_data))
    v = up("bad_math.pdf", b"%PDF-1.4 bad-math").json()
    assert v["status"] == "NEEDS_REVIEW"
    issue_fields = {i["field"] for i in v["issues"]}
    assert "invoice_number" in issue_fields
    assert "total" in issue_fields
    assert decide(v["id"], approve=True, confirmed=True).status_code == 409

    # Fix errors -> clerk correction preserves original AI values
    fixed = {**bad_data, "invoice_number": "CP-55", "total": "120"}
    v2 = client.put(f"/api/invoices/{v['id']}", json=fixed).json()
    assert v2["status"] == "READY_FOR_APPROVAL"
    assert v2["original"]["total"] == "999"
    assert v2["data"]["total"] == "120"
    assert decide(v["id"], approve=True, confirmed=True).status_code == 200


def test_uncertain_fields_require_comment(monkeypatch):
    blurry = {
        "vendor_name": "Blurry Vendor",
        "invoice_number": "BV-10",
        "invoice_date": "2026-12-04",
        "items": [{"description": "Ink", "quantity": "1", "unit_price": "50", "line_total": "50"}],
        "subtotal": "50",
        "tax": "0",
        "total": "50",
        "uncertain_fields": ["invoice_number"],
    }
    monkeypatch.setattr("app.main.extract", lambda content, mime: copy.deepcopy(blurry))
    v = up("blurry.jpg", b"\xff\xd8\xff\xe0blurry-data").json()
    assert v["status"] == "NEEDS_REVIEW"
    assert decide(v["id"], approve=True, confirmed=True).status_code == 422
    assert decide(v["id"], approve=True, confirmed=True, comment="Verified BV-10 against scan").status_code == 200


def test_missing_api_key_and_extraction_failure(monkeypatch):
    monkeypatch.setenv("MOCK_AI", "0")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    v = up("no_key.pdf", b"%PDF-1.4 no-key").json()
    assert v["status"] == "PROCESSING_FAILED"
    assert v["data"]["error"] == "MissingAPIKey"
    assert decide(v["id"], approve=True, confirmed=True).status_code == 409

    # Simulate Gemini API error (e.g., 500 or network failure)
    monkeypatch.setenv("GEMINI_API_KEY", "test-dummy-key")
    def fail_post(*args, **kwargs):
        req = httpx.Request("POST", "https://example.com")
        resp = httpx.Response(503, request=req)
        raise httpx.HTTPStatusError("Service Unavailable", request=req, response=resp)

    monkeypatch.setattr(extract_mod.httpx, "post", fail_post)
    v2 = up("api_fail.pdf", b"%PDF-1.4 api-fail").json()
    assert v2["status"] == "PROCESSING_FAILED"
    assert v2["data"]["error"] == "HTTPStatusError"
    assert "test-dummy-key" not in str(v2)
    assert decide(v2["id"], approve=True, confirmed=True).status_code == 409


def test_invalid_ai_json_and_mock_flag_stripped(monkeypatch):
    monkeypatch.setenv("MOCK_AI", "0")
    monkeypatch.setenv("GEMINI_API_KEY", "test-dummy-key")

    class FakeResp:
        def __init__(self, text):
            self._text = text
        def raise_for_status(self):
            pass
        def json(self):
            return {"candidates": [{"content": {"parts": [{"text": self._text}]}}]}

    monkeypatch.setattr(extract_mod.httpx, "post", lambda *a, **k: FakeResp("not valid json"))
    v = up("bad_json.pdf", b"%PDF-1.4 bad-json").json()
    assert v["status"] == "PROCESSING_FAILED"

    monkeypatch.setattr(
        extract_mod.httpx,
        "post",
        lambda *a, **k: FakeResp('{"mock": true, "vendor_name": "Real Co", "invoice_number": "R-1", "invoice_date": "2026-12-01", "items": [{"description": "A", "quantity": "1", "unit_price": "10", "line_total": "10"}], "subtotal": "10", "tax": "0", "total": "10"}'),
    )
    v2 = up("real_no_mock.pdf", b"%PDF-1.4 real-co").json()
    assert "mock" not in v2["data"]
