# Payment Reconciliation Agent

Matches messy bank/Stripe payments to invoices. Rules handle the easy cases,
an LLM handles the hard ones, every match gets a confidence score and a reason,
and low-confidence matches go to a human review queue.

## Structure
- `backend/`  – Python + FastAPI (matching engine, AI layer, API)
- `frontend/` – Next.js UI (upload, matches table, review queue)
- `data/`     – sample invoices and payments (CSV)
- `evals/`    – labelled test cases + accuracy report

## Run the backend
    cd backend
    python3 -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    uvicorn app.main:app --reload
    # open http://localhost:8000/docs

## Run the frontend
    cd frontend
    npm run dev
    # open http://localhost:3100
