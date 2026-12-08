import { formatMoney, type Row, type Status } from "../lib/api";

// The main table: one row per payment, showing what it was matched to and why.

const STATUS_STYLE: Record<Status, { label: string; badge: string; row: string }> = {
  auto_accepted: { label: "Auto-accepted", badge: "bg-emerald-50 text-emerald-700 ring-emerald-200", row: "" },
  needs_review: { label: "Needs review", badge: "bg-amber-50 text-amber-800 ring-amber-200", row: "bg-amber-50/40" },
  unmatched: { label: "Unmatched", badge: "bg-rose-50 text-rose-700 ring-rose-200", row: "bg-rose-50/40" },
};

function ConfidenceBar({ value }: { value: number }) {
  const color = value >= 80 ? "bg-emerald-500" : value >= 60 ? "bg-amber-500" : "bg-rose-500";
  return (
    <div className="flex items-center gap-2">
      <div className="h-1.5 w-16 rounded-full bg-zinc-200">
        <div className={`h-1.5 rounded-full ${color}`} style={{ width: `${value}%` }} />
      </div>
      <span className="text-xs tabular-nums text-zinc-600">{value}</span>
    </div>
  );
}

export default function ResultsTable({ rows }: { rows: Row[] }) {
  if (rows.length === 0) {
    return <p className="py-12 text-center text-sm text-zinc-500">No payments in this view.</p>;
  }

  return (
    <div className="overflow-x-auto rounded-xl border border-zinc-200 bg-white">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-zinc-200 bg-zinc-50 text-xs uppercase tracking-wide text-zinc-500">
          <tr>
            <th className="px-4 py-3 font-medium">Payment</th>
            <th className="px-4 py-3 font-medium">Matched to</th>
            <th className="px-4 py-3 font-medium">Status</th>
            <th className="px-4 py-3 font-medium">Confidence</th>
            <th className="px-4 py-3 font-medium">Reason</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-zinc-100">
          {rows.map(({ payment, match, invoices, status }) => (
            <tr key={payment.payment_id} className={`align-top ${STATUS_STYLE[status].row}`}>
              {/* Payment: who paid, how much, and the note they wrote */}
              <td className="px-4 py-3">
                <div className="font-medium text-zinc-900">{payment.payer_name}</div>
                <div className="tabular-nums text-zinc-700">
                  {formatMoney(payment.amount, payment.currency)}
                  {payment.fee !== null && (
                    <span className="text-xs text-zinc-500"> + {formatMoney(payment.fee)} fee</span>
                  )}
                </div>
                <div className="mt-0.5 text-xs text-zinc-500">
                  {payment.payment_id} · {payment.payment_date} · {payment.source}
                  {payment.reference && <> · “{payment.reference}”</>}
                </div>
              </td>

              {/* Matched invoice(s) */}
              <td className="px-4 py-3">
                {invoices.length === 0 ? (
                  <span className="text-zinc-400">—</span>
                ) : (
                  invoices.map((inv) => (
                    <div key={inv.invoice_id} className="mb-1 last:mb-0">
                      <span className="font-medium text-zinc-900">{inv.invoice_id}</span>{" "}
                      <span className="tabular-nums text-zinc-700">{formatMoney(inv.amount, inv.currency)}</span>
                      <div className="text-xs text-zinc-500">{inv.customer_name}</div>
                    </div>
                  ))
                )}
              </td>

              {/* Status + who decided (rules or AI) */}
              <td className="px-4 py-3">
                <span className={`inline-block rounded-full px-2 py-0.5 text-xs font-medium ring-1 ${STATUS_STYLE[status].badge}`}>
                  {STATUS_STYLE[status].label}
                </span>
                {match && (
                  <div className="mt-1 text-xs text-zinc-500">
                    {match.method === "ai" ? "AI" : "Rule"}
                    {match.match_type === "partial" && " · partial"}
                  </div>
                )}
              </td>

              <td className="px-4 py-3">{match ? <ConfidenceBar value={match.confidence} /> : null}</td>

              <td className="max-w-sm px-4 py-3 text-zinc-600">{match?.reason}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
