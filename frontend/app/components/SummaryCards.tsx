import type { Summary } from "../lib/api";

// Four number tiles at the top of the page. No "use client": it only displays data.
export default function SummaryCards({ summary }: { summary: Summary }) {
  const automatedShare = summary.total_payments
    ? Math.round((summary.auto_accepted / summary.total_payments) * 100)
    : 0;

  const cards = [
    { label: "Payments", value: summary.total_payments, note: "in this batch", color: "text-zinc-900" },
    {
      label: "Auto-accepted",
      value: summary.auto_accepted,
      note: `${automatedShare}% · ${summary.auto_by_rules} by rules, ${summary.auto_by_ai} by AI`,
      color: "text-emerald-700",
    },
    { label: "Needs review", value: summary.needs_review, note: "a person should check", color: "text-amber-700" },
    { label: "Unmatched", value: summary.unmatched, note: "no suggestion", color: "text-rose-700" },
  ];

  return (
    <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
      {cards.map((card) => (
        <div key={card.label} className="rounded-xl border border-zinc-200 bg-white p-4">
          <p className="text-sm text-zinc-500">{card.label}</p>
          <p className={`mt-1 text-3xl font-semibold tabular-nums ${card.color}`}>{card.value}</p>
          <p className="mt-1 text-xs text-zinc-500">{card.note}</p>
        </div>
      ))}
    </div>
  );
}
