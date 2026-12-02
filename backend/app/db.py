"""SQLite connection helpers (standard library only)."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

from .config import SCHEMA_PATH, db_path


def now_iso() -> str:
    """Current UTC time as an ISO 8601 string, e.g. 2026-11-20T18:05:00+00:00."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(path: Path | str | None = None) -> sqlite3.Connection:
    path = db_path() if path is None else path
    if str(path) != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), check_same_thread=False, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    if str(path) != ":memory:":
        # WAL lets the API read while another request writes (two demo windows).
        conn.execute("PRAGMA journal_mode = WAL")
    return conn


SCHEMA_VERSION = 6


def init_db(conn: sqlite3.Connection) -> None:
    """Create missing tables, then upgrade older database files in place."""
    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    migrate(conn)
    conn.commit()


def _columns(conn: sqlite3.Connection, table: str) -> set[str]:
    return {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}


def _table_sql(conn: sqlite3.Connection, table: str) -> str:
    row = conn.execute("SELECT sql FROM sqlite_master WHERE type = 'table' AND name = ?", (table,)).fetchone()
    return row[0] if row else ""


def _schema_create(table: str) -> str:
    """The CREATE TABLE statement for one table, taken from schema.sql."""
    import re

    sql = SCHEMA_PATH.read_text(encoding="utf-8")
    m = re.search(rf"CREATE TABLE IF NOT EXISTS {table} \((.*?)\n\);", sql, re.S)
    if not m:
        raise RuntimeError(f"{table} missing from schema.sql")
    return f"CREATE TABLE {table}__new ({m.group(1)}\n)"


def _rebuild(conn: sqlite3.Connection, table: str) -> None:
    """Recreate a table from schema.sql, keeping its rows (SQLite can't change CHECK constraints in place)."""
    old_cols = _columns(conn, table)
    conn.execute(_schema_create(table))
    keep = [c for c in _columns(conn, f"{table}__new") if c in old_cols]
    cols = ", ".join(keep)
    conn.execute(f"INSERT INTO {table}__new ({cols}) SELECT {cols} FROM {table}")
    conn.execute(f"DROP TABLE {table}")
    conn.execute(f"ALTER TABLE {table}__new RENAME TO {table}")


def migrate(conn: sqlite3.Connection) -> None:
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    if version < 2:
        # v2: real accounts — password hashes, session expiry, contacts linked by e-mail.
        for table, column, decl in (
            ("users", "password_hash", "TEXT"),
            ("sessions", "expires_at", "TEXT"),
            ("contacts", "email", "TEXT"),
        ):
            if column not in _columns(conn, table):
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {decl}")
        conn.execute("DELETE FROM sessions WHERE expires_at IS NULL")  # old password-less sessions
    if version < 3:
        # v3: Walk Together requests get coordinates for matching.
        for column in ("from_lat", "from_lng", "to_lat", "to_lng"):
            if column not in _columns(conn, "walk_requests"):
                conn.execute(f"ALTER TABLE walk_requests ADD COLUMN {column} REAL")
    if version < 4:
        # v4: choose your avatar (custom illustrated face or an uploaded photo).
        if "avatar" not in _columns(conn, "users"):
            conn.execute("ALTER TABLE users ADD COLUMN avatar TEXT")
    if version < 5 and ("'lit'" not in _table_sql(conn, "trips") or "'lost_contact'" not in _table_sql(conn, "alerts")):
        # v5: "lit" (well-lit) route kind, lost-contact alerts, heartbeat + battery on trips.
        conn.commit()
        conn.execute("PRAGMA foreign_keys = OFF")  # other tables point at trips/alerts while they are swapped
        try:
            conn.execute("BEGIN")
            _rebuild(conn, "trips")
            _rebuild(conn, "alerts")
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))  # put back the indexes dropped with the old tables
    if version < 6 and "auto_theme" not in _columns(conn, "preferences"):
        # v6: appearance can follow sunrise / sunset.
        conn.execute("ALTER TABLE preferences ADD COLUMN auto_theme INTEGER NOT NULL DEFAULT 0")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_contacts_email ON contacts(email)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_walk_requests_open ON walk_requests(status, depart_at)")
    conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")


def get_conn() -> Iterator[sqlite3.Connection]:
    """FastAPI dependency: one connection per request."""
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()


def as_dict(row: sqlite3.Row | None, bools: tuple[str, ...] = ()) -> dict | None:
    if row is None:
        return None
    data = dict(row)
    for key in bools:
        if key in data and data[key] is not None:
            data[key] = bool(data[key])
    return data


def as_dicts(rows: list[sqlite3.Row], bools: tuple[str, ...] = ()) -> list[dict]:
    return [as_dict(r, bools) for r in rows]  # type: ignore[misc]
