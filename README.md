# Payment Reconciliation Agent

Matches messy bank/Stripe payments to invoices. Rules handle the easy cases,
an LLM handles the hard ones, every match gets a confidence score and a reason,
and low-confidence matches go to a human review queue.

## Structure
- `backend/`  – Python + FastAPI (matching engine, AI layer, API)
- `frontend/` – Next.js UI (upload, matches table, review queue)
- `data/`     – sample invoices and payments (CSV)
- `evals/`    – labelled test cases + accuracy report

## Run it (all commands from the project folder)

Setup (once):

    python3 -m venv backend/.venv
    source backend/.venv/bin/activate
    pip install -r backend/requirements.txt
    cp backend/.env.example backend/.env   # then add your LLM key

Backend API:

    uvicorn app.main:app --app-dir backend --reload    # http://localhost:8000/docs

Tests and demos:

    pytest backend -v
    python backend/scripts/demo_rules.py
    python backend/scripts/demo_reconcile.py

Frontend:

    npm run dev --prefix frontend                       # http://localhost:3100
