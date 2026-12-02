"""Location sharing: who can see me / shared with me."""
from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends

from .. import repo
from ..config import DEMO_MODE
from ..db import get_conn
from ..deps import current_user
from ..seed import demo_walker_tick

router = APIRouter(prefix="/api/sharing", tags=["sharing"])


@router.get("/outgoing")
def outgoing(user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)) -> dict:
    return repo.sharing_outgoing(conn, user["id"])


@router.get("/incoming")
def incoming(user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)) -> list[dict]:
    if DEMO_MODE:
        demo_walker_tick(conn)  # keep the demo friend's live trip moving
    return repo.sharing_incoming(conn, user["id"])


@router.post("/stop-all")
def stop_all(user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)) -> dict:
    return repo.stop_all_sharing(conn, user["id"])
