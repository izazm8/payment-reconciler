import type { DisplayStatus, Summary } from "../lib/api";

// Number tiles at the top. Counts include the person's approve/reject decisions.
// No "use client": it only displays data it receives as props.
export default function SummaryCards({
  summary,
  counts,
}: {
  summary: Summary; // from the backend (for the rules vs AI split)
  counts: Record<DisplayStatus, number>; // live counts after the person's decisions
}) {
  const total = summary.total_payments;
  const done = counts.auto_accepted + counts.approved;
  const doneShare = total ? Math.round((done / total) * 100) : 0;

  const cards = [
    {
      label: "Auto-accepted",
      value: counts.auto_accepted,
      note: `${summary.auto_by_rules} by rules, ${summary.auto_by_ai} by AI`,
      color: "text-emerald-700",
    },
    { label: "Needs review", value: counts.needs_review, note: "waiting for you", color: "text-amber-700" },
    { label: "Approved by you", value: counts.approved, note: "after review", color: "text-sky-700" },
    {
      label: "Unmatched / rejected",
      value: counts.unmatched + counts.rejected,
      note: "need manual matching",
      color: "text-rose-700",
    },
  ];

  return (
    <div className="space-y-3">
      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        {cards.map((card) => (
          <div key={card.label} className="rounded-xl border border-zinc-200 bg-white p-4">
            <p className="text-sm text-zinc-500">{card.label}</p>
            <p className={`mt-1 text-3xl font-semibold tabular-nums ${card.color}`}>{card.value}</p>
            <p className="mt-1 text-xs text-zinc-500">{card.note}</p>
          </div>
        ))}
      </div>
      {/* Progress: how much of the batch is settled (auto-accepted + approved) */}
      <div>
        <div className="flex justify-between text-xs text-zinc-500">
          <span>
            {done} of {total} payments settled
          </span>
          <span className="tabular-nums">{doneShare}%</span>
        </div>
        <div className="mt-1 h-2 rounded-full bg-zinc-200">
          <div className="h-2 rounded-full bg-emerald-500 transition-all" style={{ width: `${doneShare}%` }} />
        </div>
      </div>
    </div>
  );
}
