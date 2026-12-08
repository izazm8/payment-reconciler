from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel


class Invoice(BaseModel):
    invoice_id: str        # e.g. "INV-101"
    customer_name: str     # e.g. "Ali Traders Pvt Ltd"
    amount: float
    currency: str = "USD"
    issue_date: date
    due_date: Optional[date] = None


class Payment(BaseModel):
    payment_id: str        # e.g. "PAY-001"
    payer_name: str        # as it appears on the statement, e.g. "ALI TRDRS"
    amount: float          # amount that actually arrived (net)
    currency: str = "USD"
    payment_date: date
    reference: str = ""    # free-text note from the customer / bank / Stripe
    source: Literal["bank", "stripe"] = "bank"
    fee: Optional[float] = None  # known fee (Stripe-style breakdown); None for bank payments

    @property
    def has_fee_breakdown(self) -> bool:
        return self.fee is not None

    @property
    def gross_amount(self) -> float:
        """What the customer actually paid, before fees (if we know the fee)."""
        return round(self.amount + (self.fee or 0.0), 2)


class Match(BaseModel):
    payment_id: str
    invoice_ids: list[str]     # one payment can cover several invoices
    confidence: int            # 0-100: how sure we are this match is correct
    reason: str                # one-line human-readable explanation
    method: Literal["rule", "ai"]
    match_type: Literal["full", "partial", "review"]
    needs_review: bool         # True when confidence is below the review line
