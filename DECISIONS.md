# Design Decisions

Decisions behind the matching logic, and why. Useful for the case study.

## Q1 – Amount tolerance
- Payments with a fee breakdown (Stripe-style: gross / fee / net) match on the **gross amount, exactly**.
- Bank payments with no breakdown may be short by **up to 3% of the invoice total, capped at $50**.
- Why: gateways report fees; banks (intermediary wire fees) usually don't.
- Known effect: small invoices hit by a flat wire fee (e.g. $25 on $100) fall outside the rule and go to the AI layer.

## Q2 – Invoice numbers in the payment note
- The note is read first. Invoice numbers are extracted with **regex** (reliable, cheap).
- Free-text breakdowns ("500 for INV-101, rest for 102") are parsed by the **AI layer**, not rules.
- One invoice number:
  - exact amount → match
  - short within 3% / $50 → match (fee)
  - paid more than 50% of the invoice → **partial payment** (invoice stays open with the remaining balance)
  - paid 50% or less → **human review**
- Several invoice numbers: match all of them if the amount equals their **sum**, with the 3% / $50 tolerance applied **once on the total** (a bank charges its fee once per transfer, not per invoice).

## Q3 – Payment timing
- **No time limit**: any open invoice can be matched, however old.
- If the note names an invoice, that invoice wins, regardless of date.
- If there's no invoice number and several open invoices from the same customer fit the amount, pick the **oldest** one (customers usually clear old debts first; standard accounting default).

## Q4 – Confidence scores (0–100: how sure we are the match is correct)
| Case | Score |
|---|---|
| Invoice no. in note + exact amount | 99 |
| Invoice no. in note + short within 3% / $50 (fee) | 95 |
| Several invoice nos. + amount = their sum (within tolerance) | 95 |
| Stripe gross matches exactly, same customer, one invoice fits | 85 |
| No invoice no., exact amount + same customer, one invoice fits | 85 |
| No invoice no., exact amount + same customer, several fit → oldest | 70 |
| Invoice no. in note, paid more than 50% → partial | 90 |
| Invoice no. in note, paid 50% or less | 50 (always reviewed) |

- **Review line: 80.** Anything below goes to human review instead of being accepted automatically.
- Starting values; to be tuned using the eval results.

## Customer names (rules layer)
- Names are compared after removing punctuation and filler words (Pvt, Ltd, LLC, Inc, Co...).
- **"&" and "and" are treated as the same** ("Bilal & Sons" == "Bilal and Sons").
- Anything fuzzier (typos, abbreviations like "ALI TRDRS") is left to the AI layer.

## AI layer (payments the rules couldn't match)
- **Shortlist:** the AI only sees open invoices that could plausibly fit: invoices named in the note,
  invoices of a similar customer, and invoices whose balance is within 25% of the payment (max 15).
  Cheaper, faster, and fewer chances for the AI to pick something absurd.
- **Policies in the prompt:** the AI is told the same business rules as the code (3% / $50 fee, fee once per
  payment, gross for Stripe, >50% = partial), so rules and AI behave consistently.
- **Never trust blindly:** code validates every AI answer: valid JSON, invoices from the shortlist only,
  amounts add up (shortfall never more than $50 for a "full" match), partial = one invoice and less than owed.
- **Bad answer:** retry once, telling the AI what was wrong; if still bad → human review.
- **Auto-accept:** AI matches with confidence ≥ 80 are accepted, same review line as rules.
  Overpayments are always sent to review.
- **Prompt fixes after the first real run:**
  - Several equally good invoices → oldest, confidence ≤ 70 (same as the rules; the AI had scored a 50/50 guess at 80).
  - Overpayments → still suggest the invoice; code sends it to review (the AI had returned "no match").
- **Settings:** temperature 0 (same input → same answer), JSON output mode.

## Sample data and evals
- 50 payments across 15 categories (clean, Stripe fee, bank fee, fuzzy name, multi-invoice, breakdown in words,
  partial, small partial, typo, overpayment, duplicate amounts, third-party payer, currency mismatch,
  no reference, no match) + 15 unpaid "distractor" invoices. Fixed random seed: same data every run.
- `evals/expected.csv` is the answer key. A result counts as correct when the right invoice(s) and
  match type are suggested; for "review" cases, when the system sends it to a human.
- Most important metric: **auto-accepted but wrong** (money posted to the wrong invoice with nobody checking).
- AI answers are cached in `evals/.llm_cache.json` so re-running evals doesn't burn the free-tier token budget.

## Currency (found by the first eval run)
- The first rules-only eval auto-accepted two EUR/GBP payments against USD invoices at 99% (same number,
  different currency). **Decision A:** a payment in a different currency than its invoice always goes to
  human review; there are no exchange rates in this system.
- Rules: invoice number + different currency → review (score 40). Without an invoice number, amounts are
  never compared across currencies.
- AI: told the policy in the prompt, and code forces review whenever the chosen invoice's currency differs,
  whatever confidence the AI gives.

## Similar names, different companies (found by evals)
- Eval case: "Ali Goods" paid an amount that only matched an "Ali Traders" invoice. The AI matched it to
  Ali Traders at 92% and it was auto-accepted: money on the wrong company's invoice.
- A higher confidence line (e.g. 90% for different names) would NOT have caught it: the AI was confidently wrong.
- Fix (A + B):
  - A: prompt policy: if the payer's name is exactly one of our customers, never match another customer's invoice.
  - B: code guard: if the payer's name exactly matches a known customer, an AI match to a *different* customer's
    invoice always goes to human review. Our customer list is the source of truth; abbreviations
    ("ALI TRDRS") and third-party payers are unaffected.
