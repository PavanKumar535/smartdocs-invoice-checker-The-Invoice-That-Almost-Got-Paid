from decimal import Decimal
from app.rules import dec, match, validate

good = {
    "vendor_name": "ABC Ltd",
    "invoice_number": "INV-01",
    "invoice_date": "2026-12-01",
    "items": [{"quantity": "3", "unit_price": "0.10", "line_total": "0.30"}],
    "subtotal": "0.30",
    "tax": "0",
    "total": "0.30",
}


def fields(**c):
    return [i["field"] for i in validate({**good, **c})]


def test_good():
    assert fields() == []


def test_wrong_total():
    assert "total" in fields(total="3.00")


def test_wrong_line():
    assert "line 1" in fields(items=[{"quantity": "3", "unit_price": "1", "line_total": "0.30"}])


def test_missing_number():
    assert "invoice_number" in fields(invoice_number=None)


def test_bad_dates():
    assert "due_date" in fields(due_date="2026-11-01")
    assert "invoice_date" in fields(invoice_date="31/12/2026")


def test_future_invoice_date():
    assert "invoice_date" in fields(invoice_date="2099-01-01")


def test_same_number_other_format():
    assert match({**good, "hash": "a"}, {**good, "hash": "b", "invoice_number": "inv 01"})[0] == "EXACT"


def test_different():
    assert match({**good, "hash": "a"}, {**good, "hash": "b", "invoice_number": "9", "total": "5"}) is None


def test_potential_duplicates():
    a = {**good, "hash": "a"}
    b_num_total = {**good, "hash": "b", "vendor_name": "ABC Limited"}
    assert match(a, b_num_total)[0] == "POTENTIAL"
    b_vendor_date_total = {**good, "hash": "c", "invoice_number": "DIFFERENT-99"}
    assert match(a, b_vendor_date_total)[0] == "POTENTIAL"


def test_currency_parsing_valid():
    assert dec("₹1,500.00") == Decimal("1500.00")
    assert dec("$100.00") == Decimal("100.00")
    assert dec("£3,540.00") == Decimal("3540.00")
    assert dec("€250.50") == Decimal("250.50")
    assert dec("1,500.00") == Decimal("1500.00")
    assert dec("₹1,50,000.00") == Decimal("150000.00")
    assert dec("GBP 420.10") == Decimal("420.10")
    assert dec("-£100.00") == Decimal("-100.00")


def test_currency_parsing_rejects_invalid_or_ambiguous():
    for bad in ("", "   ", None, True, False, "abc", "12.34.56", "100,50", "1,23", "NaN", "Infinity", "100 USD extra", "--10"):
        assert dec(bad) is None, f"Should reject {bad!r}"


def test_validate_with_currency_symbols_and_no_mutation():
    inv = {
        "vendor_name": "Northside Supplies",
        "invoice_number": "NS-200",
        "invoice_date": "2026-12-01",
        "items": [{"quantity": "2", "unit_price": "£500.00", "line_total": "£1,000.00"}],
        "subtotal": "£1,000.00",
        "tax": "£200.00",
        "discount": "£50.00",
        "total": "£1,150.00",
    }
    assert validate(inv) == []
    # Original string values must remain untouched for human review
    assert inv["total"] == "£1,150.00"
    assert inv["items"][0]["unit_price"] == "£500.00"


def test_zero_and_negative_total():
    issues_zero = validate({**good, "subtotal": "0", "tax": "0", "total": "0"})
    assert any(i["field"] == "total" and "more than 0" in i["message"] for i in issues_zero)
    issues_neg = validate({**good, "subtotal": "-10", "tax": "0", "total": "-10"})
    assert any(i["field"] == "total" and "more than 0" in i["message"] for i in issues_neg)


def test_rounding_tolerance():
    assert fields(total="0.32") == []
    assert "total" in fields(total="0.33")


def test_image_quality_flags_blurry_scan():
    import os
    from app.rules import check_image_quality

    samples = os.path.join(os.path.dirname(os.path.dirname(__file__)), "samples")
    blurry_raw = open(os.path.join(samples, "5_blurry.jpg"), "rb").read()
    sharp_raw = open(os.path.join(samples, "8_uk_date_inr_symbols.png"), "rb").read()
    res_blur = check_image_quality(blurry_raw, "image/jpeg")
    res_sharp = check_image_quality(sharp_raw, "image/png")
    assert res_blur is not None and res_blur["blurry"] is True
    assert res_sharp is not None and res_sharp["blurry"] is False
    assert check_image_quality(b"%PDF-1.4", "application/pdf") is None

