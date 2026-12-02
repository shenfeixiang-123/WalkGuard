"""Route planning and place search."""
from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends, Query

from ..db import get_conn
from ..deps import current_user
from ..schemas import RouteInsightsIn, RoutePlanIn
from ..services import external
from ..services.external import ExternalError
from ..services.lighting import route_insights
from ..services.places import PLACES, search_builtin
from ..services.routing import plan_routes
from ..services.sun import sun_context

router = APIRouter(prefix="/api", tags=["routes"])


@router.post("/routes/plan")
def plan(body: RoutePlanIn, user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)) -> dict:
    origin, dest = (body.origin.lat, body.origin.lng), (body.dest.lat, body.dest.lng)
    result = plan_routes(conn, origin, dest)
    result["sun"] = sun_context(*origin)
    return result


@router.post("/routes/insights")
def insights(body: RouteInsightsIn, user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)) -> dict:
    """How well lit each route is, and the safety points along it (loaded after the routes appear)."""
    origin = (body.origin.lat, body.origin.lng) if body.origin and body.dest else None
    dest = (body.dest.lat, body.dest.lng) if body.origin and body.dest else None
    return route_insights(conn, [{"id": r.id, "points": r.points} for r in body.routes], origin=origin, dest=dest)


@router.get("/places/search")
def search(q: str = Query(min_length=2, max_length=100), user: dict = Depends(current_user),
           conn: sqlite3.Connection = Depends(get_conn)) -> dict:
    # 1. A UK postcode (whole or partial): postcodes.io knows every one, Nominatim only some.
    if external.looks_like_postcode(q):
        try:
            found = external.postcode_search(conn, q)
            if found:
                return {"results": found, "source": "postcodes.io"}
        except ExternalError:
            pass
    # 2. Places and addresses.
    try:
        found = external.nominatim_search(conn, q)
    except ExternalError:
        found = None
    # 3. An address Nominatim can't match but which ends in a postcode: use the postcode.
    if not found and (pc := external.postcode_in_text(q)):
        try:
            found = external.postcode_search(conn, pc) or found
            if found:
                return {"results": found, "source": "postcodes.io"}
        except ExternalError:
            pass
    if found is None:
        return {"results": search_builtin(q), "source": "builtin"}
    return {"results": found, "source": "nominatim"}


@router.get("/places/reverse")
def reverse(
    lat: float = Query(ge=-90, le=90), lng: float = Query(ge=-180, le=180),
    user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn),
) -> dict:
    """Label for a point the user picked (map tap or GPS)."""
    try:
        return {**external.nominatim_reverse(conn, lat, lng), "lat": lat, "lng": lng, "source": "nominatim"}
    except ExternalError:
        return {"label": f"{lat:.4f}, {lng:.4f}", "detail": "", "lat": lat, "lng": lng, "source": "coordinates"}


@router.get("/places/suggested")
def suggested(user: dict = Depends(current_user)) -> list[dict]:
    """Quick picks for the "from" field: University of Birmingham campus and nearby stations."""
    return PLACES[:5]
