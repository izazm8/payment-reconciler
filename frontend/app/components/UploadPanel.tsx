"use client";

import { sampleCsvUrl } from "../lib/api";

// Two file pickers + links to download the sample CSVs as templates.
export default function UploadPanel({
  invoicesFile,
  paymentsFile,
  onInvoices,
  onPayments,
}: {
  invoicesFile: File | null;
  paymentsFile: File | null;
  onInvoices: (file: File | null) => void;
  onPayments: (file: File | null) => void;
}) {
  const pickers = [
    { label: "Invoices CSV", file: invoicesFile, onChange: onInvoices, sample: "invoices" as const },
    { label: "Payments CSV", file: paymentsFile, onChange: onPayments, sample: "payments" as const },
  ];

  return (
    <div className="grid gap-4 md:grid-cols-2">
      {pickers.map((p) => (
        <label
          key={p.label}
          className="flex cursor-pointer flex-col gap-1 rounded-lg border border-dashed border-zinc-300 p-4 hover:border-zinc-400"
        >
          <span className="text-sm font-medium text-zinc-900">{p.label}</span>
          <span className="truncate text-sm text-zinc-500">{p.file ? p.file.name : "Choose a .csv file"}</span>
          <input
            type="file"
            accept=".csv,text/csv"
            className="sr-only"
            onChange={(e) => p.onChange(e.target.files?.[0] ?? null)}
          />
          <a
            href={sampleCsvUrl(p.sample)}
            onClick={(e) => e.stopPropagation()}
            className="mt-1 w-fit text-xs text-sky-700 hover:underline"
          >
            Download sample
          </a>
        </label>
      ))}
    </div>
  );
}
