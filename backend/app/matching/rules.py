"""Rule-based matching: the easy, high-confidence cases.

YOUR DESIGN DECISION: decide which rules count as an "easy match".
Write each rule down here as a comment first, then implement it.

Questions to answer:
  1. Must the amount match exactly, or within a tolerance? How much?
  2. Is an invoice number in the payment reference enough on its own?
  3. How many days between invoice date and payment date is acceptable?
  4. What confidence score does each rule deserve?
"""
from app.models import Invoice, Payment, Match


def match_by_rules(payments: list[Payment], invoices: list[Invoice]) -> tuple[list[Match], list[Payment]]:
    """Return (matches, unmatched_payments). Unmatched ones go to the AI layer later."""
    matches: list[Match] = []
    unmatched: list[Payment] = []

    for payment in payments:
        # TODO: apply your rules here
        unmatched.append(payment)

    return matches, unmatched
