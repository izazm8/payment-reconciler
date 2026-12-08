import io
import os

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from app.loaders import CsvError, load_invoices, load_payments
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


@app.post("/api/reconcile")
async def reconcile_upload(
    invoices: UploadFile = File(...),
    payments: UploadFile = File(...),
    use_ai: bool = Form(True),
):
    """Reconcile two uploaded CSV files. Bad files get a 400 with a message the user can act on."""
    try:
        invoice_list = load_invoices(await _as_text(invoices))
        payment_list = load_payments(await _as_text(payments))
    except CsvError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return reconcile_for_ui(payment_list, invoice_list, use_ai=use_ai)


async def _as_text(upload: UploadFile) -> io.StringIO:
    try:
        # utf-8-sig also handles the invisible marker Excel adds at the start of CSVs
        return io.StringIO((await upload.read()).decode("utf-8-sig"))
    except UnicodeDecodeError:
        raise CsvError(f"{upload.filename}: not a UTF-8 text/CSV file.")


@app.get("/api/sample/{name}.csv")
def download_sample(name: str):
    """Download a sample file to use as a template: /api/sample/invoices.csv or /api/sample/payments.csv"""
    if name not in ("invoices", "payments"):
        raise HTTPException(status_code=404, detail="Unknown sample file")
    return FileResponse(os.path.join(ROOT, "data", f"{name}.csv"), media_type="text/csv",
                        filename=f"sample_{name}.csv")
