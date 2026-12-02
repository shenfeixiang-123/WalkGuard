"""HTTP API tests (need fastapi + httpx: pip install -r requirements.txt)."""
import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("WALKGUARD_DB", str(tmp_path / "test.db"))
    monkeypatch.setenv("WALKGUARD_NO_PREFETCH", "1")
    from app.main import app
    from app.services import external

    def offline(*_a, **_k):
        raise external.ExternalError("tests run offline")

    monkeypatch.setattr(external, "_request", offline)

    with TestClient(app) as c:
        yield c


DEMO_PASSWORD = "WalkGuard2026"


def login(client, email="emily@bham.ac.uk", password=DEMO_PASSWORD):
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_health_and_demo_accounts(client):
    assert client.get("/api/health").json()["users"] == 4
    demo = client.get("/api/auth/demo-accounts").json()
    assert demo["enabled"] and len(demo["accounts"]) == 4
    assert all("password_hash" not in a for a in demo["accounts"])


def test_login_errors_and_throttle(client):
    bad = {"email": "emily@bham.ac.uk", "password": "wrong"}
    assert client.post("/api/auth/login", json=bad).status_code == 401
    assert client.post("/api/auth/login", json={"email": "nobody@x.com", "password": "x"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "not-an-email", "password": "x"}).status_code == 422
    for _ in range(4):
        client.post("/api/auth/login", json=bad)
    assert client.post("/api/auth/login", json=bad).status_code == 429


def test_register_logout_and_password_change(client):
    r = client.post("/api/auth/register", json={"name": "Priya", "email": "priya@ucl.ac.uk", "password": "short"})
    assert r.status_code == 422
    r = client.post("/api/auth/register", json={"name": "Priya", "email": "priya@ucl.ac.uk", "password": "longenough"})
    assert r.status_code == 201 and r.json()["user"]["university"] == "UCL"
    h = {"Authorization": f"Bearer {r.json()['token']}"}
    assert client.post("/api/auth/register", json={"name": "P", "email": "PRIYA@ucl.ac.uk", "password": "longenough"}).status_code == 409
    assert client.post("/api/auth/password", json={"current_password": "nope", "new_password": "newpassword1"}, headers=h).status_code == 400
    assert client.post("/api/auth/password", json={"current_password": "longenough", "new_password": "newpassword1"}, headers=h).status_code == 204
    assert client.post("/api/auth/logout", headers=h).status_code == 204
    assert client.get("/api/me", headers=h).status_code == 401
    login(client, "priya@ucl.ac.uk", "newpassword1")


def test_requires_login(client):
    assert client.get("/api/me").status_code == 401


def test_me_preferences_contacts(client):
    h = login(client)
    assert client.get("/api/me", headers=h).json()["name"] == "Emily Carter"
    r = client.patch("/api/me/preferences", json={"theme": "light", "language": "zh"}, headers=h)
    assert r.json()["theme"] == "light"
    assert client.patch("/api/me/preferences", json={"theme": "pink"}, headers=h).status_code == 422
    r = client.post("/api/contacts", json={"name": "Sam"}, headers=h)
    assert r.status_code == 201
    cid = r.json()["id"]
    assert client.delete(f"/api/contacts/{cid}", headers=h).status_code == 204
    assert client.delete(f"/api/contacts/{cid}", headers=h).status_code == 404


def test_sharing_and_context(client):
    h = login(client)
    incoming = client.get("/api/sharing/incoming", headers=h).json()
    assert incoming[0]["name"] == "Alex Johnson" and incoming[0]["sharing"] is True
    ctx = client.get("/api/context", headers=h).json()
    assert "sunset" in ctx["sun"] and ctx["weather"]["demo"] is True


def test_unknown_api_route_is_404(client):
    assert client.get("/api/nope").status_code == 404


def test_plan_start_track_and_end_trip(client):
    fei, mum, chen = login(client), login(client, "mum@bham.ac.uk"), login(client, "jack@bham.ac.uk")
    body = {"origin": {"label": "Strand Campus, KCL", "lat": 51.5115, "lng": -0.1160},
            "dest": {"label": "Home", "lat": 51.4790, "lng": -0.1580}}
    plan = client.post("/api/routes/plan", json=body, headers=fei).json()
    assert plan["routes"][0]["kind"] == "safety" and "sunset" in plan["sun"]
    route = plan["routes"][0]
    trip = client.post("/api/trips", headers=fei, json={**body, "route_kind": route["kind"], "points": route["points"],
                                                         "distance_m": route["distance_m"], "duration_s": route["duration_s"]})
    assert trip.status_code == 201
    tid = trip.json()["id"]
    p = route["points"][len(route["points"]) // 2]
    r = client.post(f"/api/trips/{tid}/locations", json={"lat": p[0], "lng": p[1], "speed_mps": 1.4}, headers=fei)
    assert r.status_code == 200 and r.json()["progress"]["fraction"] > 0
    assert client.get(f"/api/trips/{tid}", headers=mum).status_code == 200      # trusted contact can watch
    assert client.get(f"/api/trips/{tid}", headers=chen).status_code == 404     # not allowed
    assert client.post(f"/api/trips/{tid}/locations", json={"lat": 0, "lng": 0}, headers=mum).status_code == 403
    assert client.get("/api/trips/active", headers=fei).json()["id"] == tid
    assert client.post(f"/api/trips/{tid}/end", json={"status": "arrived"}, headers=fei).json()["status"] == "arrived"
    assert client.post(f"/api/trips/{tid}/feedback", json={"rating": 4, "issues": ["street_light"]}, headers=fei).json()["rating"] == 4
    assert client.post(f"/api/trips/{tid}/feedback", json={"rating": 9}, headers=fei).status_code == 422


def test_place_search_offline(client):
    h = login(client)
    res = client.get("/api/places/search", params={"q": "selly oak station"}, headers=h).json()
    assert res["source"] == "builtin" and res["results"][0]["label"] == "Selly Oak Station"
    assert len(client.get("/api/places/suggested", headers=h).json()) == 5


def test_safety_check_escalation_and_watch(client):
    fei, mum, chen = login(client), login(client, "mum@bham.ac.uk"), login(client, "jack@bham.ac.uk")
    body = {"origin": {"label": "Campus", "lat": 51.5115, "lng": -0.1160}, "dest": {"label": "Home", "lat": 51.4790, "lng": -0.1580}}
    route = client.post("/api/routes/plan", json=body, headers=fei).json()["routes"][0]
    tid = client.post("/api/trips", headers=fei, json={**body, "route_kind": route["kind"], "points": route["points"],
                                                        "distance_m": route["distance_m"], "duration_s": route["duration_s"]}).json()["id"]
    assert client.get("/api/watch/1", headers=mum).json()["state"] == "sharing"
    assert client.get("/api/watch/1", headers=chen).status_code == 404

    trip = client.post(f"/api/trips/{tid}/demo-check", json={"trigger": "stopped"}, headers=fei).json()
    cid = trip["check"]["id"]
    # Make the deadline pass, then any read escalates it.
    from app.db import connect
    c = connect()
    c.execute("UPDATE safety_checks SET deadline = '2000-01-01T00:00:00+00:00' WHERE id = ?", (cid,))
    c.commit()
    c.close()
    view = client.get("/api/watch/1", headers=mum).json()
    assert view["state"] == "alert" and view["alert"]["kind"] == "no_response"
    aid = view["alert"]["id"]
    assert client.post(f"/api/alerts/{aid}/respond", json={"action": "on_my_way"}, headers=mum).status_code == 200
    assert client.post(f"/api/alerts/{aid}/respond", json={"action": "on_my_way"}, headers=chen).status_code == 403
    mine = client.get("/api/alerts/mine", headers=fei).json()
    assert mine["responses"][0]["name"] == "Mum"
    assert client.post(f"/api/alerts/{aid}/resolve", headers=fei).json()["status"] == "resolved"
    assert client.get("/api/alerts/incoming", headers=mum).json() == []


def test_sos_endpoint(client):
    fei, alex = login(client), login(client, "alex@bham.ac.uk")
    alert = client.post("/api/sos", json={"lat": 51.5, "lng": -0.12, "call_999": True}, headers=fei).json()
    assert alert["kind"] == "sos" and alert["targets"] == "both"
    incoming = client.get("/api/alerts/incoming", headers=alex).json()
    assert incoming[0]["person"]["name"] == "Emily Carter"


def test_walk_together_flow(client):
    fei, chen, mum = login(client), login(client, "jack@bham.ac.uk"), login(client, "mum@bham.ac.uk")
    trip = {"origin": {"label": "University of Birmingham", "lat": 52.4508, "lng": -1.9305},
            "dest": {"label": "Harborne", "lat": 52.4600, "lng": -1.9535}, "depart_in_min": 10}
    assert client.post("/api/buddy/requests", json=trip, headers=mum).status_code == 409  # not a student
    over = client.post("/api/buddy/requests", json=trip, headers=fei).json()
    req = over["suggestions"][0]["request_id"]
    mid = client.post("/api/buddy/invite", json={"request_id": req}, headers=fei).json()["id"]
    assert client.get("/api/buddy", headers=chen).json()["invitations"][0]["id"] == mid
    assert client.post(f"/api/buddy/matches/{mid}/accept", headers=chen).json()["status"] == "meeting"
    assert client.post(f"/api/buddy/matches/{mid}/messages", json={"text": "hi"}, headers=fei).status_code == 201
    assert client.get(f"/api/buddy/matches/{mid}", headers=mum).status_code == 404
    assert client.post(f"/api/buddy/matches/{mid}/status", json={"status": "walking"}, headers=chen).json()["status"] == "walking"
    assert client.post(f"/api/buddy/matches/{mid}/report", json={"reason": "no_show"}, headers=fei).json()["reported"] is True


def test_edit_profile_and_reverse(client):
    h = login(client)
    r = client.get("/api/places/reverse", params={"lat": 51.464, "lng": -0.163}, headers=h).json()
    assert r["source"] == "coordinates" and r["label"] == "51.4640, -0.1630"  # tests run offline
    me = client.patch("/api/me", json={"name": "Fei Shen", "home_label": "Lavender Hill, Battersea SW11",
                                       "home_lat": 51.464, "home_lng": -0.163}, headers=h).json()
    assert me["name"] == "Fei Shen" and me["initial"] == "F" and me["home_lat"] == 51.464
    assert client.patch("/api/me", json={"name": ""}, headers=h).status_code == 422


def test_heartbeat_battery_lost_contact_and_insights(client):
    emily, mum = login(client), login(client, "mum@bham.ac.uk")
    body = {"origin": {"label": "Campus", "lat": 52.4508, "lng": -1.9305}, "dest": {"label": "Home", "lat": 52.4405, "lng": -1.9385}}
    plan = client.post("/api/routes/plan", headers=emily, json=body).json()
    route = plan["routes"][0]
    insights = client.post("/api/routes/insights", headers=emily,
                           json={"routes": [{"id": r["id"], "points": r["points"]} for r in plan["routes"]]}).json()
    assert set(insights["routes"]) == {r["id"] for r in plan["routes"]}
    assert 0 <= insights["routes"][route["id"]]["lighting"]["score"] <= 100

    trip = client.post("/api/trips", headers=emily, json={**body, "route_kind": route["kind"], "points": route["points"],
                                                          "distance_m": route["distance_m"], "duration_s": route["duration_s"]}).json()
    tid = trip["id"]
    hb = client.post(f"/api/trips/{tid}/heartbeat", headers=emily, json={"battery_level": 0.5, "battery_charging": False}).json()
    assert hb == {"active": True, "low_battery_notified": False}
    r = client.post(f"/api/trips/{tid}/locations", headers=emily,
                    json={"lat": 52.45, "lng": -1.931, "battery_level": 0.1, "battery_charging": False}).json()
    assert r["low_battery_notified"] is True and r["battery_level"] == 0.1
    notices = client.get("/api/alerts/notices", headers=mum).json()
    assert notices and notices[0]["kind"] == "low_battery" and notices[0]["user_id"] == trip["user_id"]

    lost = client.post(f"/api/trips/{tid}/demo-lost", headers=emily).json()
    assert lost["alert"]["kind"] == "lost_contact" and lost["alert"]["battery_level"] == 0.1
    assert any(a["kind"] == "lost_contact" for a in client.get("/api/alerts/incoming", headers=mum).json())
    assert client.post(f"/api/trips/{tid}/heartbeat", headers=mum, json={}).status_code == 403
