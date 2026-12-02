"""Lost-contact detection, low-battery notices, lit routes, lighting scores and safety points (offline)."""
from datetime import datetime, timedelta, timezone

import pytest

from app import repo, safety
from app.db import SCHEMA_PATH, SCHEMA_VERSION, connect, init_db
from app.seed import seed
from app.services import external, lighting, routing
from app.services.external import ExternalError

CAMPUS = (52.4508, -1.9305)
HOME = (52.4405, -1.9385)


@pytest.fixture()
def conn():
    c = connect(":memory:")
    init_db(c)
    seed(c)
    yield c
    c.close()


@pytest.fixture()
def offline(monkeypatch):
    def down(*_a, **_k):
        raise ExternalError("offline")

    monkeypatch.setattr(external, "_request", down)


def _emily(conn):
    return conn.execute("SELECT id FROM users WHERE email = 'emily@bham.ac.uk'").fetchone()["id"]


def _start(conn, user_id, kind="safety"):
    return repo.start_trip(conn, user_id, {
        "origin": {"label": "Campus", "lat": CAMPUS[0], "lng": CAMPUS[1]},
        "dest": {"label": "Home", "lat": HOME[0], "lng": HOME[1]},
        "route_kind": kind, "points": [list(CAMPUS), [52.446, -1.934], list(HOME)],
        "distance_m": 1500, "duration_s": 1100,
    })


def _ago(seconds):
    return (datetime.now(timezone.utc) - timedelta(seconds=seconds)).isoformat(timespec="seconds")


# ---------------------------------------------------------------- schema upgrade
def test_v4_database_upgrades_keeping_trips_and_alerts():
    old_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    old_sql = old_sql.replace("('safety', 'main', 'fastest', 'lit')", "('safety', 'main', 'fastest')")
    old_sql = old_sql.replace("('sos', 'no_response', 'lost_contact')", "('sos', 'no_response')")
    for col in ("last_seen_at     TEXT,", "battery_level    REAL,", "battery_charging INTEGER,", "battery_low_at   TEXT,"):
        old_sql = old_sql.replace("    " + col + "\n", "", 1)
    old_sql = old_sql.replace("    ended_at       TEXT,\n    lost_alerted_at  TEXT\n", "    ended_at       TEXT\n")
    old_sql = old_sql.replace("    resolved_at  TEXT,\n    battery_level REAL,      -- last known battery when the alert was raised (lost contact)\n"
                              "    last_seen_at  TEXT       -- last time the phone was heard from (lost contact)\n", "    resolved_at  TEXT\n")
    assert "'lit'" not in old_sql and "battery_low_at" not in old_sql and "last_seen_at" not in old_sql
    db = connect(":memory:")
    db.executescript(old_sql)
    db.execute("PRAGMA user_version = 4")
    seed(db)
    emily = _emily(db)
    cur = db.execute(
        "INSERT INTO trips (user_id, origin_label, dest_label, route_kind, status, started_at) "
        "VALUES (?, 'Campus', 'Home', 'safety', 'active', 'x')", (emily,))
    trip = {"id": cur.lastrowid}
    db.execute("INSERT INTO locations (trip_id, lat, lng, recorded_at) VALUES (?, 1, 1, 'x')", (trip["id"],))
    db.execute("INSERT INTO alerts (user_id, trip_id, kind, created_at) VALUES (?, ?, 'sos', 'x')", (emily, trip["id"]))
    db.commit()

    init_db(db)
    assert db.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
    assert repo.get_trip(db, trip["id"])["origin_label"] == "Campus"              # rows kept
    assert db.execute("SELECT COUNT(*) FROM locations WHERE trip_id = ?", (trip["id"],)).fetchone()[0] == 1
    assert db.execute("SELECT kind FROM alerts").fetchone()[0] == "sos"
    lit = _start(db, emily, kind="lit")                                              # new values allowed
    db.execute("INSERT INTO alerts (user_id, trip_id, kind, created_at) VALUES (?, ?, 'lost_contact', 'x')", (emily, lit["id"]))
    assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    names = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type = 'index'")}
    assert {"idx_trips_user", "idx_alerts_user"} <= names
    db.close()


# ---------------------------------------------------------------- lost contact
def test_silent_phone_raises_one_lost_contact_alert(conn):
    emily = _emily(conn)
    trip = _start(conn, emily)
    assert safety.note_phone(conn, trip, 0.4, False) is False
    assert safety.detect_lost(conn) == 0                                  # just heard from it
    conn.execute("UPDATE trips SET last_seen_at = ? WHERE id = ?", (_ago(200), trip["id"]))
    conn.execute("UPDATE locations SET recorded_at = ? WHERE trip_id = ?", (_ago(200), trip["id"]))
    conn.commit()
    assert safety.detect_lost(conn) == 1
    alert = safety.my_alert(conn, emily)
    assert alert["kind"] == "lost_contact" and alert["battery_level"] == 0.4 and alert["last_seen_at"]
    assert alert["lat"] == CAMPUS[0] and alert["deliveries"]               # contacts told, with the last place
    assert safety.detect_lost(conn) == 0                                  # not twice for the same silence


def test_lost_contact_ignores_demo_walker_and_stale_trips(conn):
    emily = _emily(conn)
    trip = _start(conn, emily)
    conn.execute("UPDATE trips SET last_seen_at = ? WHERE id = ?", (_ago(3 * 3600), trip["id"]))
    conn.execute("UPDATE locations SET recorded_at = ? WHERE trip_id = ?", (_ago(3 * 3600), trip["id"]))
    alex_trip = conn.execute("SELECT t.id FROM trips t JOIN users u ON u.id = t.user_id WHERE u.email = 'alex@bham.ac.uk'").fetchone()
    if alex_trip:
        conn.execute("UPDATE trips SET last_seen_at = ? WHERE id = ?", (_ago(600), alex_trip["id"]))
    conn.commit()
    assert safety.detect_lost(conn) == 0


def test_demo_lose_contact(conn):
    emily = _emily(conn)
    trip = _start(conn, emily)
    alert = safety.demo_lose_contact(conn, trip)
    assert alert and alert["kind"] == "lost_contact"
    # An SOS already out is not doubled up with a lost-contact alert.
    safety.resolve_alert(conn, emily, alert["id"])
    safety.sos(conn, emily, None, None, False)
    assert safety.demo_lose_contact(conn, trip) is None
    assert safety.my_alert(conn, emily)["kind"] == "sos"


# ---------------------------------------------------------------- battery
def test_low_battery_tells_contacts_once(conn):
    emily = _emily(conn)
    mum = conn.execute("SELECT id FROM users WHERE email = 'mum@bham.ac.uk'").fetchone()["id"]
    trip = _start(conn, emily)
    assert safety.note_phone(conn, trip, 0.5, False) is False
    assert safety.note_phone(conn, trip, 0.1, True) is False             # charging: fine
    assert safety.battery_notices(conn, mum) == []
    assert safety.note_phone(conn, trip, 0.12, False) is True            # crossed: tell them
    assert safety.note_phone(conn, trip, 0.11, False) is False           # only once
    notices = safety.battery_notices(conn, mum)
    assert len(notices) == 1 and notices[0]["battery_level"] == 0.11 and notices[0]["person"]["id"] == emily
    repo.end_trip(conn, emily, trip["id"], "arrived")
    assert safety.battery_notices(conn, mum) == []                       # over when the trip ends


# ---------------------------------------------------------------- lighting & safety points
def test_classify_streets():
    assert lighting.classify({"highway": "residential", "lit": "yes"}) == "lit"
    assert lighting.classify({"highway": "path", "lit": "no"}) == "dark"
    assert lighting.classify({"highway": "primary"}) == "likely"
    assert lighting.classify({"highway": "footway", "footway": "sidewalk"}) == "likely"
    assert lighting.classify({"highway": "path"}) == "unknown"
    assert lighting.classify({"highway": "footway", "lit": "Mo-Su 16:00-01:00"}) == "lit"


def test_score_route_and_safety_points(monkeypatch, conn):
    route = [(52.4500, -1.9300), (52.4500, -1.9250), (52.4470, -1.9250)]
    ways = [
        {"id": 1, "tags": {"highway": "residential", "lit": "yes"}, "geometry": [(52.45001, -1.9305), (52.45001, -1.9248)]},
        {"id": 2, "tags": {"highway": "path", "lit": "no"}, "geometry": [(52.4501, -1.92505), (52.4468, -1.92505)]},
    ]
    places = [
        {"id": "n1", "lat": 52.4502, "lng": -1.9270, "tags": {"shop": "convenience", "opening_hours": "24/7", "name": "Tesco Express"}},
        {"id": "n2", "lat": 52.4480, "lng": -1.9240, "tags": {"amenity": "police", "name": "Selly Oak Police"}},
        {"id": "n3", "lat": 52.47, "lng": -1.90, "tags": {"amenity": "police"}},                         # too far
        {"id": "n4", "lat": 52.4501, "lng": -1.9280, "tags": {"shop": "bakery"}},                         # not 24/7
        {"id": "n5", "lat": 52.4501, "lng": -1.9282, "tags": {"amenity": "laundry", "opening_hours": "24/7"}},  # not useful
        {"id": "n6", "lat": 52.4499, "lng": -1.9260, "tags": {"amenity": "hospital", "name": "Dental Hospital"}},  # no A&E
    ]
    # The same way in two tiles counts once; a tile that didn't arrive makes the result "partial".
    tiles = {(1, 1): {"ways": ways, "places": places[:2]}, (1, 2): {"ways": ways[:1], "places": places[2:]}}
    monkeypatch.setattr(external, "overpass_tiles", lambda *_a, **_k: (tiles, [(9, 9)]))
    out = lighting.route_insights(conn, [{"id": "r0", "points": [list(p) for p in route]}])
    assert out["source"] == "osm" and out["partial"] is True
    light = out["routes"]["r0"]["lighting"]
    assert light["lit"] > 40 and light["dark"] > 40 and light["score"] == light["lit"] + light["likely"]
    assert [s["cls"] for s in light["segments"]] == ["lit", "dark"]
    points = out["routes"]["r0"]["safety_points"]
    ids = [p["id"] for p in points]
    assert "n1" in ids and "n2" in ids and not {"n3", "n4", "n5", "n6"} & set(ids)
    assert ids.index("n1") < ids.index("n2")                                 # in walking order
    assert "uob-security" in ids                                             # route starts on campus


def test_insights_offline_are_labelled_demo(conn, offline, monkeypatch):
    monkeypatch.setattr(external, "_bundle", {})  # pretend there is no bundled demo-area data
    out = lighting.route_insights(conn, [{"id": "a", "points": [list(CAMPUS), list(HOME)]}], deadline_s=5)
    assert out["source"] == "demo"
    light = out["routes"]["a"]["lighting"]
    assert light["lit"] + light["likely"] + light["dark"] + light["unknown"] in (99, 100, 101)
    assert light["segments"]
    assert lighting.route_insights(conn, [{"id": "a", "points": [list(CAMPUS), list(HOME)]}], deadline_s=5) == out  # stable


def test_tiles_cache_and_bundle(conn, monkeypatch):
    tile = external.tile_of(*CAMPUS)
    s, w, n, e = external.tile_bbox(tile)
    assert s <= CAMPUS[0] < n and w <= CAMPUS[1] < e
    assert len(external.tiles_for_box(52.44, -1.94, 52.451, -1.93)) == 4
    monkeypatch.setattr(external, "_bundle", {f"{tile[0]}:{tile[1]}": {"ways": [], "places": []}})
    calls = []
    monkeypatch.setattr(external, "fetch_tile", lambda t, *_a: calls.append(t) or {"ways": [], "places": [{"id": "x", "lat": 0, "lng": 0, "tags": {}}]})
    have, missing = external.overpass_tiles(conn, [tile, (0, 0)], deadline_s=5)
    assert tile in have and missing == [] and calls == [(0, 0)]                 # bundled tile not fetched
    assert external.cached_tile(conn, (0, 0))["places"][0]["id"] == "x"        # saved for next time
    external.overpass_tiles(conn, [(0, 0)])
    assert calls == [(0, 0)]                                                    # served from the cache


def test_security_lodge_on_campus_gets_the_24h_number():
    route = [CAMPUS, HOME]
    lodge = {"id": "w5", "lat": CAMPUS[0] + 0.001, "lng": CAMPUS[1], "tags": {"name": "Security Lodge"}}
    elsewhere = {"id": "w6", "lat": 52.47, "lng": -1.89, "tags": {"name": "Acme Security", "office": "company"}}
    pts = lighting.safety_points(route, [lodge, elsewhere])
    assert [p["id"] for p in pts] == ["w5"] and pts[0]["type"] == "security" and pts[0]["phone_label"] == "0121 414 4444"


def _grid_ways():
    """A little street grid: a dark direct path, and a slightly longer lit way round."""
    a, b, c, d = (52.4500, -1.9300), (52.4500, -1.9250), (52.4470, -1.9250), (52.4470, -1.9300)
    return [
        {"id": 1, "tags": {"highway": "path", "lit": "no"}, "geometry": [a, (52.4485, -1.9275), c]},      # dark diagonal
        {"id": 2, "tags": {"highway": "residential", "lit": "yes"}, "geometry": [a, b]},
        {"id": 3, "tags": {"highway": "residential", "lit": "yes"}, "geometry": [b, c]},
        {"id": 4, "tags": {"highway": "path"}, "geometry": [a, d]},
        {"id": 5, "tags": {"highway": "motorway", "lit": "yes"}, "geometry": [d, c]},                    # not walkable
    ]


def test_best_lit_route_prefers_lit_streets():
    from app.services.litroute import best_lit_route

    ways = _grid_ways()
    route = best_lit_route(ways, lighting.classify, (52.4500, -1.9300), (52.4470, -1.9250), shortest_m=500)
    assert route and [52.45, -1.925] in route["points"]                  # goes round by the lit streets
    assert best_lit_route(ways, lighting.classify, (52.4500, -1.9300), (52.4470, -1.9250), shortest_m=200) is None  # too long
    assert best_lit_route(ways, lighting.classify, (52.50, -1.80), (52.4470, -1.9250), shortest_m=None) is None    # off the data


def test_insights_add_the_lit_route_once_streets_are_loaded(conn, monkeypatch, offline):
    origin, dest = (52.4500, -1.9300), (52.4470, -1.9250)
    monkeypatch.setattr(external, "overpass_tiles", lambda *_a, **_k: ({(1, 1): {"ways": _grid_ways(), "places": []}}, []))
    dark = {"id": "r0", "points": [list(origin), [52.4485, -1.9275], list(dest)]}
    out = lighting.route_insights(conn, [dark], origin=origin, dest=dest)
    lit = out["lit_route"]
    assert lit["kind"] == "lit" and lit["id"] == "lit" and lit["duration_s"] > 0
    assert out["routes"]["lit"]["lighting"]["score"] > out["routes"]["r0"]["lighting"]["score"]
    # When a route already shown is the best-lit one, it is flagged instead of adding a card.
    lit_shown = {"id": "r1", "points": lit["points"]}
    out = lighting.route_insights(conn, [dark, lit_shown], origin=origin, dest=dest)
    assert "lit_route" not in out and out["lit_pick"] == "r1"
    # Planning itself no longer waits for a lit route.
    plan = routing.plan_routes(conn, CAMPUS, HOME)
    assert "lit" not in [r["kind"] for r in plan["routes"]]
    trip = _start(conn, _emily(conn), kind="lit")
    assert trip["route_kind"] == "lit"


def test_polyline6_decoding():
    assert external.decode_polyline6("_izlhA~rlgdF_{geC~ywl@_kwzCn`{nI") == [(38.5, -120.2), (40.7, -120.95), (43.252, -126.453)]


def test_unstaffed_24h_shops_are_not_safety_points():
    from app.services.lighting import _place_type
    assert _place_type({"shop": "laundry", "opening_hours": "24/7", "name": "Maple Bank Laundry"}) is None
    assert _place_type({"shop": "car_wash", "opening_hours": "24/7"}) is None
    assert _place_type({"shop": "convenience", "opening_hours": "24/7"}) == "open24"
