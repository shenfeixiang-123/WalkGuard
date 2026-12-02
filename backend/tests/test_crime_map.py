"""Crime heat map grid (offline)."""
import pytest

from app.db import connect, init_db
from app.services import crime_map, external
from app.services.external import ExternalError

BOX = (51.478, -0.160, 51.512, -0.115)  # Battersea → Strand


@pytest.fixture()
def conn():
    c = connect(":memory:")
    init_db(c)
    yield c
    c.close()


def test_tiles_cover_the_box():
    tiles = crime_map._tiles(*BOX)
    assert len(tiles) >= 4
    assert min(p[0] for t in tiles for p in t) == pytest.approx(BOX[0])
    assert max(p[1] for t in tiles for p in t) == pytest.approx(BOX[3])


def test_huge_box_is_clamped():
    s, w, n, e = crime_map._clamp_box(51.0, -1.0, 52.0, 1.0)
    assert n - s == pytest.approx(crime_map.MAX_SPAN_DEG)
    assert (s + n) / 2 == pytest.approx(51.5)


def test_offline_demo_grid(conn, monkeypatch):
    monkeypatch.setattr(external, "_request", lambda *a, **k: (_ for _ in ()).throw(ExternalError("offline")))
    grid = crime_map.crime_grid(conn, *BOX)
    assert grid["source"] == "demo" and grid["cells"] and grid["total"] > 0
    assert {c["level"] for c in grid["cells"]} <= {1, 2, 3, 4}
    assert crime_map.crime_grid(conn, *BOX)["cells"] == grid["cells"]  # stable


def test_real_shaped_grid_and_cache(conn, monkeypatch):
    calls = []
    hotspot = (51.5100, -0.1200)

    def fake(method, url, data=None, **kw):
        calls.append(data["poly"])
        lat0 = float(data["poly"].split(":")[0].split(",")[0])
        lng0 = float(data["poly"].split(":")[0].split(",")[1])
        rows = [{"month": "2026-09", "category": "other-theft",
                 "location": {"latitude": str(lat0 + 0.001), "longitude": str(lng0 + 0.001)}}]
        # 40 incidents at the hotspot, returned only by the tile that contains it
        pts = [tuple(map(float, p.split(","))) for p in data["poly"].split(":")]
        if min(p[0] for p in pts) <= hotspot[0] < max(p[0] for p in pts) and min(p[1] for p in pts) <= hotspot[1] < max(p[1] for p in pts):
            rows += [{"month": "2026-09", "category": "violent-crime",
                      "location": {"latitude": str(hotspot[0]), "longitude": str(hotspot[1])}}] * 40
        return rows

    monkeypatch.setattr(external, "_request", fake)
    grid = crime_map.crime_grid(conn, *BOX)
    assert grid["source"] == "police.uk" and grid["month"] == "2026-09" and not grid["partial"]
    top = max(grid["cells"], key=lambda c: c["count"])
    assert top["count"] == 40 and top["level"] == 4 and top["top"][0] == ["violent-crime", 40] or top["top"][0] == ("violent-crime", 40)
    assert top["south"] <= hotspot[0] < top["north"] and top["west"] <= hotspot[1] < top["east"]
    n = len(calls)
    crime_map.crime_grid(conn, *BOX)
    assert len(calls) == n  # all tiles served from cache the second time


def test_partial_failure_is_flagged(conn, monkeypatch):
    state = {"i": 0}

    def flaky(method, url, data=None, **kw):
        state["i"] += 1
        if state["i"] % 2:
            raise ExternalError("busy")
        return []

    monkeypatch.setattr(external, "_request", flaky)
    grid = crime_map.crime_grid(conn, *BOX)
    assert grid["source"] == "police.uk" and grid["partial"] is True
