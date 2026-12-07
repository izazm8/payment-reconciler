from datetime import date
from pydantic import BaseModel


class Invoice(BaseModel):
    invoice_id: str        # e.g. "INV-101"
    customer_name: str     # e.g. "Ali Traders Pvt Ltd"
    amount: float
    currency: str = "USD"
    issue_date: date
    due_date: date | None = None


class Payment(BaseModel):
    payment_id: str        # e.g. "PAY-001"
    payer_name: str        # as it appears on the bank statement, e.g. "ALI TRDRS"
    amount: float
    currency: str = "USD"
    payment_date: date
    reference: str = ""    # free text from the bank / Stripe


class Match(BaseModel):
    payment_id: str
    invoice_ids: list[str]  # one payment can cover several invoices
    confidence: float       # 0.0 - 1.0
    reason: str             # one-line human-readable explanation
    method: str             # "rule" or "ai"
