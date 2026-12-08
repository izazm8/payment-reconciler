"""Rule-based matching: the easy, high-confidence cases.

Every rule here comes from DECISIONS.md. Anything the rules can't decide
is returned as "unmatched" and handed to the AI layer later.
"""
import re

from app.models import Invoice, Match, Payment

# ---- Decisions (see DECISIONS.md) -------------------------------------------

FEE_TOLERANCE_PCT = 0.03     # Q1: bank payment may be short by up to 3% ...
FEE_TOLERANCE_CAP = 50.00    # ... but never more than $50
PARTIAL_MIN_SHARE = 0.50     # Q2: paid more than 50% -> partial; otherwise review
REVIEW_LINE = 80             # Q4: below this score a human must check the match

# Q4: confidence scores, one per case
SCORE_INVOICE_EXACT = 99          # 1. invoice no. in note + exact amount
SCORE_INVOICE_WITH_FEE = 95       # 2. invoice no. in note + short within tolerance
SCORE_MULTI_INVOICE = 95          # 3. several invoice nos. + amount = their sum
SCORE_NAME_SINGLE_FIT = 85        # 4/5. no invoice no., same customer, one invoice fits
SCORE_NAME_OLDEST_OF_MANY = 70    # 6. no invoice no., same customer, several fit -> oldest
SCORE_PARTIAL = 90                # 7. invoice no. in note, paid more than 50%
SCORE_SMALL_PARTIAL = 50          # paid 50% or less -> always sent to review
SCORE_CURRENCY_MISMATCH = 40      # payment currency differs from invoice -> always sent to review

CENT = 0.01  # allow for rounding noise

# Q2: invoice numbers in free text: "INV-101", "inv 101", "INV#101", "INV101"
INVOICE_NO_PATTERN = re.compile(r"\bINV[\s\-#]*(\d+)\b", re.IGNORECASE)

# Words that don't help identify a customer
# "and" is here because "&" is stripped as punctuation: "Bilal & Sons" == "Bilal and Sons"
NAME_NOISE = {"pvt", "ltd", "limited", "private", "llc", "inc", "co", "company", "corp", "and"}


# ---- Small helpers -----------------------------------------------------------

def extract_invoice_ids(reference: str) -> list[str]:
    """Pull invoice numbers out of the payment note, normalised to 'INV-101'."""
    ids = [f"INV-{num}" for num in INVOICE_NO_PATTERN.findall(reference or "")]
    return list(dict.fromkeys(ids))  # remove duplicates, keep order


def normalise_name(name: str) -> str:
    """'Ali Traders Pvt. Ltd' -> 'ali traders'. Fuzzy names (ALI TRDRS) are the AI's job."""
    words = re.sub(r"[^a-z0-9 ]", " ", name.lower()).split()
    return " ".join(w for w in words if w not in NAME_NOISE)


def fee_tolerance(total: float) -> float:
    """Q1: 3% of the total, capped at $50 (applied once per payment, not per invoice)."""
    return min(total * FEE_TOLERANCE_PCT, FEE_TOLERANCE_CAP)


def amount_fits(payment: Payment, total: float) -> tuple[bool, str]:
    """Does this payment pay `total` in full? Returns (fits, reason_detail)."""
    if payment.has_fee_breakdown:
        # Gateway payments: we know the fee, so the gross must match exactly
        if abs(payment.gross_amount - total) <= CENT:
            return True, f"gross {payment.gross_amount:.2f} (after {payment.fee:.2f} fee) matches exactly"
        return False, ""

    shortfall = round(total - payment.amount, 2)
    if abs(shortfall) <= CENT:
        return True, "exact amount"
    if 0 < shortfall <= fee_tolerance(total) + CENT:
        return True, f"{shortfall:.2f} short, likely a bank fee"
    return False, ""


def make_match(payment, invoice_ids, score, reason, match_type="full") -> Match:
    return Match(
        payment_id=payment.payment_id,
        invoice_ids=invoice_ids,
        confidence=score,
        reason=reason,
        method="rule",
        match_type=match_type,
        needs_review=score < REVIEW_LINE,
    )


# ---- The rules -----------------------------------------------------------------

def match_by_invoice_numbers(payment, ids, invoices_by_id, balances) -> Match | None:
    """Q2: the note names one or more invoices."""
    # Unknown or already-paid invoice numbers (customer typo?) -> let the AI decide
    if any(i not in invoices_by_id or balances[i] <= CENT for i in ids):
        return None

    # Decision A: different currency -> a human must check (no exchange rates in this system)
    foreign = [i for i in ids if invoices_by_id[i].currency != payment.currency]
    if foreign:
        return make_match(payment, ids, SCORE_CURRENCY_MISMATCH,
                          f"Note mentions {', '.join(ids)}, but payment is in {payment.currency} and "
                          f"invoice in {invoices_by_id[foreign[0]].currency}; please check the exchange rate",
                          match_type="review")

    total = round(sum(balances[i] for i in ids), 2)
    fits, detail = amount_fits(payment, total)

    if len(ids) > 1:
        if fits:
            return make_match(payment, ids, SCORE_MULTI_INVOICE,
                              f"Note lists {', '.join(ids)}; amount equals their total ({detail})")
        return None  # breakdowns / mismatches are the AI's job

    inv_id = ids[0]
    if fits:
        exact = detail.startswith("exact") or "matches exactly" in detail
        score = SCORE_INVOICE_EXACT if exact else SCORE_INVOICE_WITH_FEE
        return make_match(payment, ids, score, f"Note mentions {inv_id}; {detail}")

    paid = payment.gross_amount
    if paid < total:
        share = paid / total
        remaining = round(total - paid, 2)
        if share > PARTIAL_MIN_SHARE:
            return make_match(payment, ids, SCORE_PARTIAL,
                              f"Note mentions {inv_id}; partial payment of {share:.0%}, "
                              f"{remaining:.2f} still open", match_type="partial")
        return make_match(payment, ids, SCORE_SMALL_PARTIAL,
                          f"Note mentions {inv_id} but only {share:.0%} was paid; please check",
                          match_type="review")

    return None  # overpayment -> AI / human


def match_by_customer_and_amount(payment, open_invoices, balances) -> Match | None:
    """Q3: no invoice number. Same customer + amount that pays an invoice in full."""
    payer = normalise_name(payment.payer_name)
    candidates = [
        inv for inv in open_invoices
        if balances[inv.invoice_id] > CENT
        and inv.currency == payment.currency  # never compare amounts across currencies
        and normalise_name(inv.customer_name) == payer
        and _exact_fit(payment, balances[inv.invoice_id])
    ]
    if not candidates:
        return None

    candidates.sort(key=lambda inv: inv.issue_date)  # oldest first
    chosen = candidates[0]
    if len(candidates) == 1:
        return make_match(payment, [chosen.invoice_id], SCORE_NAME_SINGLE_FIT,
                          f"No invoice number; same customer and only open invoice with this amount")
    return make_match(payment, [chosen.invoice_id], SCORE_NAME_OLDEST_OF_MANY,
                      f"No invoice number; {len(candidates)} open invoices fit, picked the oldest "
                      f"({chosen.issue_date})")


def _exact_fit(payment: Payment, total: float) -> bool:
    """Without an invoice number we only trust exact amounts (gross for gateways)."""
    return abs(payment.gross_amount - total) <= CENT


def apply_to_balances(match: Match, payment: Payment, balances: dict[str, float]) -> None:
    """Reduce what's still owed so one invoice can't be paid twice.

    Suggested matches (even ones flagged for review) reserve their invoices;
    "review" items with no suggested match change nothing.
    """
    if match.match_type == "partial":
        inv_id = match.invoice_ids[0]
        balances[inv_id] = round(balances[inv_id] - payment.gross_amount, 2)
    elif match.match_type == "full":
        for inv_id in match.invoice_ids:
            balances[inv_id] = 0.0


# ---- Entry point ---------------------------------------------------------------

def match_by_rules(payments: list[Payment], invoices: list[Invoice],
                   balances: dict[str, float] | None = None) -> tuple[list[Match], list[Payment]]:
    """Return (matches, unmatched_payments). Unmatched ones go to the AI layer.

    `balances` (what's still owed per invoice) is updated in place, so the AI layer
    can continue from where the rules stopped. Pass None to start fresh.
    """
    invoices_by_id = {inv.invoice_id.upper(): inv for inv in invoices}
    if balances is None:
        balances = {}
    for inv_id, inv in invoices_by_id.items():
        balances.setdefault(inv_id, inv.amount)  # what's still owed

    matches: list[Match] = []
    unmatched: list[Payment] = []

    for payment in sorted(payments, key=lambda p: p.payment_date):
        ids = extract_invoice_ids(payment.reference)
        if ids:
            match = match_by_invoice_numbers(payment, ids, invoices_by_id, balances)
        else:
            match = match_by_customer_and_amount(payment, list(invoices_by_id.values()), balances)

        if match is None:
            unmatched.append(payment)
            continue

        apply_to_balances(match, payment, balances)
        matches.append(match)

    return matches, unmatched
