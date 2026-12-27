from app.rules import validate, match
good = {"vendor_name":"ABC Ltd","invoice_number":"INV-01","invoice_date":"2026-12-01","items":[{"quantity":"3","unit_price":"0.10","line_total":"0.30"}],"subtotal":"0.30","tax":"0","total":"0.30"}
def fields(**c): return [i["field"] for i in validate({**good, **c})]
def test_good(): assert fields() == []
def test_wrong_total(): assert "total" in fields(total="3.00")
def test_wrong_line(): assert "line 1" in fields(items=[{"quantity":"3","unit_price":"1","line_total":"0.30"}])
def test_missing_number(): assert "invoice_number" in fields(invoice_number=None)
def test_bad_dates():
    assert "due_date" in fields(due_date="2026-11-01")
    assert "invoice_date" in fields(invoice_date="31/12/2026")
def test_same_number_other_format():
    assert match({**good,"hash":"a"},{**good,"hash":"b","invoice_number":"inv 01"})[0] == "EXACT"
def test_different(): assert match({**good,"hash":"a"},{**good,"hash":"b","invoice_number":"9","total":"5"}) is None
