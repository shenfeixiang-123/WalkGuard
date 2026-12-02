"""Crime heat map for the map view."""
from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Query

from ..db import get_conn
from ..deps import current_user
from ..services.crime_map import crime_grid

router = APIRouter(prefix="/api/crime", tags=["crime"])


@router.get("/grid")
def grid(
    south: float = Query(ge=-90, le=90),
    west: float = Query(ge=-180, le=180),
    north: float = Query(ge=-90, le=90),
    east: float = Query(ge=-180, le=180),
    cell: int = Query(default=200, ge=100, le=500),
    user: dict = Depends(current_user),
    conn: sqlite3.Connection = Depends(get_conn),
) -> dict:
    if north <= south or east <= west:
        raise HTTPException(status_code=422, detail="Invalid bounding box")
    return crime_grid(conn, south, west, north, east, cell)
