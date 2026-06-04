"""Text-to-SQL agent.

generate_sql : question + table schemas + history -> {sql, chart decision}
repair_sql   : one-shot fix when the generated SQL errors
nl_answer    : turn the result ROWS into a plain-English answer (never shows SQL)
chart_from_rows : map the SQL result columns to a chart spec
"""
import json
import logging
from app.core.llm import call_llm

logger = logging.getLogger(__name__)

SQL_SCHEMA = {
    "type": "object",
    "properties": {
        "sql": {"type": "string"},
        "needs_chart": {"type": "boolean"},
        "chart_type": {
            "type": "string",
            "enum": ["bar", "line", "area", "pie", "scatter", "histogram", "box", "none"],
        },
        "x_key": {"type": "string"},
        "y_key": {"type": "string"},
        "chart_title": {"type": "string"},
    },
    "required": ["sql"],
}


def _schema_text(schemas: list[dict]) -> str:
    lines = []
    for t in schemas:
        cols = ", ".join(f"{c} {ty}" for c, ty in t["columns"])
        lines.append(f"TABLE {t['table']} ({cols})")
    return "\n".join(lines)


def _history_text(history: list[dict], n: int = 6) -> str:
    if not history:
        return "(no prior conversation)"
    return "\n".join(f"{m['role']}: {m['content'][:200]}" for m in history[-n:])


_SQL_SYSTEM = (
    "You are an expert data analyst that writes SQLite SQL to answer questions "
    "about uploaded CSV files (each CSV is a table).\n"
    "RULES:\n"
    "- Use ONLY the tables and columns provided. Exact names. Never invent names.\n"
    "- Write ONE read-only SELECT (a CTE via WITH is fine). No INSERT/UPDATE/DELETE/"
    "DDL, no semicolons, no comments.\n"
    "- Always give aggregates clear aliases, e.g. COUNT(*) AS order_count, "
    "SUM(total_price) AS total_revenue, AVG(amount) AS avg_amount.\n"
    "- Conditions/thresholds: use WHERE (e.g. WHERE total_price > 500). "
    "Counting: SELECT COUNT(*) AS count FROM t WHERE ...\n"
    "- Time grouping (SQLite): week -> strftime('%Y-%W', date_col), month -> "
    "strftime('%Y-%m', date_col), day -> date(date_col). GROUP BY the same expr "
    "and alias it (AS period).\n"
    "- Joins across files: join on shared key columns (e.g. order_id, customer_id).\n"
    "- Rankings/top-N: ORDER BY ... DESC LIMIT N.\n"
    "- HISTORY: treat each question as STANDALONE over the FULL data UNLESS it "
    "explicitly refers back with words like 'those', 'that', 'them', 'the same', "
    "'break it down'. Only then carry the previous turn's filters. NEVER re-apply "
    "an earlier WHERE filter to a new question that does not reference it.\n"
    "  Example: after 'how many orders over 500?', the next question 'orders by "
    "month' is a NEW question about ALL orders — it must NOT keep the >500 filter, "
    "because it does not say 'those'. Use SELECT ... FROM orders GROUP BY month "
    "with NO WHERE clause.\n\n"
    "CHART DECISION: also decide if a chart helps. Set needs_chart and, if true, "
    "chart_type plus x_key and y_key, which MUST be exact output column aliases "
    "from your SELECT.\n"
    "- counts/sums/avg by a category  -> bar  (x=category alias, y=numeric alias)\n"
    "- a numeric over time            -> line (x=period alias, y=numeric alias)\n"
    "- cumulative volume over time    -> area\n"
    "- share/proportion (<=8 groups)  -> pie  (x=category, y=numeric)\n"
    "- relationship of two numerics   -> scatter (x,y numeric)\n"
    "- distribution of one numeric    -> histogram (x=that numeric column)\n"
    "- spread/outliers of a numeric   -> box (y=that numeric column)\n"
    "Set needs_chart=false (chart_type='none') for a single scalar answer, yes/no, "
    "or schema questions. Write a specific chart_title.\n"
    "VISUALIZE REQUESTS: if the user asks to 'visualize', 'chart', 'graph', 'plot', "
    "'show it visually', or 'represent it' (often about the previous answer), you "
    "MUST set needs_chart=true and write a query that RETURNS chartable rows. If the "
    "thing to visualize is a single count behind a condition, return the breakdown "
    "instead, e.g. for 'orders over 500': "
    "SELECT CASE WHEN total_price > 500 THEN 'Over 500' ELSE '500 or less' END AS "
    "bucket, COUNT(*) AS count FROM orders GROUP BY bucket -- then bar or pie with "
    "x_key=bucket, y_key=count. Never return a single-row result for a chart.\n"
    "Return your answer via the tool only."
)


def generate_sql(question: str, schemas: list[dict], history: list[dict]) -> dict:
    prompt = (
        f"Tables:\n{_schema_text(schemas)}\n\n"
        f"Conversation so far:\n{_history_text(history)}\n\n"
        f"Question: {question}\n\n"
        "Write the SQLite SELECT that answers it and decide the chart."
    )
    out = json.loads(call_llm(prompt, _SQL_SYSTEM, tool_schema=SQL_SCHEMA, temperature=0))
    logger.info(f"SQL: {out.get('sql', '')[:160]}")
    return out


def repair_sql(question: str, schemas: list[dict], bad_sql: str, error: str) -> dict:
    prompt = (
        f"Tables:\n{_schema_text(schemas)}\n\n"
        f"This SQLite query failed:\n{bad_sql}\n\nError: {error}\n\n"
        f"Question: {question}\n\nReturn a corrected single read-only SELECT."
    )
    out = json.loads(call_llm(prompt, _SQL_SYSTEM, tool_schema=SQL_SCHEMA, temperature=0))
    logger.info(f"SQL (repaired): {out.get('sql', '')[:160]}")
    return out


def nl_answer(question: str, rows: list[dict], history: list[dict], has_chart: bool) -> str:
    if not rows:
        return "The data doesn't contain anything matching that question."
    system = (
        "You are a data analyst. Answer the user's question in plain English using "
        "ONLY the query results provided. NEVER mention SQL, queries, tables, or "
        "databases — just answer naturally. Cite the actual numbers. Do not invent "
        "values. NEVER say you cannot create charts/visualizations or that you are "
        "unable to do something — just answer with the data. "
        + (
            "A chart is shown alongside your answer with the full breakdown, so give "
            "the headline answer plus 1-2 key insights in under 4 sentences — do not "
            "list every row."
            if has_chart
            else "Answer directly and specifically in 1-4 sentences."
        )
    )
    prompt = (
        f"Conversation:\n{_history_text(history)}\n\n"
        f"Question: {question}\n\n"
        f"Results:\n{json.dumps(rows[:30], default=str)}"
    )
    try:
        return call_llm(prompt, system, temperature=0.3, max_tokens=450)
    except Exception as e:  # noqa: BLE001
        logger.error(f"nl_answer error: {e}")
        return f"Could not generate an answer ({e})."


def _num(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    if f != f or f in (float("inf"), float("-inf")):  # NaN / inf -> not JSON-safe
        return None
    return round(f, 2)


def chart_from_rows(rows: list[dict], cfg: dict) -> dict | None:
    """Map SQL result rows to a chart spec, or None if not chartable."""
    ctype = cfg.get("chart_type", "none")
    if not rows or ctype in (None, "none"):
        return None
    keys = list(rows[0].keys())
    if not keys:
        return None

    title = cfg.get("chart_title") or "Chart"
    xk = cfg.get("x_key") if cfg.get("x_key") in keys else keys[0]
    yk = cfg.get("y_key") if cfg.get("y_key") in keys else \
        next((k for k in keys if k != xk and _num(rows[0][k]) is not None), None)

    data = rows if ctype == "histogram" else rows[:60]

    if ctype == "histogram":
        col = xk or yk
        xs = [_num(r[col]) for r in data if _num(r[col]) is not None]
        return {"kind": "histogram", "title": title, "x": xs, "x_label": col} if xs else None

    if ctype == "box":
        col = yk or xk
        ys = [_num(r[col]) for r in data if _num(r[col]) is not None]
        return {"kind": "box", "title": title, "y": ys, "y_label": col} if ys else None

    if not xk or not yk:
        return None

    if ctype == "pie":
        return {"kind": "pie", "title": title,
                "labels": [str(r[xk]) for r in data],
                "values": [_num(r[yk]) or 0 for r in data]}

    if ctype == "scatter":
        return {"kind": "scatter", "title": title,
                "x": [_num(r[xk]) for r in data], "y": [_num(r[yk]) for r in data],
                "x_label": xk, "y_label": yk}

    kind = ctype if ctype in ("bar", "line", "area") else "bar"
    return {"kind": kind, "title": title,
            "x": [str(r[xk]) for r in data], "y": [_num(r[yk]) or 0 for r in data],
            "x_label": xk, "y_label": yk}
