# Payment Reconciliation Agent

Matches messy incoming payments (bank transfers, card payments) to open invoices.
Plain rules handle the easy cases, an LLM handles the messy ones, every match comes with a
confidence score and a one-line reason, and anything uncertain goes to a human review queue.

> Screenshot / demo video: _add `docs/screenshot.png` and a link to the demo video here_

## The problem

At month end, someone in accounts matches every payment to the invoice it pays. Real data is messy:

- the bank shows **"ALI TRDRS"**, the invoice says **"Ali Traders Pvt Ltd"**
- one transfer pays **three invoices**, or **half** of one
- **$970** arrives for a **$1,000** invoice because a bank took a fee
- the note says **"INV-10376"** (a typo), **"2000 for 301 and rest for 302"**, or nothing at all
- the owner pays a company invoice **from a personal account**

## How it works

```mermaid
flowchart LR
    A[Invoices + payments CSV] --> B[Rules]
    B -->|easy cases| D[Matches]
    B -->|unmatched| C[AI layer]
    C --> V[Code validation + guards]
    V --> D
    D -->|confidence >= 80 and no guard triggered| E[Auto-accepted]
    D -->|otherwise| F[Human review queue]
```

1. **Rules first** (`backend/app/matching/rules.py`): invoice numbers from the note (regex), exact amounts,
   bank fees (up to 3% of the total, max $50, applied once per payment), gateway fees (gross must match),
   partial payments (more than 50% paid), oldest invoice when several fit. Instant, free, predictable.
2. **AI only for what the rules can't decide** (`backend/app/matching/ai.py`): the model sees a shortlist of
   plausible invoices (not the whole ledger), the same business policies as the rules, and must answer in JSON.
3. **The code has the final say on money.** Every AI answer is validated (invoices must exist, amounts must add
   up) and retried once if invalid. Some cases always go to a person, whatever confidence the AI reports:
   overpayments, currency mismatches, and a known customer's payment matched to a *different* customer.
4. **Human review** (`frontend/`): approve, reject or undo each suggestion; a person can also overrule an
   automatic match.

Every design choice and the reason for it is in [DECISIONS.md](DECISIONS.md).

## Evaluation

55 labelled payments across 17 categories (clean, bank fee, gateway fee, fuzzy names, multi-invoice,
breakdown written in words, partial, typo, overpayment, duplicate amounts, third-party payer, currency
mismatch, similar company names, …) plus unpaid "distractor" invoices.

| Metric | Rules only | Rules + AI |
|---|---|---|
| Correct | 37/55 (67%) | 55/55 (100%) |
| **Auto-accepted but wrong** | **0** | **0** |
| Sent to human review | 51% | 24% |
| Fully automated and correct | 49% | 76% |

The most important number is **auto-accepted but wrong**: money posted to the wrong invoice with nobody checking.

**Caveat:** the test set is synthetic and written by me, with knowledge of the system, so a perfect score
mainly means it needs harder cases. Treat these numbers as regression checks, not a production accuracy claim.

## What the evals caught

- **Currency.** The first rules-only run auto-accepted EUR and GBP payments against USD invoices at 99%
  (same number, different currency). Currency mismatches now always go to review, in rules and AI.
- **Rules and AI disagreed.** The AI scored a 50/50 guess between two identical invoices at 80% (auto-accepted);
  the rules scored the same case at 70% (review). The policy went into the prompt so both layers agree.
- **AI confidence is not correctness.** "Ali Goods" paid an amount matching only an "Ali Traders" invoice; the AI
  matched it to the wrong company at **92%** confidence. A higher threshold wouldn't have helped, so a code
  guard now uses the customer list: a payment from a known customer can't be auto-assigned to another customer.
  Dangerous errors went back to zero with no loss in automation.

## Tech

- **Backend:** Python, FastAPI, Pydantic, pytest
- **AI:** any OpenAI-compatible API via the standard `openai` client (developed on Groq's free tier with
  `gpt-oss-120b`); temperature 0, JSON output, answers cached on disk so evals don't burn the token budget
- **Frontend:** Next.js (App Router), React, TypeScript, Tailwind CSS

## Run it (all commands from the project folder)

Setup (once):

    python3 -m venv backend/.venv
    source backend/.venv/bin/activate
    pip install -r backend/requirements.txt
    cp backend/.env.example backend/.env    # then add your LLM base URL, key and model
    npm install --prefix frontend

Backend API and frontend (two terminals):

    uvicorn app.main:app --app-dir backend --reload    # http://localhost:8000/docs
    npm run dev --prefix frontend                       # http://localhost:3001

Tests and evals:

    pytest backend -v
    python backend/scripts/generate_data.py            # rebuild sample data + answer key
    python backend/scripts/run_evals.py --rules-only   # free, instant
    python backend/scripts/run_evals.py                # rules + AI; writes evals/report.md

## Project structure

    backend/app/matching/   rules.py, ai.py, pipeline.py   - the matching engine
    backend/app/            models, CSV loaders, API (main.py), UI response shaping (service.py)
    backend/tests/          unit tests (the AI is tested with a fake client: offline and free)
    backend/scripts/        sample-data generator and eval runner
    frontend/app/           page, components, API client
    data/                   sample invoices and payments (CSV)
    evals/                  answer key (expected.csv) and latest report

## Known limitations

- Review decisions live in the browser and are lost on reload (no database by design; this is a learning project).
- No exchange rates: payments in another currency always need a person.
- Name matching in the rules is exact after normalising; anything fuzzier is left to the AI.
- Single user, no authentication. Data never leaves your machine except the shortlist sent to the LLM.
