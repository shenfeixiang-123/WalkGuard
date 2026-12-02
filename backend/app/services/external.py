"""Calls to free public APIs, cached in the api_cache table.

* OSRM walking router  (routing.openstreetmap.de, foot profile)
* police.uk street crime (data.police.uk)
* Nominatim place search (nominatim.openstreetmap.org)
* Open-Meteo forecast   (api.open-meteo.com)
* Valhalla walking router, preferring lit streets (valhalla1.openstreetmap.de)
* Overpass: street lighting tags and safety points, in cached tiles (several public servers)

Every function raises ExternalError when the service can't be reached so the
caller can fall back to demo data. httpx is imported lazily: the database
tests run without it.
"""
from __future__ import annotations

import gzip
import json
import math
import re
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from .. import repo
from ..config import APP_VERSION
from .geo import Point

USER_AGENT = f"WalkGuard/{APP_VERSION} (university HCI coursework prototype)"
TIMEOUT = 8.0


class ExternalError(Exception):
    pass


def _fresh(entry: dict | None, max_age: timedelta) -> Any:
    if not entry:
        return None
    fetched = datetime.fromisoformat(entry["fetched_at"])
    if datetime.now(timezone.utc) - fetched > max_age:
        return None
    return json.loads(entry["payload"])


def _request(method: str, url: str, timeout: float = TIMEOUT, **kwargs: Any) -> Any:
    try:
        import httpx
    except ImportError as err:  # pragma: no cover - only without requirements installed
        raise ExternalError("httpx not installed") from err
    try:
        with httpx.Client(timeout=timeout, headers={"User-Agent": USER_AGENT}, follow_redirects=True) as client:
            res = client.request(method, url, **kwargs)
            res.raise_for_status()
            return res.json()
    except Exception as err:  # network down, HTTP error, bad JSON …
        raise ExternalError(str(err)) from err


def cached(conn: sqlite3.Connection, key: str, max_age: timedelta, fetch) -> Any:
    hit = _fresh(repo.cache_get(conn, key), max_age)
    # An empty list is never served from the cache: a search that found nothing once
    # (service hiccup, rate limit) must not keep returning "no results" for 30 days.
    if hit is not None and hit != []:
        return hit
    data = fetch()
    if data != []:
        repo.cache_put(conn, key, json.dumps(data))
    return data


# ---------------------------------------------------------------- routing
def osrm_foot(conn: sqlite3.Connection, waypoints: list[Point], alternatives: bool = True) -> list[dict]:
    """Walking routes as [{points: [(lat, lng)…], distance_m, duration_s}]."""
    coords = ";".join(f"{lng:.5f},{lat:.5f}" for lat, lng in waypoints)
    url = (
        f"https://routing.openstreetmap.de/routed-foot/route/v1/foot/{coords}"
        f"?overview=full&geometries=geojson&alternatives={'3' if alternatives else 'false'}"
    )

    def fetch() -> list[dict]:
        data = _request("GET", url)
        if data.get("code") != "Ok":
            raise ExternalError(data.get("message", "routing failed"))
        return [
            {
                "points": [(lat, lng) for lng, lat in r["geometry"]["coordinates"]],
                "distance_m": r["distance"],
                "duration_s": r["duration"],
            }
            for r in data["routes"]
        ]

    return cached(conn, f"osrm:{coords}:{alternatives}", timedelta(days=7), fetch)


def decode_polyline6(encoded: str) -> list[Point]:
    """Valhalla shapes are Google-style encoded polylines with six decimal places."""
    points: list[Point] = []
    index = lat = lng = 0
    while index < len(encoded):
        deltas = []
        for _ in range(2):
            shift = result = 0
            while True:
                byte = ord(encoded[index]) - 63
                index += 1
                result |= (byte & 0x1F) << shift
                shift += 5
                if byte < 0x20:
                    break
            deltas.append(~(result >> 1) if result & 1 else result >> 1)
        lat += deltas[0]
        lng += deltas[1]
        points.append((lat / 1e6, lng / 1e6))
    return points


def valhalla_lit_route(conn: sqlite3.Connection, origin: Point, dest: Point) -> dict:
    """One walking route that prefers lit streets (Valhalla pedestrian costing, use_lit = 1)."""
    body = {
        "locations": [{"lat": origin[0], "lon": origin[1]}, {"lat": dest[0], "lon": dest[1]}],
        "costing": "pedestrian",
        "costing_options": {"pedestrian": {"use_lit": 1}},
        "units": "kilometers",
        "directions_options": {"directions_type": "none"},
    }
    key = f"valhalla-lit:{origin[0]:.5f},{origin[1]:.5f};{dest[0]:.5f},{dest[1]:.5f}"

    def fetch() -> dict:
        data = _request("POST", "https://valhalla1.openstreetmap.de/route", json=body)
        trip = data.get("trip") or {}
        if trip.get("status") not in (0, None) or not trip.get("legs"):
            raise ExternalError(trip.get("status_message", "lit routing failed"))
        points: list[Point] = []
        for leg in trip["legs"]:
            shape = decode_polyline6(leg["shape"])
            points.extend(shape if not points else shape[1:])
        return {
            "points": points,
            "distance_m": trip["summary"]["length"] * 1000,
            "duration_s": trip["summary"]["time"],
        }

    return cached(conn, key, timedelta(days=7), fetch)


# ---------------------------------------------------------------- lighting & safety points (Overpass, in tiles)
# Public Overpass servers are often busy, so: small fixed tiles (~1.1 × 1.1 km) fetched with a cheap
# bounding-box query, cached for 30 days, several servers tried at once, and a bundled copy of the
# demo area (data/osm_tiles.json.gz) so demos never wait.
OVERPASS_SERVERS = [
    "https://overpass-api.de/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
]
TILE_LAT = 0.01
TILE_LNG = 0.016
TILE_MAX_AGE = timedelta(days=30)
BUNDLE_PATH = Path(__file__).resolve().parent.parent / "data" / "osm_tiles.json.gz"
_bundle: dict | None = None


def tile_of(lat: float, lng: float) -> tuple[int, int]:
    return math.floor(lat / TILE_LAT), math.floor(lng / TILE_LNG)


def tile_bbox(tile: tuple[int, int]) -> tuple[float, float, float, float]:
    i, j = tile
    return round(i * TILE_LAT, 5), round(j * TILE_LNG, 5), round((i + 1) * TILE_LAT, 5), round((j + 1) * TILE_LNG, 5)


def tiles_for_box(south: float, west: float, north: float, east: float) -> list[tuple[int, int]]:
    i0, j0 = tile_of(south, west)
    i1, j1 = tile_of(north, east)
    return [(i, j) for i in range(i0, i1 + 1) for j in range(j0, j1 + 1)]


def _tile_key(tile: tuple[int, int]) -> str:
    return f"osm-tile:{tile[0]}:{tile[1]}"


def _tile_query(tile: tuple[int, int]) -> str:
    s, w, n, e = tile_bbox(tile)
    return (
        f"[out:json][timeout:25][bbox:{s},{w},{n},{e}];"
        'way["highway"];out tags geom;'
        '(nwr["opening_hours"="24/7"]["shop"];nwr["opening_hours"="24/7"]["amenity"];'
        'nwr["amenity"="police"];nwr["amenity"="hospital"];nwr["name"~"security",i];);out center tags;'
    )


def _parse_tile(data: dict) -> dict:
    result: dict = {"ways": [], "places": []}
    for el in data.get("elements", []):
        tags = el.get("tags") or {}
        if el["type"] == "way" and "highway" in tags and el.get("geometry"):
            result["ways"].append({
                "id": el["id"],
                "tags": {k: tags[k] for k in ("highway", "lit", "footway", "foot", "access") if k in tags},
                "geometry": [(round(g["lat"], 6), round(g["lon"], 6)) for g in el["geometry"] if g],
            })
        else:
            lat = el.get("lat", (el.get("center") or {}).get("lat"))
            lng = el.get("lon", (el.get("center") or {}).get("lon"))
            if lat is not None and lng is not None:
                keep = ("name", "brand", "shop", "amenity", "opening_hours", "emergency", "office", "building")
                result["places"].append({"id": f'{el["type"][0]}{el["id"]}', "lat": lat, "lng": lng,
                                         "tags": {k: tags[k] for k in keep if k in tags}})
    return result


def fetch_tile(tile: tuple[int, int], timeout: float = 12.0, first_server: int = 0) -> dict:
    """One tile from the first Overpass server that answers properly (each tried in turn)."""
    query = _tile_query(tile)
    errors = []
    n = len(OVERPASS_SERVERS)
    for k in range(n):
        url = OVERPASS_SERVERS[(first_server + k) % n]
        try:
            data = _request("POST", url, timeout=timeout, data={"data": query})
            if "elements" not in data or data.get("remark", "").lower().startswith(("runtime error", "error")):
                raise ExternalError(data.get("remark", "bad answer"))
            return _parse_tile(data)
        except ExternalError as err:
            errors.append(f"{url}: {err}")
    raise ExternalError("; ".join(errors))


def _bundled(tile: tuple[int, int]) -> dict | None:
    global _bundle
    if _bundle is None:
        try:
            with gzip.open(BUNDLE_PATH, "rt", encoding="utf-8") as fh:
                _bundle = json.load(fh)
        except (OSError, ValueError):
            _bundle = {}
    return _bundle.get(f"{tile[0]}:{tile[1]}")


def cached_tile(conn: sqlite3.Connection, tile: tuple[int, int]) -> dict | None:
    hit = _fresh(repo.cache_get(conn, _tile_key(tile)), TILE_MAX_AGE)
    return hit if hit is not None else _bundled(tile)


def save_tile(conn: sqlite3.Connection, tile: tuple[int, int], data: dict) -> None:
    repo.cache_put(conn, _tile_key(tile), json.dumps(data, separators=(",", ":")))


_pool = None


def overpass_tiles(conn: sqlite3.Connection, tiles: list[tuple[int, int]], deadline_s: float = 12.0) -> tuple[dict, list]:
    """({tile: data} for the tiles we have, [tiles still missing]).

    Cached / bundled tiles come back at once; the rest are fetched in parallel (each worker starting
    with a different server). Whatever isn't back by the deadline keeps loading in the background and
    is saved for next time.
    """
    from concurrent.futures import ThreadPoolExecutor, wait

    global _pool
    have = {t: d for t in tiles if (d := cached_tile(conn, t)) is not None}
    missing = [t for t in tiles if t not in have]
    if not missing:
        return have, []
    if _pool is None:
        _pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="overpass")
    futures = {_pool.submit(fetch_tile, t, 12.0, k): t for k, t in enumerate(missing)}
    done, pending = wait(futures, timeout=deadline_s)
    for fut in done:
        tile = futures[fut]
        try:
            have[tile] = fut.result()
            save_tile(conn, tile, have[tile])
        except ExternalError:
            pass
    for fut in pending:
        fut.add_done_callback(lambda f, tile=futures[fut]: _save_late(tile, f))
    return have, [t for t in tiles if t not in have]


def _save_late(tile: tuple[int, int], fut) -> None:
    """A tile that arrived after the request gave up: keep it for the next request."""
    try:
        data = fut.result()
    except Exception:
        return
    from ..db import connect

    conn = connect()
    try:
        save_tile(conn, tile, data)
    finally:
        conn.close()


# ---------------------------------------------------------------- crime
POLICE_URL = "https://data.police.uk/api/crimes-street/all-crime"


def _poly_key(polygon: list[Point]) -> str:
    return ":".join(f"{lat:.5f},{lng:.5f}" for lat, lng in polygon)


def _fetch_police(poly: str) -> dict:
    """One police.uk request. Spots are [lat, lng, category]."""
    crimes = _request("POST", POLICE_URL, data={"poly": poly})
    month = crimes[0]["month"] if crimes else None
    spots = [[float(c["location"]["latitude"]), float(c["location"]["longitude"]), c["category"]] for c in crimes]
    return {"month": month, "spots": spots}


def police_crimes(conn: sqlite3.Connection, polygon: list[Point]) -> dict:
    """Street-level crimes inside a polygon for the latest month police.uk has published."""
    poly = _poly_key(polygon)
    return cached(conn, f"police:{poly}", timedelta(days=7), lambda: _fetch_police(poly))


def police_crimes_many(conn: sqlite3.Connection, polygons: list[list[Point]], workers: int = 4) -> list[dict | None]:
    """Several polygons at once: cache hits first, the rest fetched in parallel.

    Returns one entry per polygon (None where that request failed). The database
    is only touched from this thread; worker threads just do HTTP.
    """
    from concurrent.futures import ThreadPoolExecutor

    keys = [_poly_key(p) for p in polygons]
    results: list[dict | None] = [_fresh(repo.cache_get(conn, f"police:{k}"), timedelta(days=7)) for k in keys]
    missing = [i for i, r in enumerate(results) if r is None]

    def fetch(i: int) -> tuple[int, dict | None]:
        try:
            return i, _fetch_police(keys[i])
        except ExternalError:
            return i, None

    if missing:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for i, data in pool.map(fetch, missing):
                results[i] = data
                if data is not None:
                    repo.cache_put(conn, f"police:{keys[i]}", json.dumps(data))
    return results


# ---------------------------------------------------------------- places
# Search is limited to Birmingham and the surrounding West Midlands (left, top, right, bottom).
SEARCH_VIEWBOX = "-2.1000,52.6200,-1.7000,52.3500"


def nominatim_search(conn: sqlite3.Connection, query: str) -> list[dict]:
    q = " ".join(query.split())[:100]

    def fetch() -> list[dict]:
        rows = _request(
            "GET",
            "https://nominatim.openstreetmap.org/search",
            params={"q": q, "format": "jsonv2", "limit": 6, "countrycodes": "gb", "viewbox": SEARCH_VIEWBOX, "bounded": 1},
        )
        return [
            {"label": r.get("name") or r["display_name"].split(",")[0], "detail": r["display_name"],
             "lat": float(r["lat"]), "lng": float(r["lon"])}
            for r in rows
        ]

    return cached(conn, f"nominatim:{q.lower()}", timedelta(days=30), fetch)


# ---------------------------------------------------------------- UK postcodes
# Nominatim only knows some full UK postcodes (OpenStreetMap has few of them), so postcodes are
# looked up in postcodes.io instead (free, no key, the official ONS postcode directory).
_FULL_POSTCODE = re.compile(r"([A-Z]{1,2}\d[A-Z\d]?)(\d[A-Z]{2})")
_OUTCODE = re.compile(r"[A-Z]{1,2}\d[A-Z\d]?")
_PARTIAL_POSTCODE = re.compile(r"[A-Z]{1,2}\d[A-Z\d]?\d[A-Z]?")
_POSTCODE_IN_TEXT = re.compile(r"\b([A-Z]{1,2}\d[A-Z\d]?)\s*(\d[A-Z]{2})\b", re.I)


def _compact(text: str) -> str:
    return re.sub(r"\s+", "", text.upper())


def looks_like_postcode(query: str) -> bool:
    """A whole or partial UK postcode: "B15 2TT", "b152tt", "B15 2", "B29"."""
    c = _compact(query)
    return bool(_FULL_POSTCODE.fullmatch(c) or _OUTCODE.fullmatch(c) or _PARTIAL_POSTCODE.fullmatch(c))


def postcode_in_text(query: str) -> str | None:
    """The full postcode inside an address such as "12 Bristol Road, B29 6BD"."""
    m = _POSTCODE_IN_TEXT.search(query)
    return f"{m[1]}{m[2]}".upper() if m else None


def _postcode_place(r: dict) -> dict:
    area = ", ".join(x for x in (r.get("admin_ward"), r.get("admin_district")) if x)
    return {"label": r["postcode"], "detail": f"{area}, {r['postcode']}" if area else r["postcode"],
            "lat": float(r["latitude"]), "lng": float(r["longitude"])}


def _postcodes_io(path: str) -> Any:
    """GET api.postcodes.io; an unknown postcode (404) is "no result", not an outage."""
    try:
        return _request("GET", f"https://api.postcodes.io{path}")
    except ExternalError as err:
        if "404" in str(err):
            return {"result": None}
        raise


def postcode_search(conn: sqlite3.Connection, query: str) -> list[dict]:
    c = _compact(query)

    def fetch() -> list[dict]:
        full = _FULL_POSTCODE.fullmatch(c)
        if full:  # B152TT -> one exact point
            r = _postcodes_io(f"/postcodes/{c}").get("result")
            return [_postcode_place(r)] if r and r.get("latitude") is not None else []
        if _OUTCODE.fullmatch(c):  # B29 -> the district centre, plus a few full postcodes in it
            out = []
            r = _postcodes_io(f"/outcodes/{c}").get("result")
            if r and r.get("latitude") is not None:
                district = ", ".join(r.get("admin_district") or [])
                out.append({"label": r["outcode"], "detail": f"{district} ({r['outcode']} area)" if district else r["outcode"],
                            "lat": float(r["latitude"]), "lng": float(r["longitude"])})
            return out
        # Partial ("B15 2", "B15 2T"): complete it, then look the suggestions up in one request.
        codes = (_postcodes_io(f"/postcodes/{c}/autocomplete?limit=6").get("result") or [])[:6]
        if not codes:
            return []
        rows = _request("POST", "https://api.postcodes.io/postcodes", json={"postcodes": codes}).get("result") or []
        return [_postcode_place(x["result"]) for x in rows if x.get("result") and x["result"].get("latitude") is not None]

    return cached(conn, f"postcode:{c}", timedelta(days=30), fetch)


def nominatim_reverse(conn: sqlite3.Connection, lat: float, lng: float) -> dict:
    """A short, human label for a point (street + area), for setting a home location."""
    key = f"nominatim-rev:{lat:.4f},{lng:.4f}"

    def fetch() -> dict:
        r = _request(
            "GET",
            "https://nominatim.openstreetmap.org/reverse",
            params={"lat": round(lat, 5), "lon": round(lng, 5), "format": "jsonv2", "zoom": 17, "addressdetails": 1},
        )
        a = r.get("address", {})
        street = a.get("road") or a.get("pedestrian") or a.get("neighbourhood")
        area = a.get("suburb") or a.get("city_district") or a.get("town") or a.get("city")
        postcode = (a.get("postcode") or "").split(" ")[0]
        parts = [p for p in (street, " ".join(x for x in (area, postcode) if x)) if p]
        return {"label": ", ".join(parts) or r.get("display_name", "").split(",")[0], "detail": r.get("display_name", "")}

    return cached(conn, key, timedelta(days=30), fetch)


# ---------------------------------------------------------------- weather
def open_meteo(conn: sqlite3.Connection, lat: float, lng: float) -> dict:
    key = f"meteo:{lat:.2f},{lng:.2f}"

    def fetch() -> dict:
        return _request(
            "GET",
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": round(lat, 2), "longitude": round(lng, 2), "timezone": "UTC", "forecast_hours": 6,
                "current": "temperature_2m,weather_code,wind_speed_10m",
                "hourly": "weather_code,precipitation,wind_speed_10m",
            },
        )

    return cached(conn, key, timedelta(minutes=20), fetch)


def open_meteo_forecast(conn: sqlite3.Connection, lat: float, lng: float) -> dict:
    """Hourly (next ~2 days) and daily (3 days) forecast, times in UTC."""
    key = f"meteo-forecast:{lat:.2f},{lng:.2f}"

    def fetch() -> dict:
        return _request(
            "GET",
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": round(lat, 2), "longitude": round(lng, 2), "timezone": "UTC", "forecast_days": 3,
                "current": "temperature_2m,apparent_temperature,weather_code,wind_speed_10m,is_day",
                "hourly": "temperature_2m,weather_code,precipitation_probability,wind_speed_10m,is_day",
                "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,sunrise,sunset",
            },
        )

    return cached(conn, key, timedelta(minutes=20), fetch)
