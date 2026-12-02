"""Phase 3: safety checks, escalation, SOS and the contact's watch view."""
from datetime import datetime, timedelta, timezone

import pytest

from app import repo, safety
from app.db import connect, init_db
from app.seed import seed
from app.services.geo import path_length, point_at

CAMPUS, HOME = (51.5115, -0.1160), (51.4790, -0.1580)
POINTS = [CAMPUS, (51.495, -0.137), HOME]
FEI, MUM, ALEX, CHEN = 1, 2, 3, 4


@pytest.fixture()
def conn():
    c = connect(":memory:")
    init_db(c)
    seed(c)
    yield c
    c.close()


@pytest.fixture()
def trip(conn):
    total = path_length(POINTS)
    return repo.start_trip(conn, FEI, {
        "origin": {"label": "Campus", "lat": CAMPUS[0], "lng": CAMPUS[1]},
        "dest": {"label": "Home", "lat": HOME[0], "lng": HOME[1]},
        "route_kind": "safety", "points": [list(p) for p in POINTS], "distance_m": total, "duration_s": total / 1.35,
    })


def ago(seconds):
    return (datetime.now(timezone.utc) - timedelta(seconds=seconds)).isoformat(timespec="seconds")


def move(conn, trip, point, **extra):
    fix = {"lat": point[0], "lng": point[1], **extra}
    t = repo.add_location(conn, FEI, trip["id"], fix)
    return safety.check_location(conn, t, fix)


def test_walking_normally_raises_nothing(conn, trip):
    total = path_length(POINTS)
    for f in (0.1, 0.2, 0.3):
        assert move(conn, trip, point_at(POINTS, total * f), speed_mps=1.4) is None


def test_off_route_and_cooldown(conn, trip):
    check = move(conn, trip, (51.505, -0.100))  # well east of the route
    assert check["trigger"] == "off_route" and check["response"] is None
    assert move(conn, trip, (51.505, -0.100))["id"] == check["id"]  # same open check, not a new one
    safety.respond_check(conn, FEI, check["id"], "ok")
    assert move(conn, trip, (51.505, -0.101)) is None  # cooldown


def test_vehicle_speed_but_not_in_demo(conn, trip):
    p = point_at(POINTS, 500)
    assert move(conn, trip, p, speed_mps=12, demo=True) is None
    assert move(conn, trip, p, speed_mps=12)["trigger"] == "speed"


def test_stopped_detection(conn, trip):
    p = point_at(POINTS, 800)
    move(conn, trip, p)
    conn.execute("UPDATE locations SET recorded_at = ? WHERE trip_id = ?", (ago(200), trip["id"]))
    conn.commit()
    assert move(conn, trip, (p[0] + 0.00005, p[1]))["trigger"] == "stopped"


def test_no_response_escalates_to_contacts(conn, trip):
    check = safety.create_check(conn, trip, "stopped")
    assert safety.escalate_overdue(conn) == 0  # deadline not reached
    conn.execute("UPDATE safety_checks SET deadline = ? WHERE id = ?", (ago(1), check["id"]))
    assert safety.escalate_overdue(conn) == 1
    alert = safety.my_alert(conn, FEI)
    assert alert["kind"] == "no_response" and alert["trip_id"] == trip["id"]
    assert {d["name"] for d in alert["deliveries"]} == {"Mum", "Alex"}
    # Mum and Alex see it; Chen (not one of Fei's contacts) doesn't.
    assert [a["person"]["name"] for a in safety.incoming_alerts(conn, MUM)] == ["Emily Carter"]
    assert safety.incoming_alerts(conn, CHEN) == []
    # Mum responds; Fei sees it and resolves.
    safety.respond_alert(conn, MUM, alert["id"], "on_my_way")
    safety.respond_alert(conn, MUM, alert["id"], "on_my_way")  # idempotent
    assert [r["action"] for r in safety.my_alert(conn, FEI)["responses"]] == ["on_my_way"]
    with pytest.raises(repo.Forbidden):
        safety.respond_alert(conn, CHEN, alert["id"], "called")
    safety.resolve_alert(conn, FEI, alert["id"])
    assert safety.my_alert(conn, FEI) is None and safety.incoming_alerts(conn, MUM) == []


def test_help_answer_raises_sos(conn, trip):
    check = safety.create_check(conn, trip, "off_route")
    safety.respond_check(conn, FEI, check["id"], "help")
    assert safety.my_alert(conn, FEI)["kind"] == "sos"
    with pytest.raises(repo.Forbidden):
        safety.respond_check(conn, MUM, check["id"], "ok")


def test_sos_without_trip_and_upgrade(conn):
    alert = safety.sos(conn, FEI, 51.5, -0.12, call_999=False)
    assert alert["kind"] == "sos" and alert["trip_id"] is None and alert["targets"] == "contacts"
    again = safety.sos(conn, FEI, 51.51, -0.12, call_999=True)
    assert again["id"] == alert["id"] and again["targets"] == "both" and again["lat"] == 51.51


def test_watch_view_states(conn, trip):
    # Normal: Mum may view (can_view_trips), Chen may not (Fei isn't Chen's... Chen isn't Fei's contact).
    view = safety.watch(conn, MUM, FEI)
    assert view["state"] == "sharing" and view["trip"]["id"] == trip["id"] and view["person"]["phone"] == "+44 7700 900101"
    with pytest.raises(repo.Forbidden):
        safety.watch(conn, CHEN, FEI)
    # Sharing switched off → Mum sees nothing … until an SOS.
    repo.update_preferences(conn, FEI, {"share_during_companion": False})
    assert safety.watch(conn, MUM, FEI)["state"] == "idle"
    safety.sos(conn, FEI, None, None, call_999=False)
    view = safety.watch(conn, MUM, FEI)
    assert view["state"] == "alert" and view["trip"]["id"] == trip["id"]
    assert repo.can_view_trip(conn, MUM, view["trip"])
    assert repo.sharing_incoming(conn, MUM)[0]["alert"] == "sos"


def test_ending_trip_closes_open_check(conn, trip):
    check = safety.create_check(conn, trip, "stopped")
    repo.end_trip(conn, FEI, trip["id"], "arrived")
    safety.close_open_checks(conn, trip["id"])
    assert safety.open_check(conn, trip["id"]) is None
    conn.execute("UPDATE safety_checks SET deadline = ? WHERE id = ?", (ago(5), check["id"]))
    assert safety.escalate_overdue(conn) == 0


def test_demo_walker_moves_and_loops(conn):
    from app.seed import DEMO_WALK, demo_walker_tick

    view = safety.watch(conn, FEI, ALEX)
    trip = view["trip"]
    assert trip["points"] == DEMO_WALK and len(trip["trail"]) >= 2   # planned route + walked path
    assert 0 < trip["progress"]["fraction"] < 1
    first = trip["progress"]["fraction"]

    # Two minutes later Alex has moved on.
    later = datetime.now(timezone.utc) + timedelta(minutes=2)
    demo_walker_tick(conn, later)
    moved = repo.get_trip(conn, trip["id"])
    assert moved["progress"]["fraction"] > first

    # Long after he'd have arrived, the walk starts again instead of ending.
    demo_walker_tick(conn, later + timedelta(hours=3))
    again = repo.get_trip(conn, trip["id"])
    assert again["status"] == "active" and 0 <= again["progress"]["fraction"] < 1
