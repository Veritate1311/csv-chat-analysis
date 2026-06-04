# Evaluation Strategy

This describes how the system would be evaluated. No evaluation code is included,
as per the assignment.

## 1. Accuracy of AI-generated insights

The design separates *computation* from *explanation*: numbers come from SQLite,
and the model only writes the query and the wording. That makes accuracy testable
at two layers.

**a. Query correctness (the important layer).**
- Build a golden set of question -> expected-result pairs over fixed sample CSVs
  (e.g. "orders over 500" -> 4). Run each question, execute the generated SQL, and
  compare the returned rows to the expected values. This directly measures whether
  the text-to-SQL step is right.
- Compare generated-SQL results against an independent Pandas implementation of
  the same question (a second source of truth) and assert equality.
- Track an execution-success rate (did the SQL run?) and a correctness rate (did
  it return the expected numbers?), separately, since the auto-repair step affects
  the first.

**b. Explanation faithfulness.**
- Check that every number in the natural-language answer appears in the query
  result (no fabricated figures) — a simple numeric-overlap check.
- Use an LLM-as-judge rubric (faithful to data? answers the question? no
  hallucinated columns?) on a sample, with spot human review.

**c. Routing and charts.**
- Labelled set of questions -> expected action (compute / explain / clarify) to
  measure router accuracy.
- For chart questions, assert the chosen `chart_type` and that `x_key`/`y_key`
  are real result columns of the right kind (category vs numeric).

## 2. Performance on large datasets

- Load CSVs of increasing size (10k, 100k, 1M rows; tens of columns) and measure:
  upload+clean+profile time, query latency, and memory.
- Because queries run in SQLite, add indexes on common join/filter keys and
  compare latency; verify the enforced `LIMIT` keeps payloads small.
- Measure end-to-end chat latency split by stage (route, SQL-gen, execute,
  answer) to find the bottleneck (LLM calls dominate; SQLite is fast).
- Stress concurrency with parallel sessions to confirm per-session isolation and
  stable memory; identify when on-disk SQLite or chunked loading is needed.

## 3. Edge cases and robustness

- **Malformed input:** empty file, header-only, mixed encodings, ragged rows,
  duplicate column names, huge/blank cells.
- **Dirty data:** missing values, whitespace, mixed types in a column, outliers,
  duplicate rows — verify the cleaning step and that missing values are not
  silently imputed in a way that distorts aggregates.
- **Ambiguous / adversarial questions:** vague ("tell me stuff") -> clarify;
  off-topic -> handled gracefully; questions about non-existent columns -> no
  crash, helpful message.
- **SQL safety:** attempts to make the model emit writes/DDL must be rejected by
  the SELECT-only validator and the SQLite authorizer; confirm a `LIMIT` is always
  applied and that a failing query is repaired once or degrades gracefully.
- **Multi-file & multi-turn:** cross-file joins return correct results; follow-ups
  ("now by month", "those only") resolve from history without leaking a previous
  filter into an unrelated question.
- **Provider failure:** if the primary LLM errors, the OpenAI fallback answers.

## 4. Suggested metrics to track
- Query execution-success rate and answer-correctness rate (vs golden set).
- Routing accuracy and chart-field validity rate.
- Hallucinated-number rate (should be ~0 by construction).
- p50/p95 latency per stage; max dataset size within a memory budget.
