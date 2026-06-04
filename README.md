# Chat-Based Data Analysis on Multiple CSVs

Upload one or more CSV files and ask questions in plain English. The system
replies with text and, when useful, an inline chart — and questions can span
multiple files.

## Problem statement

Analysts often have several related CSV exports and simple questions about them
("how many orders were over $500?", "revenue by month", "which products sell
most?"). Writing code or pivot tables for each one is slow. This PoC lets a user
upload multiple CSVs and ask those questions conversationally, getting grounded
text and/or charts, with follow-up support.

## How it works

On upload, each CSV is read, **cleaned** (trim text, drop empty rows/columns and
duplicates, fix data types), profiled (column types + stats), summarized, and
loaded into an in-memory SQLite table. When you ask a question, the model routes
it to **compute**, **explain**, or **clarify**. For a compute question the model
writes one **read-only SQL `SELECT`** (text-to-SQL); SQLite runs it (filters,
GROUP BY, joins across files), and the model turns the result rows into a plain
answer (the SQL is never shown). A chart is added inline when a visual is more
useful. Numbers always come from SQL, not the model, so they stay accurate.
Conversation history is kept per session, so follow-ups like "now break it down
by month" work.

## How to set up and run

Requirements: Python 3.11/3.12, Node 20+, and an Anthropic and/or OpenAI API key.

**Backend**
```bash
cd backend
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # add your API key(s)
uvicorn app.main:app --reload # http://localhost:8000
```

**Frontend** (second terminal)
```bash
cd frontend
npm install
cp .env.example .env.local    # NEXT_PUBLIC_API_URL=http://localhost:8000
npm run dev                   # http://localhost:3000
```

**Or with Docker**
```bash
export ANTHROPIC_API_KEY=...   # and/or OPENAI_API_KEY
docker compose up --build      # frontend :3000, backend :8000
```

Open http://localhost:3000, upload CSV(s), and ask away.

## Libraries used and why

**Backend** — **FastAPI** (typed async HTTP API with auto validation/docs),
**Pandas** (CSV parsing, cleaning, profiling), **SQLite** (stdlib in-memory query
engine for text-to-SQL — no DB server, and SELECT-only is easy to sandbox),
**anthropic / openai** (the LLM, behind one wrapper with automatic fallback),
**Pydantic** (request/response models).
**Frontend** — **Next.js + TypeScript + TailwindCSS** (app + typed UI), **Plotly
(react-plotly.js)** (one library covering every chart type, including histogram,
box, and heatmap).

## How evaluation could be performed

Because numbers come from SQL and the model only writes the query and the wording,
accuracy is testable at the query layer: run a golden set of question → expected
result pairs and compare, and cross-check generated-SQL results against an
independent Pandas implementation. Performance is measured by loading larger CSVs
(10k–1M rows) and timing upload/clean/profile and per-question latency.
Robustness is covered by malformed/dirty files, ambiguous and adversarial
questions, SQL-safety attempts, and multi-file/multi-turn cases. Full detail is
in [EVALUATION.md](./EVALUATION.md); design trade-offs are in
[ASSUMPTIONS.md](./ASSUMPTIONS.md).
