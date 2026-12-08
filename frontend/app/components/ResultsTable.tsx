import { formatMoney, type Decision, type DisplayStatus, type Row } from "../lib/api";

// The main table: one row per payment, what it was matched to, why, and approve/reject buttons.

export type ViewRow = Row & { displayStatus: DisplayStatus };

const STATUS_STYLE: Record<DisplayStatus, { label: string; badge: string; row: string }> = {
  auto_accepted: { label: "Auto-accepted", badge: "bg-emerald-50 text-emerald-700 ring-emerald-200", row: "" },
  needs_review: { label: "Needs review", badge: "bg-amber-50 text-amber-800 ring-amber-200", row: "bg-amber-50/40" },
  unmatched: { label: "Unmatched", badge: "bg-rose-50 text-rose-700 ring-rose-200", row: "bg-rose-50/40" },
  approved: { label: "Approved", badge: "bg-sky-50 text-sky-700 ring-sky-200", row: "" },
  rejected: { label: "Rejected", badge: "bg-zinc-100 text-zinc-600 ring-zinc-300", row: "bg-zinc-50" },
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

// The buttons in the last column. `onDecide(null)` means "undo my decision".
function Actions({ row, onDecide }: { row: ViewRow; onDecide: (decision: Decision | null) => void }) {
  const hasSuggestion = row.invoices.length > 0;
  const button = "rounded-md px-2.5 py-1 text-xs font-medium";

  if (row.displayStatus === "approved" || row.displayStatus === "rejected") {
    return (
      <button onClick={() => onDecide(null)} className={`${button} text-zinc-600 ring-1 ring-zinc-300 hover:bg-zinc-100`}>
        Undo
      </button>
    );
  }
  if (row.displayStatus === "needs_review" && hasSuggestion) {
    return (
      <div className="flex gap-2">
        <button onClick={() => onDecide("approved")} className={`${button} bg-emerald-600 text-white hover:bg-emerald-500`}>
          Approve
        </button>
        <button onClick={() => onDecide("rejected")} className={`${button} text-rose-700 ring-1 ring-rose-300 hover:bg-rose-50`}>
          Reject
        </button>
      </div>
    );
  }
  if (row.displayStatus === "auto_accepted") {
    // A person can still overrule an automatic match
    return (
      <button onClick={() => onDecide("rejected")} className="text-xs text-zinc-500 underline-offset-2 hover:text-rose-700 hover:underline">
        Reject
      </button>
    );
  }
  return <span className="text-xs text-zinc-400">No suggestion</span>;
}

export default function ResultsTable({
  rows,
  onDecide,
}: {
  rows: ViewRow[];
  onDecide: (paymentId: string, decision: Decision | null) => void;
}) {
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
            <th className="px-4 py-3 font-medium">Action</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-zinc-100">
          {rows.map((row) => {
            const { payment, match, invoices, displayStatus } = row;
            const style = STATUS_STYLE[displayStatus];
            return (
              <tr key={payment.payment_id} className={`align-top ${style.row}`}>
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

                {/* Matched invoice(s); crossed out if the person rejected the match */}
                <td className={`px-4 py-3 ${displayStatus === "rejected" ? "line-through opacity-50" : ""}`}>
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
                  <span className={`inline-block whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium ring-1 ${style.badge}`}>
                    {style.label}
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

                <td className="px-4 py-3">
                  <Actions row={row} onDecide={(decision) => onDecide(payment.payment_id, decision)} />
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
