"use client"

import { Dataset, ColumnType } from "@/lib/types"

const TYPE_BADGE: Record<ColumnType, string> = {
  numerical: "bg-emerald-100 text-emerald-700",
  categorical: "bg-violet-100 text-violet-700",
  date: "bg-sky-100 text-sky-700",
}

const TYPE_DEF: Record<ColumnType, string> = {
  numerical: "Quantitative — measurable values you can do math on (mean, sum).",
  categorical: "Qualitative — labels/groups from a finite set.",
  date: "Date/time values.",
}

export default function DataPreview({ dataset }: { dataset: Dataset }) {
  const typeOf = (col: string): ColumnType =>
    dataset.columns.find((c) => c.name === col)?.type || "categorical"

  const cols = dataset.columns.map((c) => c.name)

  return (
    <div className="bg-white rounded-xl border border-slate-200 shadow-sm p-6">
      <h2 className="text-lg font-bold text-slate-900 mb-1">📋 Data Preview</h2>
      <p className="text-sm text-slate-500 mb-4">First 5 rows of {dataset.filename}</p>

      {/* legend */}
      <div className="flex flex-wrap gap-3 mb-4">
        {(["numerical", "categorical", "date"] as ColumnType[]).map((t) => (
          <div key={t} className="flex items-center gap-1.5" title={TYPE_DEF[t]}>
            <span className={`px-2 py-0.5 rounded text-xs font-semibold capitalize ${TYPE_BADGE[t]}`}>
              {t}
            </span>
            <span className="text-xs text-slate-500">{TYPE_DEF[t]}</span>
          </div>
        ))}
      </div>

      <div className="overflow-x-auto border border-slate-100 rounded-lg">
        <table className="w-full text-sm">
          <thead>
            <tr className="bg-slate-50 border-b border-slate-200">
              {cols.map((col) => (
                <th key={col} className="px-4 py-2.5 text-left whitespace-nowrap">
                  <div className="font-semibold text-slate-700">{col}</div>
                  <span className={`inline-block mt-1 px-2 py-0.5 rounded text-[10px] font-semibold capitalize ${TYPE_BADGE[typeOf(col)]}`}>
                    {typeOf(col)}
                  </span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {dataset.preview.map((row, i) => (
              <tr key={i} className="border-b border-slate-100 hover:bg-slate-50">
                {cols.map((col) => (
                  <td key={col} className="px-4 py-2 text-slate-600 whitespace-nowrap">
                    {row[col] === null || row[col] === undefined ? (
                      <span className="text-slate-300 italic">null</span>
                    ) : (
                      String(row[col])
                    )}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
