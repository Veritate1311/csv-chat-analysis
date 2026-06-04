"""In-memory CSV storage keyed by (session_id, filename)."""
import logging
import pandas as pd

logger = logging.getLogger(__name__)

_store: dict[tuple[str, str], pd.DataFrame] = {}


def store(session_id: str, filename: str, df: pd.DataFrame) -> None:
    _store[(session_id, filename)] = df
    logger.info(f"Stored {filename}: {df.shape[0]} rows x {df.shape[1]} cols")


def get(session_id: str, filename: str) -> pd.DataFrame | None:
    return _store.get((session_id, filename))


def get_all(session_id: str) -> dict[str, pd.DataFrame]:
    return {f: d for (s, f), d in _store.items() if s == session_id}


def list_files(session_id: str) -> list[str]:
    return [f for (s, f) in _store.keys() if s == session_id]


def cleanup_session(session_id: str) -> None:
    for key in [k for k in _store if k[0] == session_id]:
        del _store[key]
