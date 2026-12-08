"""AI layer tests with a fake LLM, so they run offline, for free, every time."""
import json
from datetime import date

from app.matching.ai import build_shortlist, match_one_with_ai
from app.models import Invoice, Payment


class FakeLLM:
    """Pretends to be the OpenAI client; returns the replies we script, in order."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = 0
        self.chat = self
        self.completions = self

    def create(self, **kwargs):
        self.calls += 1
        content = self.replies.pop(0)
        message = type("Msg", (), {"content": content})
        choice = type("Choice", (), {"message": message})
        return type("Resp", (), {"choices": [choice]})


def reply(**answer):
    return json.dumps(answer)


INVOICES = [
    Invoice(invoice_id="INV-101", customer_name="Ali Traders Pvt Ltd", amount=1000, issue_date=date(2026, 1, 5)),
    Invoice(invoice_id="INV-102", customer_name="Ali Traders Pvt Ltd", amount=500, issue_date=date(2026, 2, 5)),
    Invoice(invoice_id="INV-900", customer_name="Zeta Corp", amount=80000, issue_date=date(2026, 2, 5)),
]
FRESH = lambda: {i.invoice_id: i.amount for i in INVOICES}  # noqa: E731
PAYMENT = Payment(payment_id="P1", payer_name="ALI TRDRS", amount=1000, payment_date=date(2026, 3, 1))


def test_shortlist_keeps_similar_names_and_drops_unrelated(monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "fake")
    ids = [i.invoice_id for i in build_shortlist(PAYMENT, INVOICES, FRESH())]
    assert "INV-101" in ids and "INV-900" not in ids


def test_good_answer_is_accepted(monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "fake")
    llm = FakeLLM(reply(invoice_ids=["INV-101"], match_type="full", confidence=88,
                        reason="ALI TRDRS is Ali Traders; amount matches INV-101"))
    m = match_one_with_ai(llm, PAYMENT, INVOICES, FRESH())
    assert m.invoice_ids == ["INV-101"] and m.method == "ai" and not m.needs_review


def test_low_confidence_goes_to_review(monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "fake")
    llm = FakeLLM(reply(invoice_ids=["INV-101"], match_type="full", confidence=60, reason="guess"))
    assert match_one_with_ai(llm, PAYMENT, INVOICES, FRESH()).needs_review


def test_invented_invoice_is_retried_then_fixed(monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "fake")
    llm = FakeLLM(
        reply(invoice_ids=["INV-555"], match_type="full", confidence=95, reason="made up"),
        reply(invoice_ids=["INV-101"], match_type="full", confidence=90, reason="fixed"),
    )
    m = match_one_with_ai(llm, PAYMENT, INVOICES, FRESH())
    assert llm.calls == 2 and m.invoice_ids == ["INV-101"]


def test_amounts_that_dont_add_up_are_rejected_twice(monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "fake")
    bad = reply(invoice_ids=["INV-101", "INV-102"], match_type="full", confidence=95, reason="both")
    m = match_one_with_ai(FakeLLM(bad, bad), PAYMENT, INVOICES, FRESH())  # 1500 owed, 1000 paid
    assert m.match_type == "review" and m.needs_review and "rejected twice" in m.reason


def test_broken_json_is_retried(monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "fake")
    llm = FakeLLM("not json at all",
                  reply(invoice_ids=["INV-101"], match_type="full", confidence=85, reason="ok"))
    assert match_one_with_ai(llm, PAYMENT, INVOICES, FRESH()).invoice_ids == ["INV-101"]


def test_ai_says_none_goes_to_review(monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "fake")
    llm = FakeLLM(reply(invoice_ids=[], match_type="none", confidence=20, reason="nothing fits"))
    m = match_one_with_ai(llm, PAYMENT, INVOICES, FRESH())
    assert m.match_type == "review" and m.invoice_ids == []


def test_provider_error_goes_to_review(monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "fake")

    class Down(FakeLLM):
        def create(self, **kwargs):
            raise TimeoutError("provider down")

    m = match_one_with_ai(Down(), PAYMENT, INVOICES, FRESH())
    assert m.needs_review and "AI unavailable" in m.reason


def test_currency_mismatch_always_reviewed_even_if_ai_is_sure(monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "fake")
    euro = PAYMENT.model_copy(update={"currency": "EUR"})
    llm = FakeLLM(reply(invoice_ids=["INV-101"], match_type="full", confidence=95, reason="same amount"))
    m = match_one_with_ai(llm, euro, INVOICES, FRESH())
    assert m.needs_review and "currency" in m.reason


def test_known_customer_paying_other_customers_invoice_is_reviewed(monkeypatch):
    """Ali Goods (a real customer) pays an amount that only matches an Ali Traders invoice."""
    monkeypatch.setenv("LLM_MODEL", "fake")
    invoices = INVOICES + [Invoice(invoice_id="INV-700", customer_name="Ali Goods", amount=300,
                                   issue_date=date(2026, 1, 1))]
    payment = Payment(payment_id="P9", payer_name="Ali Goods", amount=1000, payment_date=date(2026, 3, 1))
    balances = {i.invoice_id: i.amount for i in invoices}
    llm = FakeLLM(reply(invoice_ids=["INV-101"], match_type="full", confidence=92, reason="exact amount"))
    m = match_one_with_ai(llm, payment, invoices, balances)
    assert m.needs_review and "different customer" in m.reason


def test_abbreviated_name_is_not_treated_as_other_customer(monkeypatch):
    """'ALI TRDRS' is not a known customer name, so the AI's match can still be auto-accepted."""
    monkeypatch.setenv("LLM_MODEL", "fake")
    llm = FakeLLM(reply(invoice_ids=["INV-101"], match_type="full", confidence=90, reason="abbreviation"))
    assert not match_one_with_ai(llm, PAYMENT, INVOICES, FRESH()).needs_review
