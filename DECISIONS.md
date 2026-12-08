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
