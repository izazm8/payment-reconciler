"use client";
// "use client" = this component runs in the browser, because it has state (useState) and click handlers.

import { useState } from "react";

import { reconcileSample, type ReconcileResult, type Status } from "../lib/api";
import ResultsTable from "./ResultsTable";
import SummaryCards from "./SummaryCards";

type Filter = "all" | Status;

const FILTERS: { key: Filter; label: string }[] = [
  { key: "all", label: "All" },
  { key: "needs_review", label: "Needs review" },
  { key: "auto_accepted", label: "Auto-accepted" },
  { key: "unmatched", label: "Unmatched" },
];

export default function ReconcileView() {
  // State: values that, when changed, make React re-draw the page
  const [result, setResult] = useState<ReconcileResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [useAi, setUseAi] = useState(true);
  const [filter, setFilter] = useState<Filter>("all");

  async function run() {
    setLoading(true);
    setError(null);
    try {
      setResult(await reconcileSample(useAi));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong");
    } finally {
      setLoading(false);
    }
  }

  const rows = result ? result.rows.filter((r) => filter === "all" || r.status === filter) : [];

  return (
    <div className="space-y-6">
      {/* Controls */}
      <div className="flex flex-wrap items-center gap-4 rounded-xl border border-zinc-200 bg-white p-4">
        <div className="flex-1">
          <p className="font-medium text-zinc-900">Sample data</p>
          <p className="text-sm text-zinc-500">data/invoices.csv and data/payments.csv from the project</p>
        </div>
        <label className="flex items-center gap-2 text-sm text-zinc-700">
          <input type="checkbox" checked={useAi} onChange={(e) => setUseAi(e.target.checked)} className="h-4 w-4" />
          Use AI for hard cases
        </label>
        <button
          onClick={run}
          disabled={loading}
          className="rounded-lg bg-zinc-900 px-4 py-2 text-sm font-medium text-white hover:bg-zinc-700 disabled:opacity-50"
        >
          {loading ? "Reconciling…" : "Reconcile"}
        </button>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
          Could not reach the backend ({error}). Is it running on port 8000?
        </div>
      )}

      {!result && !loading && !error && (
        <p className="py-12 text-center text-sm text-zinc-500">Click “Reconcile” to match the sample payments.</p>
      )}

      {result && (
        <>
          <SummaryCards summary={result.summary} />

          {/* Filter tabs */}
          <div className="flex gap-2">
            {FILTERS.map((f) => {
              const count = f.key === "all" ? result.rows.length : result.rows.filter((r) => r.status === f.key).length;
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
          </div>

          <ResultsTable rows={rows} />
        </>
      )}
    </div>
  );
}
