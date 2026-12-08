"""Run the rule-based matcher on a few hand-made examples and print the results.

Run from the project folder:  python backend/scripts/demo_rules.py

Temporary entry point until CSV upload and the API endpoint exist.
"""
import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # so "app" can be imported

from app.matching.rules import match_by_rules  # noqa: E402
from app.models import Invoice, Payment  # noqa: E402

# 1) Invoices: what customers owe us
invoices = [
    Invoice(invoice_id="INV-101", customer_name="Ali Traders Pvt Ltd", amount=1000, issue_date=date(2026, 1, 5)),
    Invoice(invoice_id="INV-102", customer_name="Ali Traders Pvt Ltd", amount=1000, issue_date=date(2026, 2, 5)),
    Invoice(invoice_id="INV-103", customer_name="Ali Traders Pvt Ltd", amount=1000, issue_date=date(2026, 3, 5)),
    Invoice(invoice_id="INV-201", customer_name="Hamza Textiles", amount=500, issue_date=date(2026, 2, 1)),
    Invoice(invoice_id="INV-301", customer_name="Sara Exports", amount=2000, issue_date=date(2026, 1, 20)),
    Invoice(invoice_id="INV-401", customer_name="Bilal & Sons", amount=750, issue_date=date(2026, 3, 1)),
    Invoice(invoice_id="INV-402", customer_name="Bilal & Sons", amount=750, issue_date=date(2026, 1, 1)),
]

# 2) Payments: what arrived in the bank / Stripe
payments = [
    Payment(payment_id="PAY-1", payer_name="Hamza Textiles", amount=500,
            reference="INV-201", payment_date=date(2026, 3, 1)),                        # exact
    Payment(payment_id="PAY-2", payer_name="Ali Traders", amount=1970,
            reference="inv 101 & INV#102", payment_date=date(2026, 3, 2)),               # 2 invoices, $30 fee
    Payment(payment_id="PAY-3", payer_name="Sara Exports", amount=1200,
            reference="INV-301 part payment", payment_date=date(2026, 3, 3)),            # partial 60%
    Payment(payment_id="PAY-4", payer_name="Bilal and Sons", amount=750,
            reference="", payment_date=date(2026, 3, 4)),                                # name differs -> AI
    Payment(payment_id="PAY-5", payer_name="BILAL & SONS", amount=750,
            reference="payment", payment_date=date(2026, 3, 5)),                         # 2 fit -> oldest
    Payment(payment_id="PAY-6", payer_name="Ali Traders", amount=970, fee=30, source="stripe",
            reference="INV-103", payment_date=date(2026, 3, 6)),                         # Stripe gross exact
    Payment(payment_id="PAY-7", payer_name="Unknown Co", amount=300,
            reference="INV-999", payment_date=date(2026, 3, 7)),                         # unknown invoice -> AI
]

# 3) Run the rules
matches, unmatched = match_by_rules(payments, invoices)

print("MATCHED")
for m in matches:
    flag = "  <- needs review" if m.needs_review else ""
    print(f"  {m.payment_id}: {', '.join(m.invoice_ids):<18} {m.match_type:<8} {m.confidence:>3}  {m.reason}{flag}")

print("\nUNMATCHED (will go to the AI layer)")
for p in unmatched:
    print(f"  {p.payment_id}: {p.payer_name} {p.amount} note='{p.reference}'")
