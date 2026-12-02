"""Sunset and weather around the user (home screen status card)."""
from __future__ import annotations

import sqlite3
from typing import Optional

from fastapi import APIRouter, Depends, Query

from ..config import DEFAULT_LAT, DEFAULT_LNG
from ..db import get_conn
from ..deps import current_user
from ..services.sun import sun_context
from ..services.weather import forecast, weather

router = APIRouter(prefix="/api", tags=["context"])


@router.get("/context")
def context(
    lat: Optional[float] = Query(default=None, ge=-90, le=90),
    lng: Optional[float] = Query(default=None, ge=-180, le=180),
    user: dict = Depends(current_user),
    conn: sqlite3.Connection = Depends(get_conn),
) -> dict:
    lat = lat if lat is not None else (user.get("home_lat") or DEFAULT_LAT)
    lng = lng if lng is not None else (user.get("home_lng") or DEFAULT_LNG)
    return {"lat": lat, "lng": lng, "sun": sun_context(lat, lng), "weather": weather(conn, lat, lng)}


@router.get("/weather/forecast")
def weather_forecast(
    lat: Optional[float] = Query(default=None, ge=-90, le=90),
    lng: Optional[float] = Query(default=None, ge=-180, le=180),
    user: dict = Depends(current_user),
    conn: sqlite3.Connection = Depends(get_conn),
) -> dict:
    lat = lat if lat is not None else (user.get("home_lat") or DEFAULT_LAT)
    lng = lng if lng is not None else (user.get("home_lng") or DEFAULT_LNG)
    return {"lat": lat, "lng": lng, **forecast(conn, lat, lng)}
