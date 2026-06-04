"use client"

import dynamic from "next/dynamic"
import { ChartSpec } from "@/lib/types"

const Plot = dynamic(() => import("react-plotly.js"), { ssr: false })

const PALETTE = ["#6366f1", "#10b981", "#f59e0b", "#ef4444", "#8b5cf6", "#3b82f6", "#ec4899", "#14b8a6"]

export default function PlotlyChart({ spec }: { spec: ChartSpec }) {
  let data: any[] = []
  const layout: any = {
    autosize: true,
    margin: { l: 50, r: 20, t: 10, b: 50 },
    paper_bgcolor: "transparent",
    plot_bgcolor: "transparent",
    font: { size: 11, color: "#334155" },
    showlegend: false,
  }

  switch (spec.kind) {
    case "histogram":
      data = [{ x: spec.x, type: "histogram", marker: { color: "#6366f1" } }]
      break
    case "box":
      // if spec.x is present, Plotly draws one box per category
      data = [{ y: spec.y, ...(spec.x ? { x: spec.x } : {}), type: "box", marker: { color: "#6366f1" }, boxpoints: "outliers" }]
      if (spec.y_label) layout.yaxis = { title: spec.y_label }
      break
    case "heatmap":
      data = [{
        z: spec.z, x: spec.labels, y: spec.labels, type: "heatmap",
        colorscale: "RdBu", zmid: 0, showscale: true,
      }]
      layout.margin = { l: 90, r: 20, t: 10, b: 90 }
      break
    case "scatter":
      data = [{ x: spec.x, y: spec.y, type: "scatter", mode: "markers", marker: { color: "#6366f1", size: 6, opacity: 0.6 } }]
      if (spec.x_label) layout.xaxis = { title: spec.x_label }
      if (spec.y_label) layout.yaxis = { title: spec.y_label }
      break
    case "line":
      data = [{ x: spec.x, y: spec.y, type: "scatter", mode: "lines+markers", line: { color: "#6366f1" } }]
      break
    case "area":
      data = [{ x: spec.x, y: spec.y, type: "scatter", mode: "lines", fill: "tozeroy", line: { color: "#6366f1" } }]
      break
    case "bar":
      data = [{ x: spec.x, y: spec.y, type: "bar", marker: { color: "#6366f1" } }]
      break
    case "pie":
      data = [{
        labels: spec.labels, values: spec.values, type: "pie", hole: 0.3,
        marker: { colors: PALETTE },
      }]
      layout.showlegend = true
      break
  }

  return (
    <Plot
      data={data}
      layout={layout}
      config={{ responsive: true, displayModeBar: false }}
      style={{ width: "100%", height: "260px" }}
      useResizeHandler
    />
  )
}
