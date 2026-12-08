"use client";
// "use client" = this component runs in the browser, because it has state (useState) and click handlers.

import { useState } from "react";

import {
  reconcileSample,
  reconcileUpload,
  type Decision,
  type DisplayStatus,
  type ReconcileResult,
} from "../lib/api";
import ResultsTable, { type ViewRow } from "./ResultsTable";
import SummaryCards from "./SummaryCards";
import UploadPanel from "./UploadPanel";

type Source = "sample" | "upload";
type Filter = "all" | DisplayStatus;

const FILTERS: { key: Filter; label: string }[] = [
  { key: "all", label: "All" },
  { key: "needs_review", label: "Needs review" },
  { key: "auto_accepted", label: "Auto-accepted" },
  { key: "approved", label: "Approved" },
  { key: "rejected", label: "Rejected" },
  { key: "unmatched", label: "Unmatched" },
];

export default function ReconcileView() {
  // State: values that, when changed, make React re-draw the page
  const [source, setSource] = useState<Source>("sample");
  const [invoicesFile, setInvoicesFile] = useState<File | null>(null);
  const [paymentsFile, setPaymentsFile] = useState<File | null>(null);
  const [useAi, setUseAi] = useState(true);

  const [result, setResult] = useState<ReconcileResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState<Filter>("all");
  // The person's approve/reject decisions, by payment id. Browser memory only (lost on reload) until SQLite.
  const [decisions, setDecisions] = useState<Record<string, Decision>>({});

  const canRun = source === "sample" || (invoicesFile !== null && paymentsFile !== null);

  async function run() {
    setLoading(true);
    setError(null);
    try {
      const data =
        source === "sample"
          ? await reconcileSample(useAi)
          : await reconcileUpload(invoicesFile!, paymentsFile!, useAi);
      setResult(data);
      setDecisions({}); // new results -> start with no decisions
      setFilter("all");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong");
    } finally {
      setLoading(false);
    }
  }

  function decide(paymentId: string, decision: Decision | null) {
    setDecisions((current) => {
      const next = { ...current }; // never change state in place; make a copy
      if (decision === null) delete next[paymentId];
      else next[paymentId] = decision;
      return next;
    });
  }

  // Combine the backend's result with the person's decisions
  const viewRows: ViewRow[] = result
    ? result.rows.map((row) => ({ ...row, displayStatus: decisions[row.payment.payment_id] ?? row.status }))
    : [];
  const counts: Record<DisplayStatus, number> = {
    auto_accepted: 0, needs_review: 0, unmatched: 0, approved: 0, rejected: 0,
  };
  viewRows.forEach((row) => counts[row.displayStatus]++);
  const visibleRows = viewRows.filter((row) => filter === "all" || row.displayStatus === filter);

  return (
    <div className="space-y-6">
      {/* Controls */}
      <div className="space-y-4 rounded-xl border border-zinc-200 bg-white p-4">
        <div className="flex flex-wrap items-center gap-4">
          {/* Sample data vs upload */}
          <div className="flex rounded-lg bg-zinc-100 p-1 text-sm">
            {(["sample", "upload"] as const).map((s) => (
              <button
                key={s}
                onClick={() => setSource(s)}
                className={`rounded-md px-3 py-1 ${source === s ? "bg-white font-medium shadow-sm" : "text-zinc-600"}`}
              >
                {s === "sample" ? "Sample data" : "Upload CSVs"}
              </button>
            ))}
          </div>
          <div className="flex-1" />
          <label className="flex items-center gap-2 text-sm text-zinc-700">
            <input type="checkbox" checked={useAi} onChange={(e) => setUseAi(e.target.checked)} className="h-4 w-4" />
            Use AI for hard cases
          </label>
          <button
            onClick={run}
            disabled={loading || !canRun}
            className="rounded-lg bg-zinc-900 px-4 py-2 text-sm font-medium text-white hover:bg-zinc-700 disabled:opacity-40"
          >
            {loading ? "Reconciling…" : "Reconcile"}
          </button>
        </div>

        {source === "sample" ? (
          <p className="text-sm text-zinc-500">Uses data/invoices.csv and data/payments.csv from the project.</p>
        ) : (
          <UploadPanel
            invoicesFile={invoicesFile}
            paymentsFile={paymentsFile}
            onInvoices={setInvoicesFile}
            onPayments={setPaymentsFile}
          />
        )}
      </div>

      {error && <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">{error}</div>}

      {loading && source === "upload" && useAi && (
        <p className="text-sm text-zinc-500">New data goes to the AI, so this can take a minute on the free tier.</p>
      )}

      {!result && !loading && !error && (
        <p className="py-12 text-center text-sm text-zinc-500">Click “Reconcile” to match the payments.</p>
      )}

      {result && (
        <>
          <SummaryCards summary={result.summary} counts={counts} />

          {/* Filter tabs */}
          <div className="flex flex-wrap items-center gap-2">
            {FILTERS.map((f) => {
              const count = f.key === "all" ? viewRows.length : counts[f.key];
              const active = filter === f.key;
              return (
                <button
                  key={f.key}
                  onClick={() => setFilter(f.key)}
                  className={`rounded-full px-3 py-1 text-sm ${
                    active ? "bg-zinc-900 text-white" : "bg-white text-zinc-700 ring-1 ring-zinc-200 hover:bg-zinc-50"
                  }`}
                >
                  {f.label} <span className="tabular-nums opacity-70">{count}</span>
                </button>
              );
            })}
            {Object.keys(decisions).length > 0 && (
              <span className="ml-auto text-xs text-zinc-500">Decisions are not saved yet (lost on reload).</span>
            )}
          </div>

          <ResultsTable rows={visibleRows} onDecide={decide} />
        </>
      )}
    </div>
  );
}
