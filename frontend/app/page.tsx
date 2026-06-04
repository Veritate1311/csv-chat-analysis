"use client"

import { useEffect, useState } from "react"
import { createSession, uploadFiles, sendChat } from "@/lib/api"
import { Dataset, ChatMessage } from "@/lib/types"
import FileTabs from "./components/FileTabs"
import DataPreview from "./components/DataPreview"
import DataSummary from "./components/DataSummary"
import ChatBox from "./components/ChatBox"
import { UploadCloud, CheckCircle, Loader2, Table2, Brain, MessageSquare } from "lucide-react"

type Tab = "preview" | "summary" | "chat"

const TABS: { id: Tab; label: string; icon: any }[] = [
  { id: "preview", label: "Data Preview", icon: Table2 },
  { id: "summary", label: "Summary", icon: Brain },
  { id: "chat", label: "Ask Questions", icon: MessageSquare },
]

export default function Home() {
  const [sessionId, setSessionId] = useState<string | null>(null)
  const [datasets, setDatasets] = useState<Dataset[]>([])
  const [active, setActive] = useState(0)
  const [tab, setTab] = useState<Tab>("preview")
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [input, setInput] = useState("")
  const [loading, setLoading] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [toast, setToast] = useState<string | null>(null)

  useEffect(() => {
    createSession().then(setSessionId).catch(() => setError("Failed to start session"))
  }, [])

  const showToast = (msg: string) => {
    setToast(msg)
    setTimeout(() => setToast(null), 3500)
  }

  async function handleUpload(files: File[]) {
    if (!sessionId || files.length === 0) return
    const csvs = files.filter((f) => f.name.endsWith(".csv"))
    if (csvs.length === 0) {
      setError("Please choose .csv files")
      return
    }
    setUploading(true)
    setError(null)
    try {
      const result = await uploadFiles(sessionId, csvs)
      setDatasets(result)
      setActive(0)
      setTab("preview")
      showToast(`Uploaded ${result.length} file(s) successfully`)
    } catch (e) {
      setError(e instanceof Error ? e.message : "Upload failed")
    } finally {
      setUploading(false)
    }
  }

  async function handleSend() {
    if (!input.trim() || !sessionId || loading) return
    const q = input.trim()
    setInput("")
    setMessages((m) => [...m, { id: Date.now() + "u", role: "user", content: q }])
    setLoading(true)
    try {
      const res = await sendChat(sessionId, q, datasets[active]?.filename)
      setMessages((m) => [
        ...m,
        { id: Date.now() + "a", role: "assistant", content: res.answer, type: res.answer_type, chart: res.chart },
      ])
    } catch (e) {
      setMessages((m) => [
        ...m,
        { id: Date.now() + "e", role: "assistant", content: e instanceof Error ? e.message : "Error", type: "error" },
      ])
    } finally {
      setLoading(false)
    }
  }

  const activeDs = datasets[active]

  // ===== LANDING (exact DEVA-style dark UI) =====
  if (datasets.length === 0) {
    return (
      <div className="min-h-screen bg-gradient-to-b from-[#18223a] via-[#111a2e] to-[#0a111e] text-slate-100 overflow-y-auto">
        <div className="max-w-5xl mx-auto px-6 py-14">
          <h1 className="text-center text-4xl md:text-5xl font-extrabold tracking-tight mb-12">
            <span className="mr-3">🧑‍💼</span>MultiChat CSV Application
          </h1>

          {/* Two info cards */}
          <div className="grid md:grid-cols-2 gap-6 mb-14">
            <div className="rounded-2xl border border-slate-700/40 bg-slate-800/25 p-8 shadow-xl">
              <h2 className="text-2xl font-bold mb-4 pl-4 border-l-4 border-indigo-500">
                Unlock the Power of Your Data
              </h2>
              <p className="text-slate-400 leading-relaxed">
                Upload your dataset and let our advanced AI transform raw numbers
                into clear, actionable insights. No coding required — just upload
                and discover what your data has been trying to tell you.
              </p>
            </div>

            <div className="rounded-2xl border border-slate-700/40 bg-slate-800/25 p-8 shadow-xl">
              <h2 className="text-2xl font-bold mb-4 pl-4 border-l-4 border-indigo-500">
                Key Benefits
              </h2>
              <ul className="space-y-3 list-disc list-inside text-slate-400">
                <li>
                  <span className="font-semibold text-slate-100">Instant Exploration</span>
                  {" "}– Understand your data in seconds
                </li>
                <li>
                  <span className="font-semibold text-slate-100">Smart Visualizations</span>
                  {" "}– See patterns you might have missed
                </li>
                <li>
                  <span className="font-semibold text-slate-100">Actionable Insights</span>
                  {" "}– Make data-driven decisions with confidence
                </li>
              </ul>
            </div>
          </div>

          {/* Upload */}
          <h2 className="text-3xl font-bold mb-2">Upload Your Dataset</h2>
          <div className="w-16 h-1 bg-indigo-500 rounded mb-6" />

          <div
            className="rounded-xl border-2 border-dashed border-indigo-500/40 p-6"
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault()
              handleUpload(Array.from(e.dataTransfer.files))
            }}
          >
            <p className="font-semibold text-sm text-slate-200 mb-3">Choose a CSV file</p>
            <div className="flex items-center justify-between bg-[#0c1322] rounded-lg px-6 py-5 gap-4 flex-wrap">
              <div className="flex items-center gap-4">
                {uploading ? (
                  <Loader2 className="w-8 h-8 text-indigo-400 animate-spin" />
                ) : (
                  <UploadCloud className="w-8 h-8 text-slate-400" />
                )}
                <div>
                  <p className="font-semibold text-slate-100">Drag and drop file here</p>
                  <p className="text-xs text-slate-500">Limit 200MB per file • CSV (multiple allowed)</p>
                </div>
              </div>
              <label className="bg-[#1a2336] border border-slate-600 rounded-md px-5 py-2.5 cursor-pointer hover:bg-[#232f47] text-sm font-medium transition-colors">
                Browse files
                <input type="file" multiple accept=".csv" className="hidden" disabled={uploading}
                  onChange={(e) => handleUpload(Array.from(e.target.files || []))} />
              </label>
            </div>
          </div>
        </div>

        {error && (
          <div className="fixed bottom-4 right-4 bg-red-900/80 border border-red-700 text-red-200 px-4 py-3 rounded-lg shadow-lg text-sm">
            {error}
          </div>
        )}
      </div>
    )
  }

  // ===== AFTER UPLOAD (dark, tabbed) =====
  return (
    <div className="h-screen flex flex-col bg-[#0c1322] text-slate-100 overflow-hidden">
      <header className="bg-[#111a2e] border-b border-slate-700/50 flex-shrink-0">
        <div className="max-w-6xl mx-auto px-6 py-4 flex items-center justify-between">
          <div>
            <h1 className="text-xl font-bold">🧑‍💼 MultiChat CSV Application</h1>
            <p className="text-xs text-slate-400">Upload, explore, and ask questions about your data</p>
          </div>
          <label className="inline-flex items-center gap-2 px-4 py-2 bg-indigo-600 text-white rounded-lg cursor-pointer hover:bg-indigo-700 text-sm font-medium">
            {uploading ? <Loader2 className="w-4 h-4 animate-spin" /> : <UploadCloud className="w-4 h-4" />}
            Upload more
            <input type="file" multiple accept=".csv" className="hidden" disabled={uploading}
              onChange={(e) => handleUpload(Array.from(e.target.files || []))} />
          </label>
        </div>
      </header>

      <div className="bg-[#111a2e] border-b border-slate-700/50 flex-shrink-0">
        <div className="max-w-6xl mx-auto px-6 pt-3">
          <FileTabs datasets={datasets} active={active} onSelect={(i) => { setActive(i); setTab("preview") }} />
          <nav className="flex gap-1 mt-3">
            {TABS.map(({ id, label, icon: Icon }) => (
              <button key={id} onClick={() => setTab(id)}
                className={`flex items-center gap-2 px-4 py-2.5 text-sm font-medium border-b-2 -mb-px transition-colors ${
                  tab === id ? "border-indigo-500 text-indigo-400" : "border-transparent text-slate-400 hover:text-slate-100"
                }`}>
                <Icon className="w-4 h-4" />
                {label}
              </button>
            ))}
          </nav>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto">
        <div className="max-w-6xl mx-auto px-6 py-6">
          {activeDs && tab === "preview" && <DataPreview dataset={activeDs} />}
          {activeDs && tab === "summary" && <DataSummary dataset={activeDs} />}
          {activeDs && tab === "chat" && (
            <ChatBox messages={messages} input={input} loading={loading}
              activeFile={activeDs.filename} onInput={setInput} onSend={handleSend} />
          )}
        </div>
      </div>

      {error && (
        <div className="fixed bottom-4 right-4 bg-red-900/80 border border-red-700 text-red-200 px-4 py-3 rounded-lg shadow-lg text-sm z-20">{error}</div>
      )}
      {toast && (
        <div className="fixed top-20 right-4 bg-green-900/80 border border-green-700 text-green-200 px-4 py-3 rounded-lg shadow-lg text-sm z-20 flex items-center gap-2">
          <CheckCircle className="w-4 h-4" /> {toast}
        </div>
      )}
    </div>
  )
}
