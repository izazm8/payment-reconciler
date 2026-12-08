"""AI matching: the hard cases the rules couldn't decide.

Decisions (see DECISIONS.md, "AI layer"):
  1. Shortlist  - the AI only sees open invoices that could plausibly fit.
  2. Auto-accept - AI matches with score >= REVIEW_LINE (80) are accepted, like rules.
  3. Bad answer - retry once with the error; if still bad, send to human review.
  4. Policies   - the AI is told the same business rules the code uses.
"""
import hashlib
import json
import os
from difflib import SequenceMatcher

from app.matching.rules import (
    CENT, FEE_TOLERANCE_CAP, FEE_TOLERANCE_PCT, PARTIAL_MIN_SHARE, REVIEW_LINE,
    apply_to_balances, extract_invoice_ids, normalise_name,
)
from app.models import Invoice, Match, Payment

MAX_CANDIDATES = 15        # never send more than this many invoices to the AI
AMOUNT_WINDOW = 0.25       # "near the amount": invoice balance within 25% of the payment
NAME_SIMILARITY = 0.6      # 0-1; how alike two customer names must be to count as "similar"
MAX_ATTEMPTS = 2           # first try + one retry

SYSTEM_PROMPT = f"""You reconcile incoming payments against open invoices for an accounts team.

Business policies (follow them exactly):
- Bank payments may be short of the invoice total because of bank fees: up to {FEE_TOLERANCE_PCT:.0%} of the total,
  never more than ${FEE_TOLERANCE_CAP:.0f}. The fee is charged once per payment, not per invoice.
- Gateway payments (source "stripe, authorize.net, braintree, square") report their fee; compare the gross amount, which must match exactly.
- One payment can pay several invoices of the same customer; the amounts must add up (within the fee rule).
- If a customer paid more than {PARTIAL_MIN_SHARE:.0%} of one invoice, it is a partial payment of that invoice.
- Customer names on bank statements are often abbreviated or misspelled ("ALI TRDRS" = "Ali Traders Pvt Ltd").
- Invoice numbers in the note may contain typos; use amount and customer to decide which invoice was meant.
- If several invoices fit equally well, pick the oldest one and give confidence 70 at most.
- If the customer paid more than owed, still match the invoice(s) with match_type "full";
  the system will flag the overpayment for human review.
- Payments in a different currency than the invoice cannot be verified without an exchange rate:
  you may suggest the invoice, but give confidence 50 at most; the system sends it to human review.
- If the payer's name is exactly the name of one of our customers, it IS that customer: never match the
  payment to a different customer's invoice, even if the amount fits. Return "none" instead.
- Only choose invoices from the candidate list. If nothing fits well, return match_type "none".

Reply with JSON only, in exactly this shape:
{{"invoice_ids": ["INV-1"], "match_type": "full" | "partial" | "none", "confidence": 0-100, "reason": "one short sentence"}}

Confidence guide: 90+ only when amount and customer clearly fit; 70-89 when likely but something is uncertain;
below 70 when you are guessing. Be honest: a wrong confident match is worse than asking a human."""


# ---- 1. Shortlist ---------------------------------------------------------------

def names_similar(a: str, b: str) -> bool:
    a, b = normalise_name(a), normalise_name(b)
    if not a or not b:
        return False
    if a.split()[0] == b.split()[0]:  # same first word: "ali trdrs" vs "ali traders"
        return True
    return SequenceMatcher(None, a, b).ratio() >= NAME_SIMILARITY


def build_shortlist(payment: Payment, invoices: list[Invoice], balances: dict[str, float]) -> list[Invoice]:
    """Open invoices that could plausibly be paid by this payment, best first."""
    named = set(extract_invoice_ids(payment.reference))
    paid = payment.gross_amount
    scored = []
    for inv in invoices:
        balance = balances.get(inv.invoice_id.upper(), inv.amount)
        if balance <= CENT:
            continue  # already paid
        is_named = inv.invoice_id.upper() in named
        similar_customer = names_similar(payment.payer_name, inv.customer_name)
        near_amount = abs(balance - paid) <= paid * AMOUNT_WINDOW
        if is_named or similar_customer or near_amount:
            # Rank: named in note, then similar customer, then closeness of amount
            scored.append(((not is_named, not similar_customer, abs(balance - paid)), inv))
    scored.sort(key=lambda pair: pair[0])
    return [inv for _, inv in scored[:MAX_CANDIDATES]]


# ---- 2. Talking to the LLM --------------------------------------------------------

def get_client():
    from openai import OpenAI  # imported here so tests can run with a fake client and no openai package
    # max_retries: the client waits and retries on rate limits (429) before giving up
    return OpenAI(base_url=os.environ["LLM_BASE_URL"], api_key=os.environ["LLM_API_KEY"], max_retries=5)


def build_user_message(payment: Payment, candidates: list[Invoice], balances: dict[str, float]) -> str:
    payment_info = {
        "payment_id": payment.payment_id,
        "payer_name": payment.payer_name,
        "amount_received": payment.amount,
        "currency": payment.currency,
        "source": payment.source,
        "fee": payment.fee,
        "gross_amount": payment.gross_amount,
        "date": str(payment.payment_date),
        "note": payment.reference,
    }
    candidate_info = [
        {
            "invoice_id": inv.invoice_id,
            "customer": inv.customer_name,
            "open_balance": balances.get(inv.invoice_id.upper(), inv.amount),
            "invoice_total": inv.amount,
            "currency": inv.currency,
            "issue_date": str(inv.issue_date),
        }
        for inv in candidates
    ]
    return json.dumps({"payment": payment_info, "candidate_invoices": candidate_info}, indent=2)


def ask_llm(client, messages: list[dict]) -> str:
    """Call the LLM. If LLM_CACHE_FILE is set, identical requests are answered from disk
    (free tiers have small daily token budgets, and evals repeat the same questions)."""
    settings = {
        "model": os.environ["LLM_MODEL"],
        "temperature": 0,                       # same input -> same answer; we're matching money
        "response_format": {"type": "json_object"},
    }
    if os.environ.get("LLM_REASONING_EFFORT"):  # optional: low / medium / high (not all providers support it)
        settings["reasoning_effort"] = os.environ["LLM_REASONING_EFFORT"]

    cache_file = os.environ.get("LLM_CACHE_FILE")
    key = hashlib.sha256(json.dumps([settings, messages], sort_keys=True).encode()).hexdigest()
    cache = _load_cache(cache_file)
    if key in cache:
        return cache[key]

    response = client.chat.completions.create(messages=messages, **settings)
    content = response.choices[0].message.content or ""
    if cache_file:
        cache[key] = content
        with open(cache_file, "w") as f:
            json.dump(cache, f)
    return content


def _load_cache(cache_file: str | None) -> dict:
    if not cache_file or not os.path.exists(cache_file):
        return {}
    with open(cache_file) as f:
        return json.load(f)


# ---- 3. Checking the AI's answer (never trust it blindly) ---------------------------

def validate(answer_text: str, payment: Payment, candidates: list[Invoice],
             balances: dict[str, float]) -> dict:
    """Return the parsed answer, or raise ValueError explaining what's wrong."""
    try:
        answer = json.loads(answer_text)
    except json.JSONDecodeError:
        raise ValueError("Your reply was not valid JSON.")

    ids = [str(i).upper() for i in answer.get("invoice_ids") or []]
    match_type = answer.get("match_type")
    confidence = answer.get("confidence")
    reason = str(answer.get("reason") or "").strip()

    if match_type not in ("full", "partial", "none"):
        raise ValueError('match_type must be "full", "partial" or "none".')
    if not isinstance(confidence, (int, float)) or not 0 <= confidence <= 100:
        raise ValueError("confidence must be a number from 0 to 100.")
    if not reason:
        raise ValueError("reason is missing.")
    if match_type == "none":
        return {"invoice_ids": [], "match_type": "none", "confidence": int(confidence), "reason": reason}

    allowed = {inv.invoice_id.upper() for inv in candidates}
    unknown = [i for i in ids if i not in allowed]
    if not ids or unknown:
        raise ValueError(f"invoice_ids must come from the candidate list; not allowed: {unknown or 'empty list'}.")
    if len(set(ids)) != len(ids):
        raise ValueError("invoice_ids contains duplicates.")

    total = round(sum(balances[i] for i in ids), 2)
    paid = payment.gross_amount
    if match_type == "full":
        shortfall = round(total - paid, 2)
        if shortfall > FEE_TOLERANCE_CAP + CENT:
            raise ValueError(f"Invoices total {total:.2f} but only {paid:.2f} was paid; "
                             f"a shortfall over ${FEE_TOLERANCE_CAP:.0f} is not a fee.")
    else:  # partial
        if len(ids) != 1:
            raise ValueError("A partial payment must be for exactly one invoice.")
        if paid >= total - CENT:
            raise ValueError(f"Payment {paid:.2f} covers invoice balance {total:.2f}; that is not partial.")

    return {"invoice_ids": ids, "match_type": match_type, "confidence": int(confidence), "reason": reason}


# ---- 4. Putting it together ------------------------------------------------------------

def review_item(payment: Payment, reason: str) -> Match:
    return Match(payment_id=payment.payment_id, invoice_ids=[], confidence=0, reason=reason,
                 method="ai", match_type="review", needs_review=True)


def match_one_with_ai(client, payment: Payment, invoices: list[Invoice],
                      balances: dict[str, float]) -> Match:
    candidates = build_shortlist(payment, invoices, balances)
    if not candidates:
        return review_item(payment, "No open invoice could plausibly fit this payment")

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": build_user_message(payment, candidates, balances)},
    ]
    last_error = ""
    for _ in range(MAX_ATTEMPTS):
        try:
            answer_text = ask_llm(client, messages)
        except Exception as exc:  # network / rate limit / provider error
            return review_item(payment, f"AI unavailable ({type(exc).__name__}); please match manually")
        try:
            answer = validate(answer_text, payment, candidates, balances)
            break
        except ValueError as exc:
            last_error = str(exc)
            # Retry once, telling the AI exactly what was wrong
            messages += [
                {"role": "assistant", "content": answer_text},
                {"role": "user", "content": f"That answer was rejected: {last_error} Please try again."},
            ]
    else:
        return review_item(payment, f"AI answer rejected twice ({last_error})")

    if answer["match_type"] == "none":
        return review_item(payment, f"AI found no good match: {answer['reason']}")

    overpaid = payment.gross_amount > sum(balances[i] for i in answer["invoice_ids"]) + CENT
    by_id = {inv.invoice_id.upper(): inv for inv in candidates}
    foreign = any(by_id[i].currency != payment.currency for i in answer["invoice_ids"])
    other_customer = paid_by_other_known_customer(payment, [by_id[i] for i in answer["invoice_ids"]], invoices)
    notes = ((" (customer overpaid)" if overpaid else "")
             + (" (currency differs from invoice)" if foreign else "")
             + (f" (payer '{payment.payer_name}' is a different customer)" if other_customer else ""))
    return Match(
        payment_id=payment.payment_id,
        invoice_ids=answer["invoice_ids"],
        confidence=answer["confidence"],
        reason=answer["reason"] + notes,
        method="ai",
        match_type=answer["match_type"],
        # overpayments, currency mismatches and "wrong customer" are always checked by a human,
        # whatever confidence the AI gives
        needs_review=answer["confidence"] < REVIEW_LINE or overpaid or foreign or other_customer,
    )


def paid_by_other_known_customer(payment: Payment, chosen: list[Invoice], invoices: list[Invoice]) -> bool:
    """True if the payer's name is exactly one of our customers, but the AI chose another customer's invoice.

    Our own customer list is the source of truth: "Ali Goods" paying is Ali Goods, not a typo of "Ali Traders".
    """
    payer = normalise_name(payment.payer_name)
    known_customers = {normalise_name(inv.customer_name) for inv in invoices}
    if payer not in known_customers:
        return False  # abbreviation, typo or third-party payer: let the AI's judgement stand
    return any(normalise_name(inv.customer_name) != payer for inv in chosen)


def match_with_ai(payments: list[Payment], invoices: list[Invoice],
                  balances: dict[str, float], client=None) -> list[Match]:
    """Run the AI on every payment the rules couldn't match. Updates balances in place."""
    client = client or get_client()
    matches = []
    for payment in sorted(payments, key=lambda p: p.payment_date):
        match = match_one_with_ai(client, payment, invoices, balances)
        apply_to_balances(match, payment, balances)
        matches.append(match)
    return matches
