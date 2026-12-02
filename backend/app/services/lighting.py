"""How well lit each route is, and the safety points along it.

Street lighting comes from OpenStreetMap (`lit=*` on streets, fetched with Overpass):

* lit      — the street is tagged as lit (yes, 24/7, automatic, …)
* likely   — not tagged, but it is a kind of street that is almost always lit in a UK
             town (main roads, residential streets, pavements alongside them)
* dark     — tagged lit=no / disused
* unknown  — not tagged and not a street type we can guess (park paths, alleys, tracks)

Streets and places come in ~1 km tiles (cached 30 days, plus a bundled copy of the demo area),
so a route in a known area is scored instantly. Each route is walked in ~10 m steps; every step takes the class of the nearest street
within 20 m. The "lighting score" is lit + likely as a share of the route length, and the
breakdown is shown so a guess is never presented as fact.

Safety points: shops and other places open 24/7, police stations and A&E hospitals near the
route (also from Overpass), plus the University of Birmingham's 24-hour security line when
the route passes campus.

Without network access everything falls back to clearly labelled demo numbers.
"""
from __future__ import annotations

import math
import sqlite3
import zlib
from collections import defaultdict
from typing import Iterable, Sequence

from . import external
from .external import ExternalError
from .geo import Point, haversine, project_on_path, simplify

STEP_M = 10.0          # sample the route every 10 m
MATCH_M = 20.0         # a street counts if it is within 20 m of the sample
CELL_M = 60.0          # spatial grid for the nearest-street search
NEAR_ROUTE_M = 250.0   # 24-hour places this close to the route are listed …
FAR_ROUTE_M = 500.0    # … police stations and hospitals a little further away too
TILE_MARGIN = 0.005    # fetch tiles ~500 m around the routes so nearby places are included

LIT_VALUES = {"yes", "24/7", "automatic", "sunset-sunrise", "limited", "interval", "dusk-dawn"}
DARK_VALUES = {"no", "disused"}
# Street types that are lit almost everywhere in British towns when nobody tagged them.
LIKELY_LIT = {
    "primary", "primary_link", "secondary", "secondary_link", "tertiary", "tertiary_link", "trunk", "trunk_link",
    "residential", "unclassified", "living_street", "pedestrian",
}

# Places open all night that someone walking can go into and ask for help
# (not 24/7 laundries, car parks, care homes, vending machines …).
OPEN24_AMENITIES = {"fuel", "pharmacy", "fast_food", "cafe", "restaurant", "police", "hospital", "taxi"}
# Only shops where someone is actually working all night (not self-service laundrettes, car washes…).
OPEN24_SHOPS = {"convenience", "supermarket", "kiosk", "chemist", "newsagent", "general", "variety_store", "bakery", "alcohol", "petrol"}

# University of Birmingham, Edgbaston: Security Services' 24-hour lines (official figures).
CAMPUS = (52.4508, -1.9305)
CAMPUS_RADIUS_M = 900
CAMPUS_SECURITY = {
    "id": "uob-security",
    "type": "security",
    "name": "University of Birmingham Security Services",
    "phone": "01214144444",
    "phone_label": "0121 414 4444",
    "open_24h": True,
}


def classify(tags: dict) -> str:
    lit = (tags.get("lit") or "").strip().lower()
    if lit in LIT_VALUES or (lit and lit not in DARK_VALUES and any(ch.isdigit() for ch in lit)):
        return "lit"  # opening-hours style values ("Mo-Su 18:00-24:00") still mean lamps exist
    if lit in DARK_VALUES:
        return "dark"
    highway = tags.get("highway", "")
    if highway in LIKELY_LIT or (highway == "footway" and tags.get("footway") in ("sidewalk", "crossing")):
        return "likely"
    return "unknown"


# ---------------------------------------------------------------- geometry helpers
def _xy(p: Point, lat0: float) -> tuple[float, float]:
    k = 111_320.0
    return p[1] * k * math.cos(math.radians(lat0)), p[0] * 110_540.0


def _seg_dist(p, a, b) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    seg2 = dx * dx + dy * dy
    t = 0.0 if seg2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / seg2))
    return math.hypot(p[0] - (a[0] + t * dx), p[1] - (a[1] + t * dy))


class _StreetIndex:
    """Grid of street segments (in metres) for quick nearest-street lookups."""

    def __init__(self, ways: Iterable[dict], lat0: float):
        self.lat0 = lat0
        self.grid: dict[tuple[int, int], list[tuple[tuple, tuple, str]]] = defaultdict(list)
        for way in ways:
            cls = classify(way.get("tags") or {})
            pts = [_xy(tuple(p), lat0) for p in way.get("geometry") or []]
            for a, b in zip(pts, pts[1:]):
                x0, x1 = sorted((a[0], b[0]))
                y0, y1 = sorted((a[1], b[1]))
                for gx in range(int((x0 - MATCH_M) // CELL_M), int((x1 + MATCH_M) // CELL_M) + 1):
                    for gy in range(int((y0 - MATCH_M) // CELL_M), int((y1 + MATCH_M) // CELL_M) + 1):
                        self.grid[(gx, gy)].append((a, b, cls))

    def nearest(self, p: Point) -> str:
        """Class of the closest street within MATCH_M. A lit street within 3 m of the closest one wins
        (e.g. a pavement drawn as its own line beside a lit road)."""
        x, y = _xy(p, self.lat0)
        best: dict[str, float] = {}
        for a, b, cls in self.grid.get((int(x // CELL_M), int(y // CELL_M)), ()):
            d = _seg_dist((x, y), a, b)
            if d <= MATCH_M and d < best.get(cls, math.inf):
                best[cls] = d
        if not best:
            return "unknown"
        closest = min(best.values())
        for cls in ("lit", "likely"):
            if best.get(cls, math.inf) <= closest + 3.0:
                return cls
        return min(best, key=best.get)  # type: ignore[arg-type]


def _samples(points: Sequence[Point], step: float = STEP_M) -> list[tuple[Point, float]]:
    """Points every `step` metres along the line, each with the length it stands for."""
    out: list[tuple[Point, float]] = []
    for a, b in zip(points, points[1:]):
        seg = haversine(a, b)
        n = max(1, int(seg // step))
        for i in range(n):
            t = (i + 0.5) / n
            out.append(((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t), seg / n))
    return out


# ---------------------------------------------------------------- scoring
def score_route(points: Sequence[Point], index: _StreetIndex) -> dict:
    samples = _samples(points)
    totals = {"lit": 0.0, "likely": 0.0, "dark": 0.0, "unknown": 0.0}
    segments: list[dict] = []
    for (p, length) in samples:
        cls = index.nearest(p)
        totals[cls] += length
        if segments and segments[-1]["cls"] == cls:
            segments[-1]["points"].append([round(p[0], 6), round(p[1], 6)])
        else:
            start = segments[-1]["points"][-1] if segments else [round(points[0][0], 6), round(points[0][1], 6)]
            segments.append({"cls": cls, "points": [start, [round(p[0], 6), round(p[1], 6)]]})
    return _summary(totals, segments)


def _summary(totals: dict, segments: list[dict]) -> dict:
    total = sum(totals.values()) or 1.0
    pct = {k: round(100 * v / total) for k, v in totals.items()}
    for seg in segments:  # keep the payload small: ~1 point per 30 m is plenty for drawing
        pts = seg["points"]
        if len(pts) > 4:
            seg["points"] = pts[:1] + pts[1:-1:3] + pts[-1:]
    return {
        "score": round(100 * (totals["lit"] + totals["likely"]) / total),
        "lit": pct["lit"], "likely": pct["likely"], "dark": pct["dark"], "unknown": pct["unknown"],
        "segments": segments,
    }


def demo_score(points: Sequence[Point]) -> dict:
    """Stable stand-in numbers for offline demos (same route → same numbers)."""
    seed = zlib.crc32(repr([(round(a, 4), round(b, 4)) for a, b in simplify(list(points), 8)]).encode())
    lit = 35 + seed % 40
    likely = 10 + (seed >> 6) % 20
    dark = (seed >> 11) % 12
    unknown = max(0, 100 - lit - likely - dark)
    totals = {"lit": lit, "likely": likely, "dark": dark, "unknown": unknown}
    # Split the line into proportional pieces so the map can still show where the light is.
    order = ["lit", "likely", "unknown", "lit", "dark", "likely"]
    bounds, acc = [], 0.0
    for cls in order:
        acc += totals[cls] / 2 if cls in ("lit", "likely") else totals[cls]
        bounds.append((acc / 100, cls))
    samples = _samples(points, 20.0)
    length = sum(s for _, s in samples) or 1.0
    segments: list[dict] = []
    walked = 0.0
    for p, step in samples:
        walked += step
        cls = next((c for b, c in bounds if walked / length <= b + 1e-9), order[-1])
        pt = [round(p[0], 6), round(p[1], 6)]
        if segments and segments[-1]["cls"] == cls:
            segments[-1]["points"].append(pt)
        else:
            start = segments[-1]["points"][-1] if segments else [round(points[0][0], 6), round(points[0][1], 6)]
            segments.append({"cls": cls, "points": [start, pt]})
    return _summary({k: float(v) for k, v in totals.items()}, segments)


# ---------------------------------------------------------------- safety points
def _place_type(tags: dict, lat: float = 0.0, lng: float = 0.0) -> str | None:
    amenity = tags.get("amenity")
    if "security" in (tags.get("name") or "").lower() and not tags.get("shop"):
        # e.g. the university's security lodge: only on campus, where we know the 24-hour number
        return "security" if haversine((lat, lng), CAMPUS) < CAMPUS_RADIUS_M else None
    if amenity == "police":
        return "police"
    if amenity == "hospital":
        return "hospital" if tags.get("emergency") == "yes" else None  # only A&E, not dental / rehab
    if tags.get("opening_hours") == "24/7" and (tags.get("shop") in OPEN24_SHOPS or amenity in OPEN24_AMENITIES):
        return "open24"
    return None


def safety_points(points: Sequence[Point], places: Iterable[dict]) -> list[dict]:
    """Safety points beside one route, in walking order, with where they are along it."""
    found = []
    seen = set()
    for place in places:
        kind = _place_type(place.get("tags") or {}, place["lat"], place["lng"])
        if kind is None or place["id"] in seen:
            continue
        along, off = project_on_path(points, (place["lat"], place["lng"]))
        limit = FAR_ROUTE_M if kind in ("police", "hospital", "security") else NEAR_ROUTE_M
        if off > limit:
            continue
        seen.add(place["id"])
        tags = place["tags"]
        extra = {"phone": CAMPUS_SECURITY["phone"], "phone_label": CAMPUS_SECURITY["phone_label"]} if kind == "security" else {}
        found.append({
            **extra,
            "id": place["id"], "type": kind,
            "name": tags.get("name") or tags.get("brand") or "",
            "detail": tags.get("shop") or tags.get("amenity") or "",
            "lat": round(place["lat"], 6), "lng": round(place["lng"], 6),
            "along_m": round(along), "off_m": round(off),
            "open_24h": kind in ("open24", "security") or tags.get("opening_hours") == "24/7" or tags.get("emergency") == "yes",
        })
    on_campus = any(haversine(p, CAMPUS) < CAMPUS_RADIUS_M for p in simplify(list(points), 40))
    if on_campus and not any(f["type"] == "security" for f in found):  # no mapped lodge: list the 24-hour line
        along, off = project_on_path(points, CAMPUS)
        found.append({**CAMPUS_SECURITY, "lat": CAMPUS[0], "lng": CAMPUS[1], "along_m": round(along), "off_m": round(off),
                      "detail": "security", "on_map": False})
    found.sort(key=lambda x: x["along_m"])
    return found[:12]


# ---------------------------------------------------------------- entry point
def route_insights(conn: sqlite3.Connection, routes: list[dict], deadline_s: float = 12.0,
                   origin: Point | None = None, dest: Point | None = None) -> dict:
    """{source, partial, routes: {id: {lighting, safety_points}}, lit_route?, lit_pick?} for the routes shown.

    With origin and dest, also looks for the best-lit route on the loaded street data: a new route
    (`lit_route`, also scored under routes["lit"]) or, if it is practically one of the routes already
    shown, that route's id (`lit_pick`).
    """
    lines = [[tuple(p) for p in r["points"]] for r in routes]
    lats = [p[0] for line in lines for p in line]
    lngs = [p[1] for line in lines for p in line]
    tiles = external.tiles_for_box(min(lats) - TILE_MARGIN, min(lngs) - TILE_MARGIN * 1.6,
                                   max(lats) + TILE_MARGIN, max(lngs) + TILE_MARGIN * 1.6)
    have, missing = external.overpass_tiles(conn, tiles, deadline_s)
    ways: dict[int, dict] = {}
    places: dict[str, dict] = {}
    for data in have.values():
        for w in data["ways"]:
            ways[w["id"]] = w
        for p in data["places"]:
            places[p["id"]] = p
    lat0 = sum(lats) / len(lats)
    index = _StreetIndex(ways.values(), lat0) if ways else None
    result: dict = {}
    for r, line in zip(routes, lines):
        lighting = score_route(line, index) if index else demo_score(line)
        result[r["id"]] = {"lighting": lighting, "safety_points": safety_points(line, places.values())}
    out = {"source": "osm" if index else "demo", "partial": bool(index and missing), "routes": result}
    if origin and dest:
        extra = _lit_route(conn, lines, routes, ways, places, index, origin, dest)
        if "lit_insight" in extra:
            result["lit"] = extra.pop("lit_insight")
        out.update(extra)
    return out


def _lit_route(conn, lines, routes, ways, places, index, origin: Point, dest: Point) -> dict:
    from . import routing
    from .geo import path_length
    from .litroute import best_lit_route

    shortest = min(path_length(line) for line in lines)
    found = best_lit_route(ways.values(), classify, origin, dest, shortest) if ways else None
    if found is None and not ways:
        try:  # no street data at all: ask Valhalla for a lit-preferring route instead
            v = external.valhalla_lit_route(conn, origin, dest)
            if v["distance_m"] <= 1.6 * shortest:
                found = {"points": [[round(a, 6), round(b, 6)] for a, b in v["points"]], "distance_m": v["distance_m"]}
        except ExternalError:
            found = None
    if not found:
        return {}
    candidate = {"points": [tuple(p) for p in found["points"]], "distance_m": found["distance_m"]}
    for r, line in zip(routes, lines):
        if routing._too_similar(candidate, [{"points": line, "distance_m": path_length(line)}]):
            return {"lit_pick": r["id"]}
    counts, _source, _month = routing._crime_counts(conn, [candidate])
    km = max(found["distance_m"] / 1000, 0.2)
    line = candidate["points"]
    lighting = score_route(line, index) if index else demo_score(line)
    return {
        "lit_route": {
            "id": "lit", "kind": "lit", "recommended": False, "lit_pick": False,
            "points": found["points"],
            "distance_m": round(found["distance_m"]),
            "duration_s": round(found["distance_m"] / routing.WALK_SPEED),
            "crimes": counts[0], "crimes_per_km": round(counts[0] / km, 1),
        },
        "lit_insight": {"lighting": lighting, "safety_points": safety_points(line, places.values())},
    }


def demo_area_tiles() -> list[tuple[int, int]]:
    """Tiles covering the demo neighbourhoods: campus, Selly Oak, Bournbrook, Harborne, Edgbaston, Moseley."""
    return external.tiles_for_box(52.428, -1.975, 52.468, -1.870)


def prefetch_demo_area(pause_s: float = 2.0) -> int:
    """Background job at start-up: fill the tile cache for the demo area, gently (one tile at a time)."""
    import time

    from ..db import connect

    conn = connect()
    fetched = 0
    try:
        for k, tile in enumerate(demo_area_tiles()):
            if external.cached_tile(conn, tile) is not None:
                continue
            for attempt in range(3):
                try:
                    external.save_tile(conn, tile, external.fetch_tile(tile, timeout=25.0, first_server=k + attempt))
                    fetched += 1
                    break
                except ExternalError:
                    time.sleep(pause_s * (attempt + 2))
            time.sleep(pause_s)
    finally:
        conn.close()
    return fetched
