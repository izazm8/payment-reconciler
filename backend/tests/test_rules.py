"""One test per decision in DECISIONS.md. Run from the project folder: pytest backend -v"""
from datetime import date

from app.matching.rules import extract_invoice_ids, match_by_rules
from app.models import Invoice, Payment


def inv(inv_id, amount, customer="Ali Traders Pvt Ltd", issued=date(2026, 1, 1)):
    return Invoice(invoice_id=inv_id, customer_name=customer, amount=amount, issue_date=issued)


def pay(amount, ref="", payer="Ali Traders", fee=None, source="bank", pid="PAY-1", day=date(2026, 3, 1)):
    return Payment(payment_id=pid, payer_name=payer, amount=amount, reference=ref,
                   fee=fee, source=source, payment_date=day)


def run(payments, invoices):
    matches, unmatched = match_by_rules(payments, invoices)
    return (matches[0] if matches else None), unmatched


# ---- regex -------------------------------------------------------------------

def test_extracts_invoice_numbers_in_many_formats():
    assert extract_invoice_ids("pmt INV-101, inv 102 and INV#103 / INV104") == [
        "INV-101", "INV-102", "INV-103", "INV-104"]


# ---- Q1 / Q2: one invoice number in the note ------------------------------------

def test_invoice_number_and_exact_amount():
    m, _ = run([pay(1000, "INV-101")], [inv("INV-101", 1000)])
    assert m.invoice_ids == ["INV-101"] and m.confidence == 99 and not m.needs_review


def test_bank_fee_within_3_percent():
    m, _ = run([pay(970, "INV-101")], [inv("INV-101", 1000)])
    assert m.confidence == 95 and m.match_type == "full"


def test_bank_fee_capped_at_50_dollars():
    # 3% of 5000 = 150, but the cap is 50 -> $60 short is NOT a fee, it's a partial payment
    m, _ = run([pay(4940, "INV-101")], [inv("INV-101", 5000)])
    assert m.match_type == "partial"


def test_stripe_gross_must_match_exactly():
    m, _ = run([pay(970, "INV-101", fee=30, source="stripe")], [inv("INV-101", 1000)])
    assert m.confidence == 99


def test_partial_payment_over_half():
    m, _ = run([pay(600, "INV-101")], [inv("INV-101", 1000)])
    assert m.match_type == "partial" and m.confidence == 90


def test_half_or_less_goes_to_review():
    m, _ = run([pay(500, "INV-101")], [inv("INV-101", 1000)])
    assert m.match_type == "review" and m.needs_review


def test_unknown_invoice_number_goes_to_ai():
    m, unmatched = run([pay(1000, "INV-999")], [inv("INV-101", 1000)])
    assert m is None and len(unmatched) == 1


def test_partial_then_rest_closes_invoice():
    payments = [pay(600, "INV-101", pid="P1", day=date(2026, 2, 1)),
                pay(400, "INV-101", pid="P2", day=date(2026, 3, 1))]
    matches, _ = match_by_rules(payments, [inv("INV-101", 1000)])
    assert [m.match_type for m in matches] == ["partial", "full"]


# ---- Q2: several invoice numbers -------------------------------------------------

def test_several_invoices_sum_with_one_fee():
    invoices = [inv("INV-101", 1000), inv("INV-102", 1000), inv("INV-103", 1000)]
    m, _ = run([pay(2970, "INV-101 INV-102 INV-103")], invoices)
    assert m.invoice_ids == ["INV-101", "INV-102", "INV-103"] and m.confidence == 95


def test_tolerance_applied_once_not_per_invoice():
    # 3 x 1000 = 3000; cap is $50 once, so $120 short must NOT match
    invoices = [inv("INV-101", 1000), inv("INV-102", 1000), inv("INV-103", 1000)]
    m, unmatched = run([pay(2880, "INV-101 INV-102 INV-103")], invoices)
    assert m is None and len(unmatched) == 1


# ---- Q3: no invoice number ----------------------------------------------------------

def test_same_customer_single_fit():
    m, _ = run([pay(1000, payer="ALI TRADERS PVT. LTD.")], [inv("INV-101", 1000)])
    assert m.invoice_ids == ["INV-101"] and m.confidence == 85


def test_several_fit_picks_oldest_and_needs_review():
    invoices = [inv("INV-NEW", 1000, issued=date(2026, 11, 1)),
                inv("INV-OLD", 1000, issued=date(2025, 1, 1))]  # very old: no time limit
    m, _ = run([pay(1000)], invoices)
    assert m.invoice_ids == ["INV-OLD"] and m.confidence == 70 and m.needs_review


def test_ampersand_and_word_and_are_the_same():
    m, _ = run([pay(750, payer="Bilal and Sons")], [inv("INV-401", 750, customer="Bilal & Sons")])
    assert m.invoice_ids == ["INV-401"] and m.confidence == 85


def test_fuzzy_name_left_for_ai():
    m, unmatched = run([pay(1000, payer="ALI TRDRS")], [inv("INV-101", 1000)])
    assert m is None and len(unmatched) == 1


# ---- Currency (Decision A) --------------------------------------------------------

def test_different_currency_goes_to_review():
    p = pay(1000, "INV-101")
    p.currency = "EUR"
    m, _ = run([p], [inv("INV-101", 1000)])
    assert m.match_type == "review" and m.needs_review and "EUR" in m.reason


def test_no_invoice_number_never_matches_across_currencies():
    p = pay(1000)
    p.currency = "GBP"
    m, unmatched = run([p], [inv("INV-101", 1000)])
    assert m is None and len(unmatched) == 1
