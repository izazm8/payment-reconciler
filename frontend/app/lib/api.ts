// Types that mirror the backend's JSON (backend/app/models.py and backend/app/service.py),
// plus the function that calls the API.

export type Payment = {
  payment_id: string;
  payer_name: string;
  amount: number;
  currency: string;
  payment_date: string;
  reference: string;
  source: "bank" | "stripe";
  fee: number | null;
};

export type Invoice = {
  invoice_id: string;
  customer_name: string;
  amount: number;
  currency: string;
  issue_date: string;
};

export type Match = {
  payment_id: string;
  invoice_ids: string[];
  confidence: number; // 0-100
  reason: string;
  method: "rule" | "ai";
  match_type: "full" | "partial" | "review";
  needs_review: boolean;
};

// What the backend decided
export type Status = "auto_accepted" | "needs_review" | "unmatched";
// What a person decided in the UI (kept in the browser until we add SQLite)
export type Decision = "approved" | "rejected";
// What the table shows: the person's decision wins over the backend's status
export type DisplayStatus = Status | Decision;

export type Row = {
  payment: Payment;
  match: Match | null;
  invoices: Invoice[];
  status: Status;
};

export type Summary = {
  total_payments: number;
  auto_accepted: number;
  needs_review: number;
  unmatched: number;
  auto_by_rules: number;
  auto_by_ai: number;
};

export type ReconcileResult = {
  summary: Summary;
  rows: Row[];
};

// Where the FastAPI backend runs. Set in frontend/.env.local
const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export async function reconcileSample(useAi: boolean): Promise<ReconcileResult> {
  const response = await call(`${API_URL}/api/reconcile/sample?use_ai=${useAi}`);
  return handle(response);
}

// fetch() throws "Failed to fetch" when it can't reach the server at all; replace it with something useful
async function call(url: string, init?: RequestInit): Promise<Response> {
  try {
    return await fetch(url, init);
  } catch {
    throw new Error(
      `Can't reach the backend at ${API_URL}. Is it running? ` +
        "Start it with: uvicorn app.main:app --app-dir backend --reload",
    );
  }
}

// Upload two CSV files. FormData is how browsers send files (the backend reads them with UploadFile).
export async function reconcileUpload(invoices: File, payments: File, useAi: boolean): Promise<ReconcileResult> {
  const form = new FormData();
  form.append("invoices", invoices);
  form.append("payments", payments);
  form.append("use_ai", String(useAi));
  const response = await call(`${API_URL}/api/reconcile`, { method: "POST", body: form });
  return handle(response);
}

export function sampleCsvUrl(name: "invoices" | "payments"): string {
  return `${API_URL}/api/sample/${name}.csv`;
}

async function handle(response: Response): Promise<ReconcileResult> {
  if (!response.ok) {
    // FastAPI sends errors as {"detail": "..."}; show that message if there is one
    const body = await response.json().catch(() => null);
    throw new Error(body?.detail ?? `Backend returned ${response.status}`);
  }
  return response.json();
}

export function formatMoney(amount: number, currency = "USD"): string {
  return new Intl.NumberFormat("en-US", { style: "currency", currency }).format(amount);
}
