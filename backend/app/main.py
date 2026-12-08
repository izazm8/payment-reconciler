import os

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.loaders import load_invoices, load_payments
from app.service import reconcile_for_ui

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(BACKEND)

load_dotenv(os.path.join(BACKEND, ".env"))
# Reuse cached AI answers (same cache as the evals) so reloading the page doesn't spend free-tier tokens
os.environ.setdefault("LLM_CACHE_FILE", os.path.join(ROOT, "evals", ".llm_cache.json"))

app = FastAPI(title="Payment Reconciliation Agent")

# Which websites may call this API from the browser (the Next.js dev server).
# Comma-separated in .env, e.g. FRONTEND_ORIGINS=http://localhost:3001
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("FRONTEND_ORIGINS", "http://localhost:3001").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/reconcile/sample")
def reconcile_sample(use_ai: bool = True):
    """Reconcile the sample CSVs in data/ and return one row per payment, plus a summary."""
    invoices = load_invoices(os.path.join(ROOT, "data", "invoices.csv"))
    payments = load_payments(os.path.join(ROOT, "data", "payments.csv"))
    return reconcile_for_ui(payments, invoices, use_ai=use_ai)
