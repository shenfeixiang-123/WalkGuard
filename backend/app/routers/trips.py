"""Trips: history, Companion Mode (start → live locations → end) and route feedback."""
from __future__ import annotations

import sqlite3
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException

from .. import repo, safety
from ..db import get_conn
from ..deps import current_user
from ..schemas import CheckResponseIn, DemoCheckIn, FeedbackIn, HeartbeatIn, LocationIn, TripEndIn, TripStartIn

router = APIRouter(prefix="/api/trips", tags=["trips"])


def _guard(fn, *args):
    try:
        return fn(*args)
    except repo.NotFound:
        raise HTTPException(status_code=404, detail="Trip not found")
    except repo.Forbidden:
        raise HTTPException(status_code=403, detail="Not allowed for this trip")


def _with_safety(conn: sqlite3.Connection, trip: dict | None, user_id: int) -> dict | None:
    """The walker's own trip plus any open safety check and active alert."""
    if trip is None:
        return None
    safety.escalate_overdue(conn)
    trip["check"] = safety.open_check(conn, trip["id"])
    trip["alert"] = safety.my_alert(conn, user_id)
    return trip


@router.get("")
def list_trips(user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)) -> list[dict]:
    return repo.list_trips(conn, user["id"])


@router.get("/active")
def active_trip(user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)) -> Optional[dict]:
    trip = repo.active_trip(conn, user["id"])
    return _with_safety(conn, repo.get_trip(conn, trip["id"]) if trip else None, user["id"])


@router.post("", status_code=201)
def start_trip(body: TripStartIn, user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)) -> dict:
    return repo.start_trip(conn, user["id"], body.model_dump())


@router.get("/{trip_id}")
def get_trip(trip_id: int, user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)) -> dict:
    trip = repo.get_trip(conn, trip_id)
    if trip is None or not repo.can_view_trip(conn, user["id"], trip):
        raise HTTPException(status_code=404, detail="Trip not found")  # don't reveal other people's trips
    return _with_safety(conn, trip, user["id"]) if trip["user_id"] == user["id"] else trip


@router.post("/{trip_id}/locations")
def add_location(
    trip_id: int, body: LocationIn, user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)
) -> dict:
    fix = body.model_dump()
    trip = _guard(repo.add_location, conn, user["id"], trip_id, fix)
    low = safety.note_phone(conn, trip, body.battery_level, body.battery_charging)
    safety.check_location(conn, trip, fix)
    result = _with_safety(conn, repo.get_trip(conn, trip_id), user["id"]) or trip
    result["eta"] = trip["eta"]
    result["low_battery_notified"] = low
    return result


@router.post("/{trip_id}/heartbeat")
def heartbeat(
    trip_id: int, body: HeartbeatIn, user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)
) -> dict:
    """"Still here" from the walker's phone (any page, every ~15 s), with the battery level if the browser knows it."""
    trip = _guard(repo._own_trip, conn, user["id"], trip_id)
    if trip["status"] != "active":
        return {"active": False, "low_battery_notified": False}
    low = safety.note_phone(conn, trip, body.battery_level, body.battery_charging)
    return {"active": True, "low_battery_notified": low}


@router.post("/{trip_id}/end")
def end_trip(trip_id: int, body: TripEndIn, user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)) -> dict:
    trip = _guard(repo.end_trip, conn, user["id"], trip_id, body.status)
    safety.close_open_checks(conn, trip_id)
    return _with_safety(conn, trip, user["id"])


@router.post("/{trip_id}/feedback")
def feedback(trip_id: int, body: FeedbackIn, user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)) -> dict:
    return _guard(repo.save_feedback, conn, user["id"], trip_id, body.rating, list(body.issues))


@router.post("/{trip_id}/checks/{check_id}")
def answer_check(
    trip_id: int, check_id: int, body: CheckResponseIn,
    user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn),
) -> dict:
    _guard(safety.respond_check, conn, user["id"], check_id, body.response)
    return _with_safety(conn, repo.get_trip(conn, trip_id), user["id"])  # type: ignore[return-value]


@router.post("/{trip_id}/demo-check")
def demo_check(
    trip_id: int, body: DemoCheckIn, user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)
) -> dict:
    """Demo button: open a safety check now instead of waiting for a real anomaly."""
    trip = _guard(repo._own_trip, conn, user["id"], trip_id)
    if trip["status"] != "active":
        raise HTTPException(status_code=409, detail="Trip is not active")
    safety.create_check(conn, trip, body.trigger)
    return _with_safety(conn, repo.get_trip(conn, trip_id), user["id"])  # type: ignore[return-value]


@router.post("/{trip_id}/demo-lost")
def demo_lost(trip_id: int, user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)) -> dict:
    """Demo button "phone died / no signal": alert the contacts now instead of waiting 3 minutes."""
    trip = _guard(repo._own_trip, conn, user["id"], trip_id)
    if trip["status"] != "active":
        raise HTTPException(status_code=409, detail="Trip is not active")
    safety.demo_lose_contact(conn, trip)
    return _with_safety(conn, repo.get_trip(conn, trip_id), user["id"])  # type: ignore[return-value]
