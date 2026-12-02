"""Crime heat map: police.uk street-level crime aggregated onto a ~200 m grid.

The requested box is split into ~1 km tiles (police.uk refuses areas with more
than 10,000 crimes, which a busy city-centre box can exceed), fetched in
parallel and cached for a week. Each grid cell gets a level 1–4 from the
quantiles of the non-empty cells, so colours compare areas within the view.
"""
from __future__ import annotations

import bisect
import math
import sqlite3
import zlib
from collections import Counter

from . import external

MAX_SPAN_DEG = 0.06         # ~6.7 km north-south; larger boxes are shrunk around their centre
TILE_DEG_LAT = 0.009        # ~1 km
M_PER_DEG_LAT = 111_320.0


def _clamp_box(south: float, west: float, north: float, east: float) -> tuple[float, float, float, float]:
    lat_c, lng_c = (south + north) / 2, (west + east) / 2
    half_lat = min((north - south) / 2, MAX_SPAN_DEG / 2)
    half_lng = min((east - west) / 2, MAX_SPAN_DEG / 2 / math.cos(math.radians(lat_c)))
    return lat_c - half_lat, lng_c - half_lng, lat_c + half_lat, lng_c + half_lng


def _tiles(south: float, west: float, north: float, east: float) -> list[list[tuple[float, float]]]:
    tile_lng = TILE_DEG_LAT / math.cos(math.radians((south + north) / 2))
    ny = max(1, math.ceil((north - south) / TILE_DEG_LAT))
    nx = max(1, math.ceil((east - west) / tile_lng))
    dy, dx = (north - south) / ny, (east - west) / nx
    polys = []
    for j in range(ny):
        for i in range(nx):
            s, w = south + j * dy, west + i * dx
            polys.append([(s, w), (s + dy, w), (s + dy, w + dx), (s, w + dx)])
    return polys


def _demo_spots(south: float, west: float, north: float, east: float) -> list[list]:
    """Deterministic fake incidents (busier towards the box centre), for offline demos."""
    cats = ["anti-social-behaviour", "violent-crime", "other-theft", "theft-from-the-person", "public-order",
            "vehicle-crime", "burglary", "criminal-damage-arson"]
    spots = []
    lat_c, lng_c = (south + north) / 2, (west + east) / 2
    for k in range(900):
        h = zlib.crc32(f"{round(south, 3)}:{round(west, 3)}:{k}".encode())
        fy, fx = (h % 1000) / 1000, ((h >> 10) % 1000) / 1000
        lat, lng = south + fy * (north - south), west + fx * (east - west)
        # keep more points near the centre and along a diagonal "high street"
        near = abs(lat - lat_c) / (north - south) + abs(lng - lng_c) / (east - west)
        street = abs((lat - south) / (north - south) - (lng - west) / (east - west))
        if (h >> 20) % 100 < 100 * max(0.15, 1 - near * 1.4) or street < 0.04:
            spots.append([lat, lng, cats[(h >> 7) % len(cats)]])
    return spots


def crime_grid(conn: sqlite3.Connection, south: float, west: float, north: float, east: float, cell_m: int = 200) -> dict:
    south, west, north, east = _clamp_box(south, west, north, east)
    results = external.police_crimes_many(conn, _tiles(south, west, north, east))
    ok = [r for r in results if r is not None]
    if ok:
        source = "police.uk"
        month = next((r["month"] for r in ok if r["month"]), None)
        spots = [s for r in ok for s in r["spots"]]
        partial = len(ok) < len(results)
    else:
        source, month, partial = "demo", None, False
        spots = _demo_spots(south, west, north, east)

    dlat = cell_m / M_PER_DEG_LAT
    dlng = cell_m / (M_PER_DEG_LAT * math.cos(math.radians((south + north) / 2)))
    counts: Counter[tuple[int, int]] = Counter()
    cats: dict[tuple[int, int], Counter[str]] = {}
    for spot in spots:
        lat, lng = spot[0], spot[1]
        if not (south <= lat < north and west <= lng < east):
            continue
        key = (int((lat - south) // dlat), int((lng - west) // dlng))
        counts[key] += 1
        if len(spot) > 2:
            cats.setdefault(key, Counter())[spot[2]] += 1

    values = sorted(counts.values())

    def quantile(q: float) -> float:
        return values[min(len(values) - 1, int(q * len(values)))] if values else 0

    q50, q75, q90 = quantile(0.5), quantile(0.75), quantile(0.9)
    cells = []
    for (j, i), n in counts.items():
        # Share of cells with fewer incidents → level: bottom half 1, then 2, 3, top tenth 4.
        rank = bisect.bisect_left(values, n) / len(values)
        level = 1 if rank < 0.5 else 2 if rank < 0.75 else 3 if rank < 0.9 else 4
        cells.append({
            "south": round(south + j * dlat, 6), "west": round(west + i * dlng, 6),
            "north": round(south + (j + 1) * dlat, 6), "east": round(west + (i + 1) * dlng, 6),
            "count": n, "level": level,
            "top": cats.get((j, i), Counter()).most_common(3),
        })
    return {
        "box": {"south": south, "west": west, "north": north, "east": east},
        "cell_m": cell_m,
        "cells": cells,
        "total": sum(values),
        "thresholds": [q50, q75, q90],
        "month": month,
        "source": source,
        "partial": partial,
    }
