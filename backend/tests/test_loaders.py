import io

import pytest

from app.loaders import CsvError, load_invoices, load_payments


def test_loads_valid_payments_with_blank_fee():
    f = io.StringIO("payment_id,payer_name,amount,payment_date,reference,fee\nP1,Ali,100,2026-01-01,,\n")
    [p] = load_payments(f)
    assert p.fee is None and p.reference == ""


def test_missing_column_is_explained():
    with pytest.raises(CsvError, match="missing column.*amount"):
        load_invoices(io.StringIO("invoice_id,customer_name,issue_date\nINV-1,Ali,2026-01-01\n"))


def test_bad_number_names_the_row():
    with pytest.raises(CsvError, match="row 3.*amount"):
        load_invoices(io.StringIO("invoice_id,customer_name,amount,issue_date\n"
                                  "INV-1,Ali,100,2026-01-01\nINV-2,Ali,abc,2026-01-01\n"))


def test_empty_file():
    with pytest.raises(CsvError, match="no rows"):
        load_payments(io.StringIO("payment_id,payer_name,amount,payment_date\n"))
