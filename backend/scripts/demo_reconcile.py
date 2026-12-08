"""Full flow on hand-made examples: rules first, then the real AI (Groq) for the hard cases.

Run from the project folder:  python backend/scripts/demo_reconcile.py
Uses LLM_BASE_URL / LLM_API_KEY / LLM_MODEL from backend/.env
"""
import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv  # noqa: E402

from app.matching.pipeline import reconcile  # noqa: E402
from app.models import Invoice, Payment  # noqa: E402

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))  # backend/.env

invoices = [
    Invoice(invoice_id="INV-101", customer_name="Ali Traders Pvt Ltd", amount=1000, issue_date=date(2026, 1, 5)),
    Invoice(invoice_id="INV-102", customer_name="Ali Traders Pvt Ltd", amount=1000, issue_date=date(2026, 2, 5)),
    Invoice(invoice_id="INV-201", customer_name="Hamza Textiles", amount=500, issue_date=date(2026, 2, 1)),
    Invoice(invoice_id="INV-301", customer_name="Sara Exports", amount=2000, issue_date=date(2026, 1, 20)),
    Invoice(invoice_id="INV-302", customer_name="Sara Exports", amount=1500, issue_date=date(2026, 2, 20)),
    Invoice(invoice_id="INV-401", customer_name="Bilal & Sons", amount=100, issue_date=date(2026, 3, 1)),
    Invoice(invoice_id="INV-501", customer_name="Noor Fabrics", amount=1200, issue_date=date(2026, 2, 10)),
]

payments = [
    # --- easy: the rules should handle these ---
    Payment(payment_id="PAY-1", payer_name="Hamza Textiles", amount=500,
            reference="INV-201", payment_date=date(2026, 3, 1)),
    # --- hard: these should reach the AI ---
    Payment(payment_id="PAY-2", payer_name="ALI TRDRS", amount=1000,
            reference="", payment_date=date(2026, 3, 2)),                     # abbreviated name
    Payment(payment_id="PAY-3", payer_name="Sara Exports", amount=3500,
            reference="2000 for 301 and rest for 302", payment_date=date(2026, 3, 3)),  # breakdown in words
    Payment(payment_id="PAY-4", payer_name="Bilal and Sons", amount=75,
            reference="INV-401", payment_date=date(2026, 3, 4)),              # $25 short on $100: rules call it partial (75%) - fee or partial?
    Payment(payment_id="PAY-5", payer_name="Noor Fabrics", amount=1200,
            reference="INV-510", payment_date=date(2026, 3, 5)),              # typo: meant INV-501
    Payment(payment_id="PAY-6", payer_name="Ali Traders", amount=1050,
            reference="INV-102", payment_date=date(2026, 3, 6)),              # overpaid by 50
    Payment(payment_id="PAY-7", payer_name="Unknown Co", amount=777,
            reference="", payment_date=date(2026, 3, 7)),                     # nothing fits
]

matches, _ = reconcile(payments, invoices)

for m in sorted(matches, key=lambda m: m.payment_id):
    flag = "  <- REVIEW" if m.needs_review else ""
    ids = ", ".join(m.invoice_ids) or "-"
    print(f"{m.payment_id}  [{m.method:<4}] {ids:<18} {m.match_type:<8} {m.confidence:>3}{flag}")
    print(f"        {m.reason}")
