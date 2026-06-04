"use client"

import { Dataset } from "@/lib/types"

export default function DataSummary({ dataset }: { dataset: Dataset }) {
  const numCount = dataset.columns.filter((c) => c.type === "numerical").length
  const catCount = dataset.columns.filter((c) => c.type === "categorical").length
  const dateCount = dataset.columns.filter((c) => c.type === "date").length

  return (
    <div className="bg-white rounded-xl border border-slate-200 shadow-sm p-6">
      <h2 className="text-lg font-bold text-slate-900 mb-4">🧠 Data Summary</h2>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-5">
        <Stat label="Rows" value={dataset.rows.toLocaleString()} />
        <Stat label="Columns" value={String(dataset.cols)} />
        <Stat label="Numerical" value={String(numCount)} accent="text-emerald-600" />
        <Stat label="Categorical" value={String(catCount + dateCount)} accent="text-violet-600" />
      </div>

      <div className="bg-indigo-50 border border-indigo-100 rounded-lg p-4 mb-5">
        <p className="text-sm text-slate-700 leading-relaxed">{dataset.summary}</p>
      </div>

      {dataset.cleaning && (
        <div className="bg-slate-50 border border-slate-200 rounded-lg p-4 mb-5">
          <p className="text-xs font-semibold text-slate-500 uppercase tracking-wide mb-2">
            Data cleaning applied
          </p>
          <ul className="text-sm text-slate-600 space-y-1">
            <li>
              Rows: {dataset.cleaning.rows_before.toLocaleString()} →{" "}
              {dataset.cleaning.rows_after.toLocaleString()}
              {dataset.cleaning.duplicates_removed > 0 &&
                ` (${dataset.cleaning.duplicates_removed} duplicate${dataset.cleaning.duplicates_removed > 1 ? "s" : ""} removed)`}
            </li>
            <li>Missing values: {dataset.cleaning.total_missing.toLocaleString()} (kept as null)</li>
            {dataset.cleaning.coerced?.length > 0 && (
              <li>Type fixes: {dataset.cleaning.coerced.join(", ")}</li>
            )}
          </ul>
        </div>
      )}

      <div className="flex flex-wrap gap-2">
        {dataset.columns.map((c) => (
          <span
            key={c.name}
            className="px-2.5 py-1 bg-slate-100 text-slate-600 rounded-md text-xs"
            title={`${c.type} • ${c.stats.missing_pct ?? 0}% missing • ${c.stats.unique ?? 0} unique`}
          >
            {c.name}
          </span>
        ))}
      </div>
    </div>
  )
}

function Stat({ label, value, accent = "text-slate-900" }: { label: string; value: string; accent?: string }) {
  return (
    <div className="bg-slate-50 rounded-lg p-3 text-center">
      <div className={`text-2xl font-bold ${accent}`}>{value}</div>
      <div className="text-xs text-slate-500 mt-0.5">{label}</div>
    </div>
  )
}
