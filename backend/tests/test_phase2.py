"""Phase 2: route planning, Companion Mode trips, feedback, weather — all offline."""
import pytest

from app import repo
from app.db import connect, init_db
from app.seed import seed
from app.services import external, routing, weather
from app.services.external import ExternalError
from app.services.geo import haversine, path_length, point_at

CAMPUS = (51.5115, -0.1160)
HOME = (51.4790, -0.1580)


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


def test_offline_plan_falls_back_to_demo(conn, offline):
    plan = routing.plan_routes(conn, CAMPUS, HOME)
    assert plan["route_source"] == "demo" and plan["crime_source"] == "demo"
    kinds = [r["kind"] for r in plan["routes"]]
    assert kinds[0] == "safety" and plan["routes"][0]["recommended"] is True
    assert len(plan["routes"]) == 3
    for r in plan["routes"]:
        assert r["points"][0] == [CAMPUS[0], CAMPUS[1]] and r["points"][-1] == [HOME[0], HOME[1]]
        assert r["distance_m"] > haversine(CAMPUS, HOME)
    # Same input → same demo scores (stable for demos).
    assert routing.plan_routes(conn, CAMPUS, HOME)["routes"] == plan["routes"]


def test_ranking_with_real_shaped_data(conn, monkeypatch):
    short = {"points": [CAMPUS, (51.495, -0.137), HOME], "distance_m": 4700, "duration_s": 3400}
    long_ = {"points": [CAMPUS, (51.50, -0.15), HOME], "distance_m": 5200, "duration_s": 3800}
    monkeypatch.setattr(external, "osrm_foot", lambda *_a, **_k: [dict(short), dict(long_)])

    def crimes(_conn, polygon):
        # Lots of incidents along the short route's corner, few on the long one.
        return {"month": "2026-09", "spots": [(51.495, -0.137)] * 30 + [(51.50, -0.15)] * 3, "categories": {}}

    monkeypatch.setattr(external, "police_crimes", crimes)
    monkeypatch.setattr(external, "valhalla_lit_route", lambda *_a: (_ for _ in ()).throw(ExternalError("offline")))
    plan = routing.plan_routes(conn, CAMPUS, HOME)
    assert plan["crime_source"] == "police.uk" and plan["crime_month"] == "2026-09"
    safety, fastest = plan["routes"][0], plan["routes"][1]
    assert safety["kind"] == "safety" and safety["distance_m"] == 5200 and safety["crimes"] == 3
    assert fastest["kind"] == "fastest" and fastest["crimes"] == 30 and fastest["crime_level"] == "high"


def test_trip_lifecycle(conn):
    points = [CAMPUS, (51.495, -0.137), HOME]
    total = path_length(points)
    trip = repo.start_trip(conn, 1, {
        "origin": {"label": "Strand Campus, KCL", "lat": CAMPUS[0], "lng": CAMPUS[1]},
        "dest": {"label": "Home", "lat": HOME[0], "lng": HOME[1]},
        "route_kind": "safety", "points": [list(p) for p in points], "distance_m": total, "duration_s": total / 1.35,
    })
    assert trip["status"] == "active" and trip["progress"]["fraction"] == 0
    assert repo.active_trip(conn, 1)["id"] == trip["id"]

    # Fei shares with Mum (contact, can view) but not with Chen.
    assert repo.can_view_trip(conn, 2, trip) and not repo.can_view_trip(conn, 4, trip)
    assert any(i["sharing"] for i in repo.sharing_incoming(conn, 2))

    half = point_at(points, total / 2)
    moved = repo.add_location(conn, 1, trip["id"], {"lat": half[0], "lng": half[1], "speed_mps": 1.4})
    assert 0.45 < moved["progress"]["fraction"] < 0.55
    assert abs(moved["progress"]["remaining_m"] - total / 2) < 30

    with pytest.raises(repo.Forbidden):
        repo.add_location(conn, 2, trip["id"], {"lat": half[0], "lng": half[1]})  # Mum can't post Fei's location

    ended = repo.end_trip(conn, 1, trip["id"], "arrived")
    assert ended["status"] == "arrived" and ended["ended_at"]
    assert not repo.can_view_trip(conn, 2, ended)  # sharing stops when the trip ends
    rated = repo.save_feedback(conn, 1, trip["id"], 5, ["street_light"])
    assert rated["rating"] == 5
    with pytest.raises(repo.Forbidden):
        repo.add_location(conn, 1, trip["id"], {"lat": 0, "lng": 0})


def test_starting_a_trip_closes_the_previous_one(conn):
    data = {
        "origin": {"label": "A", "lat": CAMPUS[0], "lng": CAMPUS[1]}, "dest": {"label": "B", "lat": HOME[0], "lng": HOME[1]},
        "route_kind": "fastest", "points": [list(CAMPUS), list(HOME)], "distance_m": 4600, "duration_s": 3400,
    }
    first = repo.start_trip(conn, 1, data)
    second = repo.start_trip(conn, 1, data)
    assert repo.get_trip(conn, first["id"])["status"] == "ended" and second["status"] == "active"


def test_weather_falls_back_and_parses(conn, offline, monkeypatch):
    assert weather.weather(conn, *HOME)["demo"] is True
    sample = {
        "current": {"time": "2026-11-20T18:00", "temperature_2m": 7.6, "weather_code": 3, "wind_speed_10m": 12},
        "hourly": {"time": ["2026-11-20T18:00", "2026-11-20T19:00"], "weather_code": [3, 63], "wind_speed_10m": [12, 14]},
    }
    monkeypatch.setattr(external, "open_meteo", lambda *_a: sample)
    w = weather.weather(conn, *HOME)
    assert w == {"summary": "light_rain", "from": "2026-11-20T19:00:00+00:00", "temperature_c": 8,
                 "warning": "light_rain", "demo": False}


def test_place_cache(conn, monkeypatch):
    calls = []

    def fake(method, url, **kw):
        calls.append(url)
        return [{"name": "Vauxhall", "display_name": "Vauxhall, London", "lat": "51.486", "lon": "-0.123"}]

    monkeypatch.setattr(external, "_request", fake)
    assert external.nominatim_search(conn, "Vauxhall")[0]["label"] == "Vauxhall"
    external.nominatim_search(conn, "  vauxhall ")
    assert len(calls) == 1  # second call served from api_cache


def test_forecast_fallback_and_parsing(conn, offline, monkeypatch):
    demo = weather.forecast(conn, *HOME)
    assert demo["demo"] is True and len(demo["hourly"]) == 13 and len(demo["daily"]) == 3
    assert demo["warning"]["kind"] == "light_rain"

    from datetime import datetime, timedelta, timezone
    base = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0) - timedelta(hours=2)
    times = [(base + timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M") for i in range(30)]
    sample = {
        "current": {"temperature_2m": 7.4, "apparent_temperature": 4.6, "weather_code": 3, "wind_speed_10m": 14, "is_day": 0},
        "hourly": {"time": times, "temperature_2m": [7.0] * 30, "weather_code": [3] * 5 + [61] + [3] * 24,
                   "precipitation_probability": [20] * 30, "wind_speed_10m": [12] * 30, "is_day": [0] * 30},
        "daily": {"time": ["2026-11-20", "2026-11-21", "2026-11-22"], "weather_code": [61, 3, 0],
                  "temperature_2m_max": [10.2, 9, 8], "temperature_2m_min": [4, 3.6, 2],
                  "precipitation_probability_max": [80, 20, 5],
                  "sunrise": ["2026-11-20T07:20"] * 3, "sunset": ["2026-11-20T16:01"] * 3},
    }
    monkeypatch.setattr(external, "open_meteo_forecast", lambda *_a: sample)
    f = weather.forecast(conn, *HOME)
    assert f["demo"] is False and f["current"] == {"temp": 7, "feels_like": 5, "kind": "cloudy", "wind": 14, "is_day": False}
    assert len(f["hourly"]) == 13 and f["hourly"][0]["time"] >= base.isoformat()
    assert f["warning"]["kind"] == "light_rain"            # the hour with code 61, three hours from now
    assert f["daily"][0] == {"date": "2026-11-20", "kind": "light_rain", "max": 10, "min": 4, "precip_prob": 80,
                             "sunrise": "2026-11-20T07:20:00+00:00", "sunset": "2026-11-20T16:01:00+00:00"}


def test_reverse_geocode_label_and_cache(conn, monkeypatch):
    calls = []

    def fake(method, url, **kw):
        calls.append(url)
        return {"display_name": "12, Lavender Hill, Battersea, London, SW11 5RN, United Kingdom",
                "address": {"road": "Lavender Hill", "suburb": "Battersea", "postcode": "SW11 5RN"}}

    monkeypatch.setattr(external, "_request", fake)
    r = external.nominatim_reverse(conn, 51.4640, -0.1630)
    assert r["label"] == "Lavender Hill, Battersea SW11"
    external.nominatim_reverse(conn, 51.46401, -0.16302)  # same 4-dp key → cached
    assert len(calls) == 1
