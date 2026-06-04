"use client"

import { useRef, useEffect } from "react"
import { ChatMessage } from "@/lib/types"
import PlotlyChart from "./PlotlyChart"
import { Send } from "lucide-react"

interface Props {
  messages: ChatMessage[]
  input: string
  loading: boolean
  activeFile?: string
  onInput: (v: string) => void
  onSend: () => void
}

export default function ChatBox({ messages, input, loading, activeFile, onInput, onSend }: Props) {
  const endRef = useRef<HTMLDivElement>(null)
  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" })
  }, [messages, loading])

  const bubbleClass = (m: ChatMessage) => {
    if (m.type === "clarification") return "bg-amber-50 border border-amber-200 text-amber-900"
    if (m.type === "off_topic") return "bg-slate-100 text-slate-500 italic"
    if (m.type === "error") return "bg-red-50 border border-red-200 text-red-700"
    return "bg-slate-100 text-slate-800"
  }

  return (
    <div className="bg-white rounded-xl border border-slate-200 shadow-sm flex flex-col h-[520px]">
      <div className="px-6 py-4 border-b border-slate-100">
        <h2 className="text-lg font-bold text-slate-900">💬 Ask your data</h2>
        {activeFile && <p className="text-xs text-slate-400">Scoped to {activeFile}</p>}
      </div>

      <div className="flex-1 overflow-y-auto px-6 py-4 space-y-4">
        {messages.length === 0 && (
          <p className="text-center text-sm text-slate-400 mt-8">
            Ask anything — e.g. "What's the average by category?" or "Show top 10 rows."
          </p>
        )}
        {messages.map((m) =>
          m.role === "user" ? (
            <div key={m.id} className="flex justify-end">
              <div className="max-w-md bg-indigo-600 text-white rounded-2xl rounded-tr-sm px-4 py-2.5 text-sm">
                {m.content}
              </div>
            </div>
          ) : (
            <div key={m.id} className="flex gap-2.5">
              <div className="w-7 h-7 rounded-full bg-indigo-100 flex items-center justify-center text-[11px] font-bold text-indigo-600 flex-shrink-0">
                AI
              </div>
              <div className="max-w-xl">
                <div className={`rounded-2xl rounded-tl-sm px-4 py-2.5 text-sm whitespace-pre-wrap ${bubbleClass(m)}`}>
                  {m.content}
                </div>
                {m.chart && (
                  <div className="mt-2 bg-white border border-slate-200 rounded-lg p-3 shadow-sm">
                    {m.chart.title && (
                      <p className="text-xs font-semibold text-slate-500 uppercase tracking-wide mb-2">
                        {m.chart.title}
                      </p>
                    )}
                    <PlotlyChart spec={m.chart} />
                  </div>
                )}
              </div>
            </div>
          )
        )}
        {loading && (
          <div className="flex gap-2.5">
            <div className="w-7 h-7 rounded-full bg-indigo-100 flex items-center justify-center text-[11px] font-bold text-indigo-600">
              AI
            </div>
            <div className="bg-slate-100 rounded-2xl rounded-tl-sm px-4 py-3 flex gap-1">
              {[0, 0.2, 0.4].map((d) => (
                <span key={d} className="w-2 h-2 bg-indigo-400 rounded-full animate-bounce" style={{ animationDelay: `${d}s` }} />
              ))}
            </div>
          </div>
        )}
        <div ref={endRef} />
      </div>

      <div className="border-t border-slate-100 p-4 flex gap-3">
        <textarea
          value={input}
          onChange={(e) => onInput(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault()
              onSend()
            }
          }}
          placeholder="Ask about your data..."
          disabled={loading}
          rows={1}
          className="flex-1 border border-slate-300 rounded-lg px-4 py-2.5 text-sm text-slate-900 placeholder-slate-400 resize-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent outline-none disabled:bg-slate-50"
        />
        <button
          onClick={onSend}
          disabled={!input.trim() || loading}
          className="bg-indigo-600 hover:bg-indigo-700 disabled:opacity-40 text-white rounded-lg px-4 flex items-center"
        >
          <Send className="w-4 h-4" />
        </button>
      </div>
    </div>
  )
}
