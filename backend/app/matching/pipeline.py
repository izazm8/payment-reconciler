"""The full reconciliation flow: rules first, AI for whatever is left."""
from app.matching.ai import match_with_ai
from app.matching.rules import match_by_rules
from app.models import Invoice, Match, Payment


def reconcile(payments: list[Payment], invoices: list[Invoice], use_ai: bool = True,
              client=None) -> tuple[list[Match], list[Payment]]:
    """Return (matches, still_unmatched). With use_ai=False, unmatched payments are returned as-is."""
    balances: dict[str, float] = {}
    matches, unmatched = match_by_rules(payments, invoices, balances)
    if not use_ai or not unmatched:
        return matches, unmatched
    matches += match_with_ai(unmatched, invoices, balances, client=client)
    return matches, []
