"""In-memory SQLite per session for text-to-SQL querying.

Each uploaded CSV becomes a table (df.to_sql). Claude generates read-only
SELECTs which we execute here. Defense in depth:
  - is_safe_select(): only a single SELECT/WITH statement, no write keywords
  - a SQLite authorizer that DENIES every write action at the engine level
  - an enforced LIMIT
SQLite is part of the Python standard library — no external DB/server needed.
"""
import re
import sqlite3
import logging
import pandas as pd

logger = logging.getLogger(__name__)

_conns: dict[str, sqlite3.Connection] = {}
_tables: dict[str, dict[str, str]] = {}  # session -> {table_name: filename}

_WRITE_RE = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|REPLACE|ATTACH|DETACH|"
    r"PRAGMA|TRUNCATE|GRANT|VACUUM|REINDEX)\b",
    re.IGNORECASE,
)

# engine-level deny list (only actions that mutate or attach)
_DENY = {
    getattr(sqlite3, n)
    for n in (
        "SQLITE_INSERT", "SQLITE_UPDATE", "SQLITE_DELETE",
        "SQLITE_CREATE_TABLE", "SQLITE_CREATE_TEMP_TABLE", "SQLITE_CREATE_INDEX",
        "SQLITE_CREATE_VIEW", "SQLITE_CREATE_TRIGGER",
        "SQLITE_DROP_TABLE", "SQLITE_DROP_TEMP_TABLE", "SQLITE_DROP_INDEX",
        "SQLITE_DROP_VIEW", "SQLITE_DROP_TRIGGER",
        "SQLITE_ALTER_TABLE", "SQLITE_ATTACH", "SQLITE_DETACH",
    )
    if hasattr(sqlite3, n)
}


def _safe_table(name: str) -> str:
    base = re.sub(r"\.csv$", "", name, flags=re.IGNORECASE)
    base = re.sub(r"[^0-9a-zA-Z_]", "_", base).lower().strip("_")
    if not base:
        base = "t"
    if base[0].isdigit():
        base = "t_" + base
    return base


def _conn(session_id: str) -> sqlite3.Connection:
    c = _conns.get(session_id)
    if c is None:
        c = sqlite3.connect(":memory:", check_same_thread=False)
        _conns[session_id] = c
        _tables[session_id] = {}
    return c


def register(session_id: str, filename: str, df: pd.DataFrame) -> str:
    """Load a DataFrame into the session's SQLite DB as a table."""
    conn = _conn(session_id)
    existing = _tables[session_id]
    tname = _safe_table(filename)
    base, i = tname, 2
    while tname in existing and existing[tname] != filename:
        tname = f"{base}_{i}"
        i += 1
    df.to_sql(tname, conn, if_exists="replace", index=False)
    existing[tname] = filename
    logger.info(f"SQL table '{tname}' <- {filename} ({len(df)} rows)")
    return tname


def schemas(session_id: str) -> list[dict]:
    """Return [{table, filename, columns:[(name,type), ...]}] for the session."""
    conn = _conn(session_id)
    out = []
    for tname, fname in _tables.get(session_id, {}).items():
        cur = conn.execute(f"PRAGMA table_info('{tname}')")
        cols = [(r[1], r[2] or "TEXT") for r in cur.fetchall()]
        out.append({"table": tname, "filename": fname, "columns": cols})
    return out


def is_safe_select(sql: str) -> bool:
    s = (sql or "").strip().rstrip(";").strip()
    if not s or ";" in s:               # single statement only
        return False
    if not re.match(r"^(SELECT|WITH)\b", s, re.IGNORECASE):
        return False
    if _WRITE_RE.search(s):
        return False
    return True


def run_select(session_id: str, sql: str, limit: int = 1000) -> list[dict]:
    """Validate + execute a read-only SELECT, returning list-of-dict rows."""
    if not is_safe_select(sql):
        raise ValueError("Only a single read-only SELECT statement is allowed")

    s = sql.strip().rstrip(";")
    if not re.search(r"\bLIMIT\b", s, re.IGNORECASE):
        s = f"{s} LIMIT {limit}"

    conn = _conn(session_id)
    conn.set_authorizer(lambda action, *a: sqlite3.SQLITE_DENY if action in _DENY else sqlite3.SQLITE_OK)
    try:
        cur = conn.execute(s)
        cols = [d[0] for d in cur.description] if cur.description else []
        return [dict(zip(cols, row)) for row in cur.fetchall()]
    finally:
        conn.set_authorizer(None)


def cleanup_session(session_id: str) -> None:
    c = _conns.pop(session_id, None)
    if c is not None:
        c.close()
    _tables.pop(session_id, None)
