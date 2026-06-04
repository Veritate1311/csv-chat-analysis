"""In-memory session store: profiles + chat history per session."""
import uuid
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

# session_id -> {"datasets": {filename: profile_dict}, "history": [...], ...}
_sessions: dict[str, dict] = {}


def create_session() -> str:
    sid = str(uuid.uuid4())
    _sessions[sid] = {
        "datasets": {},
        "history": [],
        "created_at": datetime.now().isoformat(),
    }
    logger.info(f"Session created: {sid}")
    return sid


def get_session(session_id: str) -> dict | None:
    return _sessions.get(session_id)


def add_dataset(session_id: str, profile: dict) -> None:
    s = _sessions.get(session_id)
    if s is not None:
        s["datasets"][profile["filename"]] = profile


def get_datasets(session_id: str) -> list[dict]:
    s = _sessions.get(session_id)
    return list(s["datasets"].values()) if s else []


def add_message(session_id: str, role: str, content: str) -> None:
    s = _sessions.get(session_id)
    if s is not None:
        s["history"].append({"role": role, "content": content})


def get_history(session_id: str) -> list[dict]:
    s = _sessions.get(session_id)
    return s["history"] if s else []
