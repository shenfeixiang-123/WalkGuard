"""Plan walking routes home and rank them by reported street crime.

1. Ask OSRM for walking routes (with alternatives). If it gives fewer than
   three, ask again through a point beside the midpoint to find another way.
2. For each route, count police.uk street-level crimes within 60 m of it
   (latest published month) and work out incidents per km.
3. Lowest incidents/km → "safety" (recommended); the quickest of the rest →
   "fastest"; anything else → "main".
4. The best-lit route is not planned here: it is found once the street-lighting data has
   loaded (/routes/insights → lighting.py / litroute.py) and added to the list then.

When a service can't be reached the response is built from labelled demo data,
so the prototype still works offline.
"""
from __future__ import annotations

import sqlite3
import zlib

from . import external
from .external import ExternalError
from .geo import Point, corridor, count_near, haversine, offset_midpoint, path_length, simplify

WALK_SPEED = 1.35  # m/s, used for demo routes and live ETA


def _too_similar(candidate: dict, existing: list[dict]) -> bool:
    mid = candidate["points"][len(candidate["points"]) // 2]
    for r in existing:
        close_length = abs(candidate["distance_m"] - r["distance_m"]) < 0.04 * r["distance_m"]
        near = min(haversine(mid, p) for p in simplify(r["points"], 60)) < 90
        if close_length and near:
            return True
    return False


def _osrm_routes(conn: sqlite3.Connection, origin: Point, dest: Point) -> list[dict]:
    routes = external.osrm_foot(conn, [origin, dest])
    shortest = min(r["distance_m"] for r in routes)
    for fraction in (0.16, -0.16, 0.3, -0.3):
        if len(routes) >= 3:
            break
        try:
            extra = external.osrm_foot(conn, [origin, offset_midpoint(origin, dest, fraction), dest], alternatives=False)[0]
        except ExternalError:
            continue
        if extra["distance_m"] <= 1.45 * shortest and not _too_similar(extra, routes):
            routes.append(extra)
    return routes[:3]


def demo_routes(origin: Point, dest: Point) -> list[dict]:
    """Three plausible-looking paths for offline demos."""
    routes = []
    for fraction in (0.0, 0.12, -0.1):
        via = offset_midpoint(origin, dest, fraction)
        quarter = offset_midpoint(origin, via, fraction * 0.6)
        three_q = offset_midpoint(via, dest, fraction * 0.6)
        points = [origin, quarter, via, three_q, dest]
        dist = path_length(points) * 1.18  # streets are never straight
        routes.append({"points": points, "distance_m": dist, "duration_s": dist / WALK_SPEED})
    return routes


def _crime_counts(conn: sqlite3.Connection, routes: list[dict]) -> tuple[list[int], str, str | None]:
    try:
        counts, month = [], None
        for r in routes:
            data = external.police_crimes(conn, corridor(r["points"], 70))
            counts.append(count_near(r["points"], [(s[0], s[1]) for s in data["spots"]], 60))
            month = month or data["month"]
        return counts, "police.uk", month
    except ExternalError:
        # Deterministic stand-in so the same route always gets the same score.
        counts = []
        for r in routes:
            seed = zlib.crc32(repr([(round(a, 4), round(b, 4)) for a, b in simplify(r["points"], 8)]).encode())
            counts.append(int(r["distance_m"] / 1000 * (6 + seed % 14)))
        return counts, "demo", None


def plan_routes(conn: sqlite3.Connection, origin: Point, dest: Point) -> dict:
    try:
        raw = _osrm_routes(conn, origin, dest)
        source = "osrm"
    except ExternalError:
        raw, source = demo_routes(origin, dest), "demo"

    counts, crime_source, month = _crime_counts(conn, raw)
    routes = []
    for i, (r, crimes) in enumerate(zip(raw, counts)):
        km = max(r["distance_m"] / 1000, 0.2)
        routes.append({
            "id": f"r{i}",
            "points": [[round(lat, 6), round(lng, 6)] for lat, lng in r["points"]],
            "distance_m": round(r["distance_m"]),
            "duration_s": round(r["duration_s"]),
            "crimes": crimes,
            "crimes_per_km": round(crimes / km, 1),
            "lit_pick": False,  # set by the app once the lighting data has loaded
        })
    ranked = routes

    safest = min(ranked, key=lambda r: (r["crimes_per_km"], r["duration_s"]))
    best = min(r["crimes_per_km"] for r in routes) or 0.1
    for r in routes:
        ratio = (r["crimes_per_km"] or 0.1) / best
        r["crime_level"] = "low" if ratio <= 1.15 else "medium" if ratio <= 1.6 else "high"
        r["kind"], r["recommended"] = "main", False
    safest["kind"], safest["recommended"] = "safety", True
    rest = sorted((r for r in ranked if r is not safest), key=lambda r: r["duration_s"])
    if rest and rest[0]["duration_s"] < safest["duration_s"]:
        rest[0]["kind"] = "fastest"

    order = {"safety": 0, "lit": 1, "main": 2, "fastest": 3}
    routes.sort(key=lambda r: (order[r["kind"]], r["duration_s"]))
    return {"routes": routes, "route_source": source, "crime_source": crime_source, "crime_month": month}
