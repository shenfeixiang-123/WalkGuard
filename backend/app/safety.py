"""Phase 3 safety logic: anomaly checks, escalation, SOS alerts and the contact's view.

Flow
----
1. Every location update in Companion Mode runs `check_location`. If the walker
   has stopped for a while, left the planned route or is moving at vehicle
   speed, a *safety check* opens with a deadline (preference
   `no_response_seconds`, default 60 s).
2. The walker answers: "I'm OK", "I changed transport" or "I need help"
   (the last one raises an SOS alert).
3. No answer by the deadline → `escalate_overdue` marks the check `none` and
   raises a `no_response` alert to every trusted contact with SOS
   notifications on. It runs every few seconds in the background and also
   lazily whenever someone looks at the data.
4. Contacts see the alert (in-app), can call, call 999 or tap "I'm on my
   way"; the walker sees who responded and can cancel with "I'm safe".
5. Phone status: the app sends a heartbeat (with battery level) every ~15 s in
   Companion Mode. If nothing arrives for LOST_AFTER_S (battery died, no signal,
   app killed) a `lost_contact` alert goes to the same contacts with the last
   location and battery. At or below LOW_BATTERY the contacts get a one-off
   low-battery notice instead (not an emergency, so no red alert).
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone

from . import repo
from .db import as_dict, as_dicts, now_iso
from .services.geo import haversine

STOP_WINDOW_S = 120      # no real movement for this long …
STOP_RADIUS_M = 25       # … within this radius counts as "stopped"
OFF_ROUTE_M = 80         # further than this from the planned route
FAST_MPS = 4.5           # faster than a jog: probably got into a vehicle
COOLDOWN_S = 180         # don't ask again within 3 minutes
LOST_AFTER_S = 180       # no heartbeat or location for 3 minutes → "lost contact"
STALE_AFTER_S = 2 * 3600  # trips silent for longer than this were simply left open; ignore them
LOW_BATTERY = 0.15       # 15 % and not charging → tell the contacts once per trip


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.isoformat(timespec="seconds")


# ---------------------------------------------------------------- safety checks
def open_check(conn: sqlite3.Connection, trip_id: int) -> dict | None:
    row = conn.execute(
        "SELECT * FROM safety_checks WHERE trip_id = ? AND response IS NULL ORDER BY id DESC LIMIT 1", (trip_id,)
    ).fetchone()
    return as_dict(row)


def create_check(conn: sqlite3.Connection, trip: dict, trigger: str) -> dict:
    existing = open_check(conn, trip["id"])
    if existing:
        return existing
    seconds = repo.get_preferences(conn, trip["user_id"])["no_response_seconds"]
    now = _now()
    cur = conn.execute(
        "INSERT INTO safety_checks (trip_id, trigger, created_at, deadline) VALUES (?, ?, ?, ?)",
        (trip["id"], trigger, _iso(now), _iso(now + timedelta(seconds=seconds))),
    )
    conn.commit()
    return as_dict(conn.execute("SELECT * FROM safety_checks WHERE id = ?", (cur.lastrowid,)).fetchone())  # type: ignore[return-value]


def detect_anomaly(conn: sqlite3.Connection, trip: dict, fix: dict) -> str | None:
    """Which trigger (if any) this location update should raise."""
    if trip["status"] != "active" or open_check(conn, trip["id"]):
        return None
    since = _iso(_now() - timedelta(seconds=COOLDOWN_S))
    if conn.execute("SELECT 1 FROM safety_checks WHERE trip_id = ? AND created_at > ?", (trip["id"], since)).fetchone():
        return None
    progress = trip.get("progress") or {}
    remaining = progress.get("remaining_m") or 0
    if remaining < 60:
        return None  # basically home
    if not fix.get("demo") and (fix.get("speed_mps") or 0) > FAST_MPS:
        return "speed"
    if (progress.get("off_route_m") or 0) > OFF_ROUTE_M:
        return "off_route"
    # Stopped: an anchor point at least STOP_WINDOW_S old, and every fix since then close to here.
    boundary = _iso(_now() - timedelta(seconds=STOP_WINDOW_S))
    anchor = conn.execute(
        "SELECT id FROM locations WHERE trip_id = ? AND recorded_at <= ? ORDER BY id DESC LIMIT 1",
        (trip["id"], boundary),
    ).fetchone()
    if anchor:
        here = (fix["lat"], fix["lng"])
        recent = conn.execute(
            "SELECT lat, lng FROM locations WHERE trip_id = ? AND id >= ?", (trip["id"], anchor["id"])
        ).fetchall()
        if recent and all(haversine(here, (r["lat"], r["lng"])) <= STOP_RADIUS_M for r in recent):
            return "stopped"
    return None


def check_location(conn: sqlite3.Connection, trip: dict, fix: dict) -> dict | None:
    trigger = detect_anomaly(conn, trip, fix)
    return create_check(conn, trip, trigger) if trigger else open_check(conn, trip["id"])


def respond_check(conn: sqlite3.Connection, user_id: int, check_id: int, response: str) -> dict:
    row = conn.execute(
        "SELECT c.*, t.user_id AS owner FROM safety_checks c JOIN trips t ON t.id = c.trip_id WHERE c.id = ?", (check_id,)
    ).fetchone()
    if row is None:
        raise repo.NotFound
    if row["owner"] != user_id:
        raise repo.Forbidden
    if row["response"] is None:
        conn.execute("UPDATE safety_checks SET response = ?, responded_at = ? WHERE id = ?", (response, now_iso(), check_id))
        if response == "changed_transport":
            conn.execute("UPDATE trips SET transport = 'vehicle' WHERE id = ?", (row["trip_id"],))
        conn.commit()
        if response == "help":
            trip = repo.get_trip(conn, row["trip_id"])
            loc = (trip or {}).get("last_location") or {}
            raise_alert(conn, user_id, "sos", row["trip_id"], loc.get("lat"), loc.get("lng"), "contacts")
    return as_dict(conn.execute("SELECT * FROM safety_checks WHERE id = ?", (check_id,)).fetchone())  # type: ignore[return-value]


def close_open_checks(conn: sqlite3.Connection, trip_id: int) -> None:
    conn.execute(
        "UPDATE safety_checks SET response = 'ok', responded_at = ? WHERE trip_id = ? AND response IS NULL", (now_iso(), trip_id)
    )
    conn.commit()


def escalate_overdue(conn: sqlite3.Connection) -> int:
    """Turn unanswered checks past their deadline into no-response alerts. Returns how many."""
    rows = conn.execute(
        "SELECT c.id, c.trip_id, t.user_id FROM safety_checks c JOIN trips t ON t.id = c.trip_id "
        "WHERE c.response IS NULL AND c.deadline <= ?",
        (now_iso(),),
    ).fetchall()
    for r in rows:
        conn.execute("UPDATE safety_checks SET response = 'none', responded_at = ? WHERE id = ?", (now_iso(), r["id"]))
        loc = conn.execute(
            "SELECT lat, lng FROM locations WHERE trip_id = ? ORDER BY id DESC LIMIT 1", (r["trip_id"],)
        ).fetchone()
        raise_alert(conn, r["user_id"], "no_response", r["trip_id"], loc["lat"] if loc else None, loc["lng"] if loc else None, "contacts")
    conn.commit()
    return len(rows)


# ---------------------------------------------------------------- phone status (heartbeat, battery, lost contact)
def note_phone(conn: sqlite3.Connection, trip: dict, battery_level: float | None, charging: bool | None) -> bool:
    """Record that the walker's phone was just heard from. Returns True when this
    update is the one that crossed into low battery (the contacts have just been told)."""
    now = now_iso()
    conn.execute("UPDATE trips SET last_seen_at = ? WHERE id = ?", (now, trip["id"]))
    newly_low = False
    if battery_level is not None:
        conn.execute(
            "UPDATE trips SET battery_level = ?, battery_charging = ? WHERE id = ?",
            (round(battery_level, 3), int(bool(charging)), trip["id"]),
        )
        if battery_level <= LOW_BATTERY and not charging:
            cur = conn.execute("UPDATE trips SET battery_low_at = ? WHERE id = ? AND battery_low_at IS NULL", (now, trip["id"]))
            newly_low = cur.rowcount == 1
    conn.commit()
    return newly_low


def _last_seen(conn: sqlite3.Connection, trip_id: int) -> str | None:
    row = conn.execute(
        "SELECT COALESCE(t.last_seen_at, (SELECT MAX(recorded_at) FROM locations WHERE trip_id = t.id), t.started_at) AS seen "
        "FROM trips t WHERE t.id = ?",
        (trip_id,),
    ).fetchone()
    return row["seen"] if row else None


def raise_lost_contact(conn: sqlite3.Connection, trip_id: int) -> dict | None:
    """Tell the contacts the walker's phone has gone quiet, with the last place and battery we know."""
    trip = conn.execute("SELECT id, user_id, battery_level FROM trips WHERE id = ?", (trip_id,)).fetchone()
    if trip is None:
        return None
    seen = _last_seen(conn, trip_id)
    conn.execute("UPDATE trips SET lost_alerted_at = ? WHERE id = ?", (now_iso(), trip_id))
    if active_alert_row(conn, trip["user_id"]):
        conn.commit()
        return None  # an SOS / no-response alert is already out; don't add a second one
    loc = conn.execute("SELECT lat, lng FROM locations WHERE trip_id = ? ORDER BY id DESC LIMIT 1", (trip_id,)).fetchone()
    alert = raise_alert(conn, trip["user_id"], "lost_contact", trip_id,
                        loc["lat"] if loc else None, loc["lng"] if loc else None, "contacts")
    conn.execute("UPDATE alerts SET battery_level = ?, last_seen_at = ? WHERE id = ?", (trip["battery_level"], seen, alert["id"]))
    conn.commit()
    return alert_detail(conn, alert["id"])


def detect_lost(conn: sqlite3.Connection, now: datetime | None = None) -> int:
    """Active trips whose phone has been silent for LOST_AFTER_S get a lost-contact alert (once per silence)."""
    from .seed import demo_walker_trip_id  # Alex walks on the server's clock and never sends heartbeats

    now = now or _now()
    skip = demo_walker_trip_id(conn)
    raised = 0
    for t in conn.execute("SELECT id, lost_alerted_at FROM trips WHERE status = 'active'").fetchall():
        if t["id"] == skip:
            continue
        seen = _last_seen(conn, t["id"])
        if not seen:
            continue
        silent = (now - datetime.fromisoformat(seen)).total_seconds()
        if not (LOST_AFTER_S <= silent <= STALE_AFTER_S):
            continue
        if t["lost_alerted_at"] and t["lost_alerted_at"] >= seen:
            continue  # already told the contacts about this silence
        raise_lost_contact(conn, t["id"])
        raised += 1
    return raised


def demo_lose_contact(conn: sqlite3.Connection, trip: dict) -> dict | None:
    """Demo button "phone died": pretend the last heartbeat was LOST_AFTER_S ago and alert now."""
    conn.execute("UPDATE trips SET last_seen_at = ? WHERE id = ?", (_iso(_now() - timedelta(seconds=LOST_AFTER_S + 1)), trip["id"]))
    conn.commit()
    return raise_lost_contact(conn, trip["id"])


def battery_notices(conn: sqlite3.Connection, viewer_id: int) -> list[dict]:
    """Low-battery notices for the people this viewer looks after (only during an active trip)."""
    rows = conn.execute(
        "SELECT t.id AS trip_id, t.user_id, t.battery_level, t.battery_charging, t.battery_low_at FROM trips t "
        "JOIN contacts c ON c.owner_id = t.user_id "
        "WHERE c.contact_user_id = ? AND c.notify_sos = 1 AND t.status = 'active' AND t.battery_low_at IS NOT NULL "
        "ORDER BY t.battery_low_at DESC",
        (viewer_id,),
    ).fetchall()
    notices = []
    for r in rows:
        loc = conn.execute("SELECT lat, lng, recorded_at FROM locations WHERE trip_id = ? ORDER BY id DESC LIMIT 1",
                           (r["trip_id"],)).fetchone()
        notices.append({
            "kind": "low_battery", "trip_id": r["trip_id"], "user_id": r["user_id"],
            "battery_level": r["battery_level"], "charging": bool(r["battery_charging"]), "at": r["battery_low_at"],
            "last_location": as_dict(loc), "person": repo.get_user(conn, r["user_id"]),
        })
    return notices


# ---------------------------------------------------------------- alerts
def active_alert_row(conn: sqlite3.Connection, user_id: int) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM alerts WHERE user_id = ? AND status = 'active' ORDER BY id DESC LIMIT 1", (user_id,)
    ).fetchone()


def raise_alert(conn: sqlite3.Connection, user_id: int, kind: str, trip_id: int | None,
                lat: float | None, lng: float | None, targets: str) -> dict:
    """One active alert per person: a new SOS upgrades an existing no-response alert."""
    existing = active_alert_row(conn, user_id)
    if existing:
        if kind == "sos" and existing["kind"] != "sos":
            conn.execute("UPDATE alerts SET kind = 'sos' WHERE id = ?", (existing["id"],))
        if targets in ("999", "both") and existing["targets"] == "contacts":
            conn.execute("UPDATE alerts SET targets = 'both' WHERE id = ?", (existing["id"],))
        if lat is not None:
            conn.execute("UPDATE alerts SET lat = ?, lng = ? WHERE id = ?", (lat, lng, existing["id"]))
        conn.commit()
        return alert_detail(conn, existing["id"])
    cur = conn.execute(
        "INSERT INTO alerts (user_id, trip_id, kind, targets, status, lat, lng, created_at) VALUES (?, ?, ?, ?, 'active', ?, ?, ?)",
        (user_id, trip_id, kind, targets, lat, lng, now_iso()),
    )
    alert_id = cur.lastrowid
    for c in conn.execute("SELECT id, contact_user_id FROM contacts WHERE owner_id = ? AND notify_sos = 1", (user_id,)).fetchall():
        # Linked accounts get it in the app now; others would get an SMS in a real deployment.
        status, delivered = ("delivered", now_iso()) if c["contact_user_id"] else ("pending", None)
        conn.execute(
            "INSERT INTO alert_deliveries (alert_id, contact_id, status, delivered_at) VALUES (?, ?, ?, ?)",
            (alert_id, c["id"], status, delivered),
        )
    conn.commit()
    return alert_detail(conn, alert_id)  # type: ignore[arg-type]


def alert_detail(conn: sqlite3.Connection, alert_id: int) -> dict:
    alert = as_dict(conn.execute("SELECT * FROM alerts WHERE id = ?", (alert_id,)).fetchone())
    if alert is None:
        raise repo.NotFound
    alert["deliveries"] = as_dicts(conn.execute(
        "SELECT d.status, d.delivered_at, c.name, c.contact_user_id IS NOT NULL AS in_app "
        "FROM alert_deliveries d JOIN contacts c ON c.id = d.contact_id WHERE d.alert_id = ? ORDER BY c.is_primary DESC, c.id",
        (alert_id,),
    ).fetchall(), ("in_app",))
    alert["responses"] = as_dicts(conn.execute(
        "SELECT r.action, r.created_at, u.id AS viewer_id, u.name, u.initial, u.avatar_color, u.avatar "
        "FROM alert_responses r JOIN users u ON u.id = r.viewer_id WHERE r.alert_id = ? ORDER BY r.id",
        (alert_id,),
    ).fetchall())
    return alert


def my_alert(conn: sqlite3.Connection, user_id: int) -> dict | None:
    row = active_alert_row(conn, user_id)
    return alert_detail(conn, row["id"]) if row else None


def sos(conn: sqlite3.Connection, user_id: int, lat: float | None, lng: float | None, call_999: bool) -> dict:
    trip = repo.active_trip(conn, user_id)
    if lat is None and trip and trip.get("last_location"):
        lat, lng = trip["last_location"]["lat"], trip["last_location"]["lng"]
    if trip:
        close_open_checks(conn, trip["id"])
        if lat is not None:
            conn.execute(
                "INSERT INTO locations (trip_id, lat, lng, recorded_at) VALUES (?, ?, ?, ?)", (trip["id"], lat, lng, now_iso())
            )
    return raise_alert(conn, user_id, "sos", trip["id"] if trip else None, lat, lng, "both" if call_999 else "contacts")


def resolve_alert(conn: sqlite3.Connection, user_id: int, alert_id: int) -> dict:
    row = conn.execute("SELECT user_id, trip_id FROM alerts WHERE id = ?", (alert_id,)).fetchone()
    if row is None:
        raise repo.NotFound
    if row["user_id"] != user_id:
        raise repo.Forbidden
    conn.execute("UPDATE alerts SET status = 'resolved', resolved_at = ? WHERE id = ? AND status = 'active'", (now_iso(), alert_id))
    if row["trip_id"]:
        close_open_checks(conn, row["trip_id"])
    conn.commit()
    return alert_detail(conn, alert_id)


def _is_notified_contact(conn: sqlite3.Connection, viewer_id: int, owner_id: int) -> bool:
    return bool(conn.execute(
        "SELECT 1 FROM contacts WHERE owner_id = ? AND contact_user_id = ? AND notify_sos = 1", (owner_id, viewer_id)
    ).fetchone())


def incoming_alerts(conn: sqlite3.Connection, viewer_id: int) -> list[dict]:
    rows = conn.execute(
        "SELECT a.id FROM alerts a JOIN contacts c ON c.owner_id = a.user_id "
        "WHERE c.contact_user_id = ? AND c.notify_sos = 1 AND a.status = 'active' ORDER BY a.created_at DESC",
        (viewer_id,),
    ).fetchall()
    result = []
    for r in rows:
        alert = alert_detail(conn, r["id"])
        alert["person"] = repo.get_user(conn, alert["user_id"])
        result.append(alert)
    return result


def respond_alert(conn: sqlite3.Connection, viewer_id: int, alert_id: int, action: str) -> dict:
    row = conn.execute("SELECT user_id, status FROM alerts WHERE id = ?", (alert_id,)).fetchone()
    if row is None:
        raise repo.NotFound
    if not _is_notified_contact(conn, viewer_id, row["user_id"]):
        raise repo.Forbidden
    already = conn.execute(
        "SELECT 1 FROM alert_responses WHERE alert_id = ? AND viewer_id = ? AND action = ?", (alert_id, viewer_id, action)
    ).fetchone()
    if not already:
        conn.execute(
            "INSERT INTO alert_responses (alert_id, viewer_id, action, created_at) VALUES (?, ?, ?, ?)",
            (alert_id, viewer_id, action, now_iso()),
        )
        conn.commit()
    return alert_detail(conn, alert_id)


# ---------------------------------------------------------------- the contact's view
def watch(conn: sqlite3.Connection, viewer_id: int, person_id: int) -> dict:
    """What a trusted contact may see about one person right now."""
    link = conn.execute(
        "SELECT can_view_trips, notify_sos FROM contacts WHERE owner_id = ? AND contact_user_id = ?", (person_id, viewer_id)
    ).fetchone()
    if link is None or not (link["can_view_trips"] or link["notify_sos"]):
        raise repo.Forbidden
    person = repo.get_user(conn, person_id)
    mine = conn.execute(
        "SELECT phone FROM contacts WHERE owner_id = ? AND contact_user_id = ?", (viewer_id, person_id)
    ).fetchone()
    alert_row = active_alert_row(conn, person_id) if link["notify_sos"] else None
    alert = alert_detail(conn, alert_row["id"]) if alert_row else None
    trip = repo.active_trip(conn, person_id)
    trip = repo.get_trip(conn, trip["id"]) if trip else None
    if trip and not repo.can_view_trip(conn, viewer_id, trip):
        trip = None
    if trip is None and alert and alert["trip_id"]:
        trip = repo.get_trip(conn, alert["trip_id"])  # SOS shares the location even when sharing is off
    check = open_check(conn, trip["id"]) if trip else None
    if trip:
        # The path actually walked so far (latest 300 fixes), drawn under the planned route.
        rows = conn.execute(
            "SELECT lat, lng FROM (SELECT id, lat, lng FROM locations WHERE trip_id = ? ORDER BY id DESC LIMIT 300) ORDER BY id",
            (trip["id"],),
        ).fetchall()
        trip["trail"] = [[r["lat"], r["lng"]] for r in rows]
    return {
        "person": {**(person or {}), "phone": mine["phone"] if mine else None},
        "trip": trip,
        "alert": alert,
        "check": check,
        "state": "alert" if alert else "sharing" if trip and trip["status"] == "active" else "idle",
    }
