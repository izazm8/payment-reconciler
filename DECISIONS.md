# Design decisions

The business rules behind the matcher and why each one was chosen.
The numbers below are constants at the top of `backend/app/matching/rules.py` and `ai.py`.

## 1. Pipeline

- **Rules first, AI second.** Deterministic rules handle the easy majority instantly, for free and
  predictably. Only payments the rules can't decide are sent to the LLM.
- **The code has the final say.** The AI suggests; code validates every answer and can force any match
  into human review, whatever confidence the AI reports.
- **Human review line: 80.** Matches scoring below 80, from rules or AI, are not accepted automatically.

## 2. Amounts and fees

- **Gateway payments** (card processors that report a fee breakdown) match on the **gross amount, exactly**:
  the fee is known, so there is nothing to guess.
- **Bank payments** may arrive short because of intermediary wire fees, which banks rarely itemise.
  A shortfall of **up to 3% of the invoice total, capped at $50**, is treated as a fee.
- **One fee per payment.** When one payment covers several invoices, the tolerance applies once to the
  total, not per invoice. A bank charges per transfer; a per-invoice allowance would grow with the number
  of invoices and could hide a real underpayment.
- Known trade-off: a flat wire fee on a small invoice (e.g. $25 on $100) exceeds 3%, so the rules treat it
  as a partial payment rather than a fee.

## 3. Invoice numbers in the payment note

- The note is read first. Invoice numbers are extracted with a **regex** (`INV-101`, `inv 101`, `INV#101`,
  `INV101`): reliable and cheap. Free-text breakdowns ("2000 for 301 and rest for 302") are left to the AI.
- **One invoice number:**
  - exact amount → full match
  - short within the fee tolerance → full match (fee)
  - more than 50% paid → **partial payment**; the invoice stays open with the remaining balance
  - 50% or less paid → human review (too far from the invoice to assume)
  - more than the invoice → passed to the AI and always reviewed (overpayment)
- **Several invoice numbers:** matched together when the payment equals their sum (within one fee tolerance).
- **Unknown or already-paid invoice number** (a likely typo): the rules don't guess; the AI decides using
  amount and customer.

## 4. Payments without an invoice number

- **No time limit:** any open invoice can be matched, however old.
- The customer name must match exactly after normalisation (see section 6) and the amount must match exactly.
- If several open invoices of that customer fit, the **oldest** is chosen (customers usually clear older debts
  first), with confidence 70 so a person confirms it.

## 5. Confidence scores (0–100)

| Case | Score |
|---|---|
| Invoice number in note + exact amount | 99 |
| Invoice number in note + short by a fee | 95 |
| Several invoice numbers + amount equals their sum | 95 |
| Partial payment (more than 50%) of the invoice in the note | 90 |
| No invoice number, same customer, one invoice fits | 85 |
| No invoice number, same customer, several fit → oldest | 70 |
| Invoice in note, 50% or less paid | 50 |
| Payment currency differs from invoice currency | 40 |

Starting values, checked against the evals (section 9).

## 6. Customer names

- Names are compared after lower-casing and removing punctuation and filler words
  (Pvt, Ltd, LLC, Inc, Co, …). "&" and "and" are treated the same ("Bilal & Sons" = "Bilal and Sons").
- Anything fuzzier (abbreviations like "ALI TRDRS", typos, third-party payers) is left to the AI.
- **A known customer is that customer.** If the payer's name exactly matches a customer in our records
  ("Ali Goods"), the AI cannot auto-assign the payment to a *different* customer's invoice ("Ali Traders");
  such a match always goes to review. The customer list, not the model's confidence, is the source of truth.

## 7. Currency

- There are no exchange rates in this system, so a payment in a different currency from its invoice
  **always goes to human review**.
- Without an invoice number, amounts are never compared across currencies.

## 8. AI layer

- **Shortlist, not the whole ledger.** The model sees at most 15 open invoices: those named in the note,
  those of a similar customer, and those whose balance is within 25% of the payment. Cheaper, faster, and
  fewer chances to pick something absurd. The shortlist is deliberately generous; strictness belongs in the
  acceptance step.
- **Same policies as the rules.** The prompt states the fee, partial-payment, oldest-invoice, overpayment,
  currency and known-customer policies, so rules and AI treat the same case the same way.
- **Validation.** Every answer must be valid JSON, use only shortlisted invoices, and add up: a "full" match
  may be short by at most $50; a "partial" match covers exactly one invoice and less than its balance.
  An invalid answer is retried once with the error explained; if it is still invalid, the payment goes to review.
- **Always reviewed, whatever the AI's confidence:** overpayments, currency mismatches, and a known customer
  matched to another customer's invoice.
- **Settings:** temperature 0 and JSON output mode. Any OpenAI-compatible provider works (base URL, key and
  model come from `.env`). Answers are cached on disk so repeated eval runs don't spend tokens.

## 9. Evaluation

- `backend/scripts/generate_data.py` creates 55 payments across 17 categories plus unpaid "distractor"
  invoices, with a fixed random seed; `evals/expected.csv` holds the correct answer for each payment.
- A result is correct when the right invoice(s) and match type are suggested; for cases that should be
  reviewed, when the system sends them to a person.
- The key metric is **auto-accepted but wrong**: money posted to the wrong invoice with nobody checking.
- Issues found by the evals and fixed:
  - Payments in EUR/GBP were auto-accepted against USD invoices with the same number → section 7.
  - The AI scored a guess between two identical invoices at 80 while the rules scored the same case at 70
    → the oldest-invoice policy was added to the prompt.
  - The AI matched "Ali Goods" to an "Ali Traders" invoice at 92% → the known-customer guard in section 6.
    A higher confidence threshold would not have caught it.
