"""Demo data: four accounts, contacts, trip history and one live trip.

Run on first start (empty database) and by POST /api/demo/reset.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone

from .db import now_iso
from .security import hash_password

# The four demo accounts sign in like any other account (README lists them).
DEMO_PASSWORD = "WalkGuard2026"
DEMO_EMAILS = ("emily@bham.ac.uk", "mum@bham.ac.uk", "alex@bham.ac.uk", "jack@bham.ac.uk")
UNIVERSITY = "UoB"
# Earlier versions used other addresses; existing databases are renamed on start.
EMAIL_RENAMES = {
    "fei@kcl.ac.uk": "emily@bham.ac.uk",
    "fei@bham.ac.uk": "emily@bham.ac.uk",
    "mum@example.com": "mum@bham.ac.uk",
    "alex@kcl.ac.uk": "alex@bham.ac.uk",
    "chen@kcl.ac.uk": "jack@bham.ac.uk",
    "chen@bham.ac.uk": "jack@bham.ac.uk",
}
# Bump when the demo people/places change: existing databases then get the demo accounts re-created.
DEMO_DATA_VERSION = 3

TABLES_IN_DELETE_ORDER = (
    "messages", "reports", "buddy_matches", "walk_requests", "alert_responses", "alert_deliveries",
    "alerts", "safety_checks", "locations", "route_feedback", "trips", "contacts", "preferences",
    "sessions", "users",
)

# University of Birmingham, Edgbaston campus → student flats in Selly Oak; Jack lives in Harborne.
CAMPUS = ("University of Birmingham, Edgbaston", 52.4508, -1.9305)
HOME = ("Selly Oak, Birmingham B29", 52.4405, -1.9385)
JACK_TO = ("Harborne, Birmingham B17", 52.4593, -1.9540)
MUM_HOME = ("Moseley, Birmingham B13", 52.4459, -1.8875)

# Alex's demo walk: campus → Bristol Road (Bournbrook) → Selly Oak, along the main road.
DEMO_WALK = [
    [52.4508, -1.9305], [52.4499, -1.9296], [52.4489, -1.9293], [52.4476, -1.9297], [52.4462, -1.9301],
    [52.4450, -1.9318], [52.4438, -1.9336], [52.4426, -1.9353], [52.4415, -1.9370], [52.4405, -1.9385],
]
DEMO_WALK_SPEED = 1.3  # m/s


def _walk_length() -> float:
    from .services.geo import path_length

    return path_length([tuple(p) for p in DEMO_WALK])


def _iso(dt: datetime) -> str:
    return dt.isoformat(timespec="seconds")


def seed(conn: sqlite3.Connection) -> None:
    now = datetime.now(timezone.utc)
    created = now_iso()
    pw = hash_password(DEMO_PASSWORD)

    users = [
        # id, name, email, initial, colour, role, verified, university, home
        (1, "Emily Carter", "emily@bham.ac.uk", "E", "#4F46E5", "student", 1, UNIVERSITY, *HOME),
        (2, "Mum", "mum@bham.ac.uk", "M", "#DB2777", "contact", 0, None, *MUM_HOME),
        (3, "Alex Johnson", "alex@bham.ac.uk", "A", "#0EA5E9", "student", 1, UNIVERSITY, *HOME),
        (4, "Jack Taylor", "jack@bham.ac.uk", "J", "#F97316", "student", 1, UNIVERSITY, *JACK_TO),
    ]
    conn.executemany(
        "INSERT INTO users (id, name, email, initial, avatar_color, role, uni_verified, university, "
        "home_label, home_lat, home_lng, password_hash, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [(*u, pw, created) for u in users],
    )
    conn.executemany("INSERT INTO preferences (user_id) VALUES (?)", [(u[0],) for u in users])

    contacts = [
        # owner, contact user, name, email, phone, relation, can_view, notify_sos, primary
        (1, 2, "Mum", "mum@bham.ac.uk", "+44 7700 900214", "family", 1, 1, 1),
        (1, 3, "Alex", "alex@bham.ac.uk", "+44 7700 900318", "flatmate", 1, 1, 0),
        (2, 1, "Emily", "emily@bham.ac.uk", "+44 7700 900101", "family", 1, 1, 1),
        (3, 1, "Emily", "emily@bham.ac.uk", "+44 7700 900101", "flatmate", 1, 1, 1),
        (4, 1, "Emily", "emily@bham.ac.uk", "+44 7700 900101", "classmate", 0, 1, 0),
    ]
    conn.executemany(
        "INSERT INTO contacts (owner_id, contact_user_id, name, email, phone, relation, can_view_trips, notify_sos, "
        "is_primary, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [(*c, created) for c in contacts],
    )

    # Emily's trip history (two finished trips, one rated).
    history = [
        (now - timedelta(days=0, hours=3), 18, "safety", 1450, 4, ["street_light"]),
        (now - timedelta(days=4, hours=1), 16, "main", 1300, None, []),
    ]
    for start, minutes, kind, dist, rating, issues in history:
        cur = conn.execute(
            "INSERT INTO trips (user_id, origin_label, origin_lat, origin_lng, dest_label, dest_lat, dest_lng, "
            "route_kind, distance_m, status, started_at, eta, ended_at) "
            "VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?, 'arrived', ?, ?, ?)",
            (*CAMPUS, *HOME, kind, dist, _iso(start), _iso(start + timedelta(minutes=minutes)),
             _iso(start + timedelta(minutes=minutes))),
        )
        if kind == "safety":
            conn.execute(
                "INSERT INTO safety_checks (trip_id, trigger, created_at, deadline, response, responded_at) "
                "VALUES (?, 'stopped', ?, ?, 'ok', ?)",
                (cur.lastrowid, _iso(start + timedelta(minutes=8)), _iso(start + timedelta(minutes=9)),
                 _iso(start + timedelta(minutes=8, seconds=20))),
            )
        if rating:
            conn.execute(
                "INSERT INTO route_feedback (trip_id, rating, issues, created_at) VALUES (?, ?, ?, ?)",
                (cur.lastrowid, rating, json.dumps(issues), created),
            )

    # Alex is walking home right now and shares with Emily ("Shared with me").
    # demo_walker_tick() keeps him moving along DEMO_WALK while the app runs.
    conn.execute(
        "INSERT INTO trips (user_id, origin_label, origin_lat, origin_lng, dest_label, dest_lat, dest_lng, "
        "route_kind, route_geojson, distance_m, status, started_at, eta) "
        "VALUES (3, ?, ?, ?, ?, ?, ?, 'safety', ?, ?, 'active', ?, ?)",
        (*CAMPUS, *HOME, json.dumps(DEMO_WALK), round(_walk_length()), _iso(now - timedelta(minutes=6)), _iso(now)),
    )
    demo_walker_tick(conn, now)

    # Walk Together: Jack is looking for a buddy (kept fresh by refresh_demo_buddy).
    conn.execute(
        "INSERT INTO walk_requests (user_id, from_area, to_area, from_lat, from_lng, to_lat, to_lng, depart_at, status, created_at) "
        "VALUES (4, ?, ?, ?, ?, ?, ?, ?, 'open', ?)",
        (CAMPUS[0], JACK_TO[0], CAMPUS[1], CAMPUS[2], JACK_TO[1], JACK_TO[2], _iso(now + timedelta(minutes=20)), created),
    )
    conn.execute(
        "INSERT INTO app_meta (key, value) VALUES ('demo_data_version', ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (str(DEMO_DATA_VERSION),),
    )
    conn.commit()


def ensure_demo_credentials(conn: sqlite3.Connection) -> None:
    """Upgrade databases made by earlier versions: new demo e-mails, passwords, linked contacts."""
    for old, new in EMAIL_RENAMES.items():
        if not conn.execute("SELECT 1 FROM users WHERE email = ?", (new,)).fetchone():
            conn.execute("UPDATE users SET email = ? WHERE email = ?", (new, old))
        conn.execute("UPDATE contacts SET email = ? WHERE email = ?", (new, old))
    conn.execute(
        f"UPDATE users SET university = ? WHERE role = 'student' AND email IN ({','.join('?' * len(DEMO_EMAILS))})",
        (UNIVERSITY, *DEMO_EMAILS),
    )
    missing = conn.execute(
        f"SELECT id FROM users WHERE password_hash IS NULL AND email IN ({','.join('?' * len(DEMO_EMAILS))})",
        DEMO_EMAILS,
    ).fetchall()
    if missing:
        pw = hash_password(DEMO_PASSWORD)
        conn.executemany("UPDATE users SET password_hash = ? WHERE id = ?", [(pw, r[0]) for r in missing])
    conn.execute(
        "UPDATE contacts SET email = (SELECT email FROM users WHERE users.id = contacts.contact_user_id) "
        "WHERE email IS NULL AND contact_user_id IS NOT NULL"
    )
    conn.commit()


def refresh_demo_buddy(conn: sqlite3.Connection) -> None:
    """Demo only: keep Jack's Walk Together request open and leaving soon, so matching always has someone."""
    chen = conn.execute("SELECT id FROM users WHERE email = 'jack@bham.ac.uk'").fetchone()
    if not chen:
        return
    soon = _iso(datetime.now(timezone.utc) + timedelta(minutes=20))
    busy = conn.execute(
        "SELECT 1 FROM buddy_matches m JOIN walk_requests r ON r.id IN (m.request_a, m.request_b) "
        "WHERE r.user_id = ? AND m.status IN ('invited', 'meeting', 'walking')",
        (chen["id"],),
    ).fetchone()
    if busy:
        return
    row = conn.execute(
        "SELECT id, depart_at, from_lat FROM walk_requests WHERE user_id = ? AND status = 'open' ORDER BY id DESC LIMIT 1",
        (chen["id"],),
    ).fetchone()
    if row is None:
        conn.execute(
            "INSERT INTO walk_requests (user_id, from_area, to_area, from_lat, from_lng, to_lat, to_lng, depart_at, status, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'open', ?)",
            (chen["id"], CAMPUS[0], JACK_TO[0], CAMPUS[1], CAMPUS[2], JACK_TO[1], JACK_TO[2], soon, now_iso()),
        )
    elif row["from_lat"] is None or row["depart_at"] < _iso(datetime.now(timezone.utc) + timedelta(minutes=5)):
        conn.execute(
            "UPDATE walk_requests SET depart_at = ?, from_lat = ?, from_lng = ?, to_lat = ?, to_lng = ? WHERE id = ?",
            (soon, CAMPUS[1], CAMPUS[2], JACK_TO[1], JACK_TO[2], row["id"]),
        )
    conn.commit()


def demo_walker_trip_id(conn: sqlite3.Connection) -> int | None:
    """Alex's server-driven demo trip (it never sends heartbeats, so lost-contact checks skip it)."""
    row = conn.execute(
        "SELECT t.id FROM trips t JOIN users u ON u.id = t.user_id "
        "WHERE u.email = 'alex@bham.ac.uk' AND t.status = 'active' AND t.origin_label = ? ORDER BY t.id DESC LIMIT 1",
        (CAMPUS[0],),
    ).fetchone()
    return row["id"] if row else None


def demo_walker_tick(conn: sqlite3.Connection, now: datetime | None = None) -> None:
    """Demo only: move Alex along his route according to the clock; start over when he gets home.

    Only touches Alex's own demo trip (from campus, created by the seed), never a trip someone
    starts while signed in as Alex.
    """
    from .services.geo import point_at

    now = now or datetime.now(timezone.utc)
    trip = conn.execute(
        "SELECT t.id, t.started_at, t.route_geojson FROM trips t JOIN users u ON u.id = t.user_id "
        "WHERE u.email = 'alex@bham.ac.uk' AND t.status = 'active' AND t.origin_label = ? ORDER BY t.id DESC LIMIT 1",
        (CAMPUS[0],),
    ).fetchone()
    if trip is None:
        return
    if not trip["route_geojson"]:  # trips seeded by older versions had no route line
        conn.execute("UPDATE trips SET route_geojson = ?, distance_m = ? WHERE id = ?",
                     (json.dumps(DEMO_WALK), round(_walk_length()), trip["id"]))
    total = _walk_length()
    walk_s = total / DEMO_WALK_SPEED
    started = datetime.fromisoformat(trip["started_at"])
    elapsed = (now - started).total_seconds()
    if elapsed >= walk_s or elapsed < 0:
        # Arrived: start the same walk again so the demo never runs dry.
        started = now - timedelta(seconds=elapsed % walk_s if elapsed > 0 else 0)
        elapsed = (now - started).total_seconds()
        conn.execute("DELETE FROM locations WHERE trip_id = ?", (trip["id"],))
        conn.execute("UPDATE trips SET started_at = ? WHERE id = ?", (_iso(started), trip["id"]))
    last = conn.execute(
        "SELECT recorded_at FROM locations WHERE trip_id = ? ORDER BY id DESC LIMIT 1", (trip["id"],)
    ).fetchone()
    if last and (now - datetime.fromisoformat(last["recorded_at"])).total_seconds() < 10:
        conn.commit()
        return
    if not last:
        # Back-fill the path walked so far, one point every 30 s, so the trail is visible straight away.
        t = 0.0
        while t < elapsed:
            p = point_at([tuple(x) for x in DEMO_WALK], t * DEMO_WALK_SPEED)
            conn.execute(
                "INSERT INTO locations (trip_id, lat, lng, accuracy_m, speed_mps, recorded_at) VALUES (?, ?, ?, 8, ?, ?)",
                (trip["id"], p[0], p[1], DEMO_WALK_SPEED, _iso(started + timedelta(seconds=t))),
            )
            t += 30
    here = point_at([tuple(x) for x in DEMO_WALK], elapsed * DEMO_WALK_SPEED)
    conn.execute(
        "INSERT INTO locations (trip_id, lat, lng, accuracy_m, speed_mps, recorded_at) VALUES (?, ?, ?, 8, ?, ?)",
        (trip["id"], here[0], here[1], DEMO_WALK_SPEED, _iso(now)),
    )
    conn.execute("UPDATE trips SET eta = ? WHERE id = ?", (_iso(started + timedelta(seconds=walk_s)), trip["id"]))
    conn.commit()


def upgrade_demo_data(conn: sqlite3.Connection) -> bool:
    """Re-create the four demo accounts when the demo data changed (e.g. London → Birmingham).

    Only the demo people and everything they own are replaced; accounts people registered
    themselves are kept, and their contacts are re-linked to the demo accounts by e-mail.
    """
    row = conn.execute("SELECT value FROM app_meta WHERE key = 'demo_data_version'").fetchone()
    if row and int(row["value"]) >= DEMO_DATA_VERSION:
        return False
    for old, new in EMAIL_RENAMES.items():
        conn.execute("UPDATE contacts SET email = ? WHERE email = ?", (new, old))
    emails = tuple(EMAIL_RENAMES) + DEMO_EMAILS
    conn.execute(f"DELETE FROM users WHERE email IN ({','.join('?' * len(emails))})", emails)
    if conn.execute("SELECT 1 FROM users WHERE id IN (1, 2, 3, 4)").fetchone():
        conn.commit()
        return False  # ids taken by real accounts: leave the data alone
    seed(conn)
    conn.execute(
        "UPDATE contacts SET contact_user_id = (SELECT id FROM users WHERE users.email = contacts.email) "
        "WHERE contact_user_id IS NULL AND email IS NOT NULL"
    )
    conn.commit()
    return True


def seed_if_empty(conn: sqlite3.Connection) -> bool:
    count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    if count:
        return False
    seed(conn)
    return True


def reset(conn: sqlite3.Connection) -> None:
    for table in TABLES_IN_DELETE_ORDER:
        conn.execute(f"DELETE FROM {table}")
    conn.commit()
    seed(conn)
