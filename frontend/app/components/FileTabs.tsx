"use client"

import { Dataset } from "@/lib/types"
import { FileText } from "lucide-react"

interface Props {
  datasets: Dataset[]
  active: number
  onSelect: (i: number) => void
}

export default function FileTabs({ datasets, active, onSelect }: Props) {
  if (datasets.length === 0) return null
  return (
    <div className="flex gap-2 flex-wrap">
      {datasets.map((ds, i) => (
        <button
          key={ds.filename}
          onClick={() => onSelect(i)}
          className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-colors border ${
            i === active
              ? "bg-indigo-600 text-white border-indigo-600"
              : "bg-white text-slate-600 border-slate-200 hover:border-indigo-300"
          }`}
        >
          <FileText className="w-4 h-4" />
          {ds.filename}
          <span className={`text-xs ${i === active ? "text-indigo-200" : "text-slate-400"}`}>
            {ds.rows.toLocaleString()}×{ds.cols}
          </span>
        </button>
      ))}
    </div>
  )
}
