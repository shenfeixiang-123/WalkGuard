"""The best-lit walking route, found on the same street data the lighting score uses.

Once the map tiles around the routes are loaded (see lighting.py), their streets form a walking
network: junctions are shared OpenStreetMap nodes (identical coordinates). A shortest-path search
then weighs every metre by how well lit it is, so the route prefers lit streets and only takes a
dark or unknown stretch when the detour would be much longer.
"""
from __future__ import annotations

import heapq
import math
from collections import defaultdict
from typing import Iterable, Sequence

from .geo import Point, haversine

# Cost per metre by lighting class (1.0 = a lit street).
WEIGHT = {"lit": 1.0, "likely": 1.12, "unknown": 1.7, "dark": 3.0}
NOT_WALKABLE = {
    "motorway", "motorway_link", "construction", "proposed", "raceway", "bus_guideway", "escape", "abandoned",
    "disused", "busway",
}
SNAP_M = 150.0        # start / end must be this close to a street in the data
MAX_DETOUR = 1.6      # no more than 60 % longer than the shortest route shown


def _key(p: Sequence[float]) -> tuple[float, float]:
    return round(p[0], 6), round(p[1], 6)


class WalkGraph:
    def __init__(self, ways: Iterable[dict], classify):
        self.adj: dict[tuple, list[tuple[tuple, float, float]]] = defaultdict(list)  # node → (next, metres, cost)
        for way in ways:
            tags = way.get("tags") or {}
            if tags.get("highway") in NOT_WALKABLE or tags.get("foot") == "no" or tags.get("access") in ("private", "no"):
                continue
            weight = WEIGHT[classify(tags)]
            pts = [_key(p) for p in way.get("geometry") or []]
            for a, b in zip(pts, pts[1:]):
                if a == b:
                    continue
                d = haversine(a, b)
                self.adj[a].append((b, d, d * weight))
                self.adj[b].append((a, d, d * weight))

    def nearest(self, p: Point) -> tuple[tuple, float] | None:
        best, best_d = None, math.inf
        for node in self.adj:
            if abs(node[0] - p[0]) > 0.003 or abs(node[1] - p[1]) > 0.005:
                continue
            d = haversine(node, p)
            if d < best_d:
                best, best_d = node, d
        return (best, best_d) if best is not None else None

    def best_lit_path(self, start: tuple, goal: tuple) -> tuple[list[tuple], float] | None:
        """A* on lighting-weighted cost (straight-line distance is an admissible estimate)."""
        dist = {start: 0.0}
        metres = {start: 0.0}
        prev: dict[tuple, tuple] = {}
        heap = [(haversine(start, goal), 0.0, start)]
        while heap:
            _, cost, node = heapq.heappop(heap)
            if node == goal:
                path = [node]
                while node in prev:
                    node = prev[node]
                    path.append(node)
                return path[::-1], metres[goal]
            if cost > dist.get(node, math.inf):
                continue
            for nxt, d, c in self.adj[node]:
                nc = cost + c
                if nc < dist.get(nxt, math.inf):
                    dist[nxt], metres[nxt], prev[nxt] = nc, metres[node] + d, node
                    heapq.heappush(heap, (nc + haversine(nxt, goal), nc, nxt))
        return None


def best_lit_route(ways: Iterable[dict], classify, origin: Point, dest: Point, shortest_m: float | None) -> dict | None:
    """{points, distance_m} of the best-lit walk from origin to dest, or None if the data can't connect them."""
    graph = WalkGraph(ways, classify)
    if not graph.adj:
        return None
    a, b = graph.nearest(origin), graph.nearest(dest)
    if not a or not b or a[1] > SNAP_M or b[1] > SNAP_M:
        return None
    found = graph.best_lit_path(a[0], b[0])
    if not found:
        return None
    path, metres = found
    points = [origin, *path, dest]
    distance = metres + a[1] + b[1]
    if shortest_m and distance > MAX_DETOUR * shortest_m:
        return None
    return {"points": [[round(lat, 6), round(lng, 6)] for lat, lng in points], "distance_m": distance}
