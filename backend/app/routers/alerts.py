"""SOS, alerts and the trusted contact's watch view."""
from __future__ import annotations

import sqlite3
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException

from .. import repo, safety
from ..db import get_conn
from ..deps import current_user
from ..config import DEMO_MODE
from ..schemas import AlertResponseIn, SosIn
from ..seed import demo_walker_tick

router = APIRouter(prefix="/api", tags=["safety"])


def _guard(fn, *args):
    try:
        return fn(*args)
    except repo.NotFound:
        raise HTTPException(status_code=404, detail="Not found")
    except repo.Forbidden:
        raise HTTPException(status_code=403, detail="Not allowed")


@router.post("/sos", status_code=201)
def sos(body: SosIn, user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)) -> dict:
    return safety.sos(conn, user["id"], body.lat, body.lng, body.call_999)


@router.get("/alerts/mine")
def my_alert(user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)) -> Optional[dict]:
    safety.escalate_overdue(conn)
    return safety.my_alert(conn, user["id"])


@router.post("/alerts/{alert_id}/resolve")
def resolve(alert_id: int, user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)) -> dict:
    return _guard(safety.resolve_alert, conn, user["id"], alert_id)


@router.get("/alerts/incoming")
def incoming(user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)) -> list[dict]:
    safety.escalate_overdue(conn)
    return safety.incoming_alerts(conn, user["id"])


@router.get("/alerts/notices")
def notices(user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)) -> list[dict]:
    """Non-emergency notices for contacts, e.g. "Emily's phone is on 12 %"."""
    return safety.battery_notices(conn, user["id"])


@router.post("/alerts/{alert_id}/respond")
def respond(
    alert_id: int, body: AlertResponseIn, user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)
) -> dict:
    return _guard(safety.respond_alert, conn, user["id"], alert_id, body.action)


@router.get("/watch/{person_id}")
def watch(person_id: int, user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)) -> dict:
    safety.escalate_overdue(conn)
    if DEMO_MODE:
        demo_walker_tick(conn)
    try:
        return safety.watch(conn, user["id"], person_id)
    except repo.Forbidden:
        raise HTTPException(status_code=404, detail="Not found")  # don't reveal who uses WalkGuard
