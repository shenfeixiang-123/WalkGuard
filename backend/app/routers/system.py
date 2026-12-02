"""Health check and demo controls."""
from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends

from ..config import APP_VERSION, db_path
from ..db import get_conn
from ..seed import reset

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health")
def health(conn: sqlite3.Connection = Depends(get_conn)) -> dict:
    users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    return {"status": "ok", "version": APP_VERSION, "database": db_path().name, "users": users}


@router.post("/demo/reset")
def demo_reset(conn: sqlite3.Connection = Depends(get_conn)) -> dict:
    """Wipe everything and restore the demo accounts (useful before a presentation)."""
    reset(conn)
    return {"ok": True}
