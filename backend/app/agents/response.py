"""Response Agent — grounded natural-language answers.

generate_response  : explains the NUMBERS from a computed Pandas result.
explain_from_schema: answers structural / relationship / conceptual questions by
                     reasoning over the dataset profiles (column names, types,
                     stats, and shared columns across files). No invented data.
Both receive conversation history for follow-up continuity.
"""
import json
import logging
from collections import defaultdict
from app.core.llm import call_llm

logger = logging.getLogger(__name__)


def _history_text(history: list[dict], n: int = 6) -> str:
    if not history:
        return "(no prior conversation)"
    return "\n".join(f"{m['role']}: {m['content'][:200]}" for m in history[-n:])


def generate_response(question: str, result: dict, history: list[dict],
                      has_chart: bool = False) -> str:
    rows = result.get("rows", [])
    if not rows:
        return "The data does not contain enough information to answer that."

    if has_chart:
        system = (
            "You are a data analyst. A chart accompanies your answer and already "
            "shows all the numbers. Your text must: (1) give the direct answer in "
            "one sentence, (2) highlight 1-2 key insights (the largest value, the "
            "trend direction, the biggest category), (3) optionally end with one "
            "useful observation. Do NOT list every number — the chart shows them. "
            "Use ONLY the provided data, never invent values. Under 4 sentences."
        )
    else:
        system = (
            "You are a data analyst. Answer the question using ONLY the computed "
            "results provided. Cite the actual numbers. Do NOT invent values. "
            "Keep it to 2-4 sentences. Use the conversation history for context."
        )
    prompt = (
        f"Conversation:\n{_history_text(history)}\n\n"
        f"Question: {question}\n\n"
        f"Computed results (operation={result.get('operation')}, "
        f"file={result.get('file')}):\n{json.dumps(rows[:15], default=str)}"
    )
    try:
        return call_llm(prompt, system, temperature=0.3, max_tokens=450)
    except Exception as e:  # noqa: BLE001
        logger.error(f"Response error: {e}")
        return f"Could not generate an answer ({e})."


def _shared_columns(profiles: list[dict]) -> dict[str, list[str]]:
    """Find columns that appear in more than one file (likely join keys)."""
    col_to_files = defaultdict(list)
    for p in profiles:
        for c in p["columns"]:
            col_to_files[c["name"]].append(p["filename"])
    return {col: files for col, files in col_to_files.items() if len(files) > 1}


def explain_from_schema(question: str, profiles: list[dict], history: list[dict]) -> str:
    """Answer schema/relationship/conceptual questions from metadata only."""
    schema = [
        {
            "filename": p["filename"],
            "rows": p["rows"],
            "columns": [
                {"name": c["name"], "type": c["type"],
                 "unique": c["stats"].get("unique"),
                 "top": list((c["stats"].get("top_values") or {}).keys())[:3]}
                for c in p["columns"]
            ],
        }
        for p in profiles
    ]
    shared = _shared_columns(profiles)

    system = (
        "You are a senior data analyst. Answer the user's question by reasoning "
        "over the provided dataset SCHEMAS (file names, columns, types, sample "
        "values) and the list of columns shared across files. "
        "For relationship questions, explain which files relate and via which "
        "shared key column(s). For 'what is this' questions, describe the data. "
        "Be specific and reference real column/file names. Do NOT invent columns "
        "or fabricate exact statistics you weren't given. If the question needs a "
        "calculation you can't do from schema alone, say what column/operation "
        "would answer it. 3-6 sentences."
    )
    prompt = (
        f"Conversation:\n{_history_text(history)}\n\n"
        f"Dataset schemas:\n{json.dumps(schema, indent=2)}\n\n"
        f"Columns shared across files (potential join keys):\n"
        f"{json.dumps(shared, indent=2) if shared else '(none found)'}\n\n"
        f"Question: {question}"
    )
    try:
        return call_llm(prompt, system, temperature=0.4, max_tokens=600)
    except Exception as e:  # noqa: BLE001
        logger.error(f"Explain error: {e}")
        return f"Could not generate an explanation ({e})."
