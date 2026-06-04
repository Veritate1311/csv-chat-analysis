"""FastAPI app — all routes.

Upload pipeline per file:
  ingest -> clean -> profile+classify+stats -> generate_summary (LLM)
  -> register table in in-memory SQLite
Chat pipeline:
  route_question -> explain (schema reasoning) | clarify
                 -> compute: text->SQL (LLM) -> run read-only SELECT (SQLite)
                    -> SQL->text answer (LLM) + optional inline chart
"""
import logging
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.config import CORS_ORIGINS, MAX_FILE_SIZE_MB
from app.models import ChatRequest, ChatResponse
from app.core import session, csv_store, sqldb
from app.agents import ingestion, understanding, response, sql_agent

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(name)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger(__name__)


def _json_safe(obj):
    """Recursively replace NaN/inf floats with None so responses serialize."""
    import math
    if isinstance(obj, float):
        return None if (math.isnan(obj) or math.isinf(obj)) else obj
    if isinstance(obj, dict):
        return {k: _json_safe(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_json_safe(v) for v in obj]
    return obj


app = FastAPI(title="CSV Chat Analysis API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    # allow any localhost port in dev (3000, 3001, ...) so CORS never blocks
    allow_origin_regex=r"http://localhost:\d+",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/sessions")
async def create_session():
    return {"session_id": session.create_session()}


@app.post("/sessions/{session_id}/upload")
async def upload(session_id: str, files: list[UploadFile] = File(...)):
    if session.get_session(session_id) is None:
        raise HTTPException(404, "Session not found")

    datasets = []
    for f in files:
        content = await f.read()
        size_mb = len(content) / (1024 * 1024)
        if size_mb > MAX_FILE_SIZE_MB:
            raise HTTPException(400, f"{f.filename} exceeds {MAX_FILE_SIZE_MB}MB")

        try:
            fname, df = ingestion.ingest_csv(content, f.filename)
            df, cleaning = ingestion.clean_dataframe(df)  # clean before analysis
        except Exception as e:  # noqa: BLE001
            raise HTTPException(400, f"{f.filename}: {e}")

        csv_store.store(session_id, fname, df)
        sqldb.register(session_id, fname, df)  # make it queryable via SQL

        profile = ingestion.profile_dataset(fname, df)
        profile["cleaning"] = cleaning
        profile["summary"] = understanding.generate_summary(profile)

        profile = _json_safe(profile)
        session.add_dataset(session_id, profile)
        datasets.append(profile)

    logger.info(f"Uploaded {len(datasets)} file(s) to {session_id}")
    return {"datasets": datasets}


@app.get("/sessions/{session_id}/datasets")
async def get_datasets(session_id: str):
    if session.get_session(session_id) is None:
        raise HTTPException(404, "Session not found")
    return {"datasets": session.get_datasets(session_id)}


@app.post("/sessions/{session_id}/chat", response_model=ChatResponse)
async def chat(session_id: str, req: ChatRequest):
    if session.get_session(session_id) is None:
        raise HTTPException(404, "Session not found")

    profiles = session.get_datasets(session_id)
    if not profiles:
        return ChatResponse(answer="Please upload a CSV first.", answer_type="error")

    logger.info(f"[CHAT] {req.question[:80]}")
    history = session.get_history(session_id)

    # always record the user's turn so history is complete for follow-ups
    session.add_message(session_id, "user", req.question)

    # 1) route the question (compute / explain / clarify) with full context
    route = understanding.route_question(req.question, profiles, history, req.file)
    action = route.get("action", "explain")

    # 2a) clarify
    if action == "clarify":
        msg = route.get("clarification") or "Could you give me a bit more detail?"
        session.add_message(session_id, "assistant", msg)
        return ChatResponse(answer=msg, answer_type="clarification")

    # 2b) explain — reason over schemas/relationships (no Pandas)
    if action == "explain":
        answer = response.explain_from_schema(req.question, profiles, history)
        session.add_message(session_id, "assistant", answer)
        return ChatResponse(answer=answer, answer_type="text")

    # 2c) compute — text -> SQL -> rows -> text answer (+ optional chart)
    schemas = sqldb.schemas(session_id)
    try:
        plan = sql_agent.generate_sql(req.question, schemas, history)
    except Exception as e:  # noqa: BLE001
        logger.error(f"[SQL-GEN] {e}")
        answer = response.explain_from_schema(req.question, profiles, history)
        session.add_message(session_id, "assistant", answer)
        return ChatResponse(answer=answer, answer_type="text")

    sql = plan.get("sql", "")
    rows = None
    try:
        rows = sqldb.run_select(session_id, sql)
    except Exception as e:  # noqa: BLE001
        logger.warning(f"[SQL-RUN] {e} -> repairing")
        try:
            plan = sql_agent.repair_sql(req.question, schemas, sql, str(e))
            rows = sqldb.run_select(session_id, plan.get("sql", sql))
        except Exception as e2:  # noqa: BLE001
            logger.error(f"[SQL-RUN] repair failed: {e2} -> explain")
            answer = response.explain_from_schema(req.question, profiles, history)
            session.add_message(session_id, "assistant", answer)
            return ChatResponse(answer=answer, answer_type="text")

    # optional chart from the result (never fatal)
    chart = None
    if plan.get("needs_chart") and plan.get("chart_type", "none") != "none":
        try:
            chart = sql_agent.chart_from_rows(rows, plan)
            if chart:
                logger.info(f"[CHART] {chart['kind']} '{chart.get('title')}'")
        except Exception as e:  # noqa: BLE001
            logger.warning(f"[CHART] {e}")
            chart = None

    answer = sql_agent.nl_answer(req.question, rows, history, has_chart=bool(chart))
    session.add_message(session_id, "assistant", answer)

    return ChatResponse(
        answer=answer,
        answer_type="chart" if chart else "text",
        chart=chart,
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
