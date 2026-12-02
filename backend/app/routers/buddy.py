"""Walk Together: post a trip, get matched, invite, chat and walk together."""
from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Response

from .. import buddy, repo
from ..config import DEMO_MODE
from ..db import get_conn
from ..deps import current_user
from ..schemas import InviteIn, MatchStatusIn, MessageIn, ReportIn, WalkRequestIn
from ..seed import refresh_demo_buddy

router = APIRouter(prefix="/api/buddy", tags=["walk together"])


def _guard(fn, *args):
    try:
        return fn(*args)
    except repo.NotFound:
        raise HTTPException(status_code=404, detail="Not found")
    except buddy.NotAllowed as err:
        raise HTTPException(status_code=409, detail=str(err))


@router.get("")
def overview(user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)) -> dict:
    if DEMO_MODE:
        refresh_demo_buddy(conn)
    return buddy.overview(conn, user["id"])


@router.post("/requests", status_code=201)
def create_request(body: WalkRequestIn, user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)) -> dict:
    _guard(buddy.create_request, conn, user["id"], body.origin.model_dump(), body.dest.model_dump(), body.depart_in_min)
    return buddy.overview(conn, user["id"])


@router.delete("/requests/mine", status_code=204)
def cancel_request(user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)) -> Response:
    buddy.cancel_request(conn, user["id"])
    return Response(status_code=204)


@router.post("/invite", status_code=201)
def invite(body: InviteIn, user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)) -> dict:
    return _guard(buddy.invite, conn, user["id"], body.request_id)


@router.get("/matches/{match_id}")
def match(match_id: int, user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)) -> dict:
    return _guard(buddy.match_detail, conn, user["id"], match_id)


@router.post("/matches/{match_id}/accept")
def accept(match_id: int, user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)) -> dict:
    return _guard(buddy.respond_invite, conn, user["id"], match_id, True)


@router.post("/matches/{match_id}/decline")
def decline(match_id: int, user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)) -> dict:
    return _guard(buddy.respond_invite, conn, user["id"], match_id, False)


@router.post("/matches/{match_id}/status")
def status(match_id: int, body: MatchStatusIn, user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)) -> dict:
    return _guard(buddy.set_status, conn, user["id"], match_id, body.status)


@router.post("/matches/{match_id}/messages", status_code=201)
def message(match_id: int, body: MessageIn, user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)) -> dict:
    return _guard(buddy.send_message, conn, user["id"], match_id, body.text)


@router.post("/matches/{match_id}/report")
def report(match_id: int, body: ReportIn, user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)) -> dict:
    return _guard(buddy.report, conn, user["id"], match_id, body.reason)
