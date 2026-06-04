"""Query Understanding Agent.

route_question: classify a question into one action:
  - compute  : needs a calculation on the data -> handled by the SQL agent
  - explain  : structure / relationship / meaning question -> answered from schema
  - clarify  : too vague -> ask a clarifying question
generate_summary: a short, grounded dataset brief from the computed profile.
Conversation history is passed in so follow-ups resolve correctly.
"""
import json
import logging
from app.core.llm import call_llm

logger = logging.getLogger(__name__)

ROUTER_SCHEMA = {
    "type": "object",
    "properties": {
        "action": {"type": "string", "enum": ["compute", "explain", "clarify"]},
        "clarification": {"type": "string"},
        "reason": {"type": "string"},
    },
    "required": ["action", "reason"],
}


def _schema_text(profiles: list[dict]) -> str:
    lines = []
    for p in profiles:
        cols = ", ".join(f"{c['name']}({c['type']})" for c in p["columns"])
        lines.append(f"- {p['filename']} [{p['rows']} rows]: {cols}")
    return "\n".join(lines)


def _history_text(history: list[dict], n: int = 6) -> str:
    if not history:
        return "(no prior conversation)"
    return "\n".join(f"{m['role']}: {m['content'][:200]}" for m in history[-n:])


def route_question(question: str, profiles: list[dict], history: list[dict],
                   active_file: str | None) -> dict:
    system = (
        "Classify a question about uploaded CSV files into exactly ONE action:\n"
        "- compute: it needs a calculation on the data — counts, totals, averages, "
        "min/max, filters/thresholds (more/less than), comparisons, rankings/top-N, "
        "trends over time, distributions, correlations, or anything about the data "
        "VALUES. The system will run the query and build any chart.\n"
        "- explain: it is about structure or meaning — 'are these files related?', "
        "'what does this dataset contain?', 'which file has X?', 'what does column Y "
        "mean?', 'how could I join these?'. Answered by reasoning over the schema.\n"
        "- clarify: too vague to act on — return a short 'clarification' question.\n\n"
        "Rules: ANY question about data values (how many, total, average, more than, "
        "top, by category, over time, visualize it) is compute — never tell the user "
        "to compute it themselves. Use the conversation history to resolve follow-ups "
        "like 'break it down', 'those', or 'now graph it' and treat them as compute. "
        "Always include a brief reason."
    )
    prompt = (
        f"Uploaded files and columns:\n{_schema_text(profiles)}\n\n"
        f"Active file (currently viewed): {active_file or 'none'}\n\n"
        f"Conversation so far:\n{_history_text(history)}\n\n"
        f"New question: {question}"
    )
    try:
        route = json.loads(call_llm(prompt, system, tool_schema=ROUTER_SCHEMA, temperature=0))
        logger.info(f"Route: {route.get('action')} — {route.get('reason', '')[:60]}")
        return route
    except Exception as e:  # noqa: BLE001
        logger.error(f"Router error: {e}")
        return {"action": "compute", "reason": f"router fallback: {e}"}


def generate_summary(profile: dict) -> str:
    system = (
        "You are a data analyst. Using ONLY the provided computed profile "
        "(column names, types, and statistics), write 2-4 sentences describing "
        "what this dataset is about and what it appears to show. "
        "Do NOT invent columns or numbers. Be concise and specific."
    )
    slim = {
        "filename": profile["filename"],
        "rows": profile["rows"],
        "columns": [
            {"name": c["name"], "type": c["type"], "stats": c["stats"]}
            for c in profile["columns"]
        ],
    }
    try:
        return call_llm(json.dumps(slim), system, temperature=0.4, max_tokens=400)
    except Exception as e:  # noqa: BLE001
        logger.error(f"Summary error: {e}")
        return "Summary unavailable."
