"""Small geometry helpers for walking routes (no third-party packages).

Points are (lat, lng) tuples in degrees; distances are metres. Over a few
kilometres an equirectangular projection is accurate to well under 1 %.
"""
from __future__ import annotations

import math
from typing import Iterable, Sequence

EARTH_R = 6_371_000.0
Point = tuple[float, float]


def haversine(a: Point, b: Point) -> float:
    lat1, lng1, lat2, lng2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
    return 2 * EARTH_R * math.asin(math.sqrt(h))


def path_length(points: Sequence[Point]) -> float:
    return sum(haversine(points[i], points[i + 1]) for i in range(len(points) - 1))


def _xy(p: Point, lat0: float) -> tuple[float, float]:
    """Project to local metres around latitude lat0."""
    return (math.radians(p[1]) * EARTH_R * math.cos(math.radians(lat0)), math.radians(p[0]) * EARTH_R)


def _to_ll(x: float, y: float, lat0: float) -> Point:
    return (math.degrees(y / EARTH_R), math.degrees(x / (EARTH_R * math.cos(math.radians(lat0)))))


def project_on_path(points: Sequence[Point], p: Point) -> tuple[float, float]:
    """Return (distance along the path to the closest point, distance from the path) in metres."""
    if len(points) < 2:
        return 0.0, haversine(points[0], p) if points else 0.0
    lat0 = p[0]
    px, py = _xy(p, lat0)
    best_off, best_along, walked = math.inf, 0.0, 0.0
    for i in range(len(points) - 1):
        ax, ay = _xy(points[i], lat0)
        bx, by = _xy(points[i + 1], lat0)
        dx, dy = bx - ax, by - ay
        seg = math.hypot(dx, dy)
        t = 0.0 if seg == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (seg * seg)))
        off = math.hypot(px - (ax + t * dx), py - (ay + t * dy))
        if off < best_off:
            best_off, best_along = off, walked + t * seg
        walked += seg
    return best_along, best_off


def point_at(points: Sequence[Point], distance: float) -> Point:
    """The point `distance` metres along the path (clamped to its ends)."""
    if distance <= 0:
        return points[0]
    walked = 0.0
    for i in range(len(points) - 1):
        seg = haversine(points[i], points[i + 1])
        if walked + seg >= distance and seg > 0:
            t = (distance - walked) / seg
            return (points[i][0] + t * (points[i + 1][0] - points[i][0]), points[i][1] + t * (points[i + 1][1] - points[i][1]))
        walked += seg
    return points[-1]


def simplify(points: Sequence[Point], max_points: int = 24) -> list[Point]:
    """Evenly resample a path to at most `max_points` points (keeps both ends)."""
    if len(points) <= max_points:
        return list(points)
    total = path_length(points)
    return [point_at(points, total * i / (max_points - 1)) for i in range(max_points)]


def corridor(points: Sequence[Point], width_m: float = 60.0, max_points: int = 20) -> list[Point]:
    """A polygon around the path: offset left on the way out, right on the way back."""
    pts = simplify(points, max_points)
    if len(pts) < 2:
        return []
    lat0 = pts[0][0]
    xy = [_xy(p, lat0) for p in pts]
    left, right = [], []
    for i, (x, y) in enumerate(xy):
        ax, ay = xy[max(i - 1, 0)]
        bx, by = xy[min(i + 1, len(xy) - 1)]
        dx, dy = bx - ax, by - ay
        n = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / n * width_m, dx / n * width_m
        left.append(_to_ll(x + nx, y + ny, lat0))
        right.append(_to_ll(x - nx, y - ny, lat0))
    return left + right[::-1]


def count_near(points: Sequence[Point], spots: Iterable[Point], within_m: float = 60.0) -> int:
    pts = simplify(points, 80)
    return sum(1 for s in spots if project_on_path(pts, s)[1] <= within_m)


def offset_midpoint(a: Point, b: Point, fraction: float) -> Point:
    """A point beside the a→b midpoint, `fraction` of the a–b distance to the left (negative = right)."""
    lat0 = (a[0] + b[0]) / 2
    ax, ay = _xy(a, lat0)
    bx, by = _xy(b, lat0)
    mx, my = (ax + bx) / 2, (ay + by) / 2
    dx, dy = bx - ax, by - ay
    return _to_ll(mx - dy * fraction, my + dx * fraction, lat0)
