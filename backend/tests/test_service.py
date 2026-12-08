from datetime import date

from app.models import Invoice, Payment
from app.service import reconcile_for_ui


def test_rows_and_summary_for_ui():
    invoices = [Invoice(invoice_id="INV-1", customer_name="Ali Traders", amount=100, issue_date=date(2026, 1, 1))]
    payments = [
        Payment(payment_id="P1", payer_name="Ali Traders", amount=100, reference="INV-1", payment_date=date(2026, 2, 1)),
        Payment(payment_id="P2", payer_name="Nobody", amount=5, payment_date=date(2026, 2, 2)),
    ]
    result = reconcile_for_ui(payments, invoices, use_ai=False)
    assert result["summary"]["auto_accepted"] == 1 and result["summary"]["unmatched"] == 1
    first = result["rows"][0]
    assert first["status"] == "auto_accepted" and first["invoices"][0]["invoice_id"] == "INV-1"
    assert first["payment"]["payment_date"] == "2026-02-01"  # dates are JSON strings
