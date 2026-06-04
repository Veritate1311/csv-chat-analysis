# Assumptions & Design Decisions

## Scope
- This is a proof of concept, optimized for clarity and correctness over scale.
- Data and sessions are held **in memory** and lost on restart. A production build
  would persist sessions/data (Redis/object store) and use on-disk or columnar
  storage for large files.

## Data handling & cleaning
Cleaning runs once on upload, before any analysis:
- Column names are trimmed and spaces replaced with underscores.
- Text cells are trimmed; blank-like tokens (`""`, `na`, `n/a`, `null`, `none`)
  become missing.
- Fully-empty rows and columns are dropped; exact duplicate rows are removed.
- Object columns that are >=90% numeric are coerced to numbers; >=90%
  date-parseable (non-numeric) columns are coerced to dates.
- **Missing values are kept as NULL, not imputed.** Imputing (mean/median/mode)
  would change counts, sums and averages and make answers misleading; SQL handles
  NULLs correctly. The cleaning report (rows before/after, duplicates removed,
  type fixes, missing counts) is returned and shown in the UI.
- **Outliers are detected and reported (Tukey fences) but not removed**, for the
  same reason — removing rows would silently change results.

## Column type inference
- numerical: numeric dtype, or a column that parses as numeric on >=90% of values.
- categorical: text, or a low-cardinality numeric used as a label
  (`unique/rows < 0.05` and `unique <= 20`, e.g. an ID code).
- date: parses as datetime on >=90% of values.

## Query engine (text-to-SQL)
- Each CSV becomes a table in an **in-memory SQLite** database (Python stdlib, no
  external server). The model writes one SQL `SELECT`; SQLite computes the result.
- This was chosen over hand-coded Pandas operations so new question shapes
  (filters, joins, rankings, time buckets) need no new code, and over DuckDB
  because the data sizes here don't require it.
- Safety: generated SQL must be a single read-only `SELECT`/`WITH`; write keywords
  are rejected and a SQLite authorizer denies all write actions at the engine
  level; a `LIMIT` is enforced; a failed query is repaired once, else the system
  falls back to a schema-based explanation. The SQL is never shown to the user.

## LLM usage
- One wrapper supports Anthropic and OpenAI; the model is configurable via `MODEL`,
  with an automatic fallback to `FALLBACK_MODEL` if the primary provider errors.
- The model never produces final numbers — it writes the query and the prose.
  This keeps answers grounded and avoids hallucinated statistics.
- Structured outputs (routing decision, SQL + chart spec) use tool/JSON-schema
  calling so responses are reliably parseable.

## Conversation
- History is per session and passed to the router and SQL steps for follow-ups.
- A question is treated as standalone unless it explicitly refers back ("those",
  "that", "break it down"), to avoid leaking a prior filter into a new question.

## Charts
- Charts render inline in the chat only when a visual is more useful than text;
  the model picks the type and the axis columns from the query result.
- Limits for readability: pie collapses to top categories, line/area need enough
  points, results are capped before plotting.

## Files & limits
- CSV only; max file size is configurable (`MAX_FILE_SIZE_MB`, default 15).
- Multiple files per session are supported and can be queried together via joins.

## Known limitations
- In-memory only (no persistence); single-process.
- Very large files would need chunked loading / on-disk SQLite / indexing.
- Text-to-SQL can occasionally choose a suboptimal grouping on ambiguous
  questions; the answer remains computed from real data.
