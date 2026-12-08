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

export type Status = "auto_accepted" | "needs_review" | "unmatched";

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
  const response = await fetch(`${API_URL}/api/reconcile/sample?use_ai=${useAi}`);
  if (!response.ok) {
    throw new Error(`Backend returned ${response.status}`);
  }
  return response.json();
}

export function formatMoney(amount: number, currency = "USD"): string {
  return new Intl.NumberFormat("en-US", { style: "currency", currency }).format(amount);
}
