"""Data access layer: plain SQL on sqlite3. Routers call these functions.

Kept free of FastAPI so it can be unit-tested on its own.
"""
from __future__ import annotations

import secrets
import sqlite3
import zlib
from datetime import datetime, timedelta, timezone
from typing import Any

import json

from .db import as_dict, as_dicts, now_iso
from .security import hash_password
from .services.geo import haversine, path_length, project_on_path

USER_FIELDS = "id, name, email, initial, avatar_color, avatar, role, uni_verified, university, home_label, home_lat, home_lng"
PREF_BOOLS = ("sunset_reminder", "weather_alerts", "share_during_companion", "auto_theme")
CONTACT_BOOLS = ("can_view_trips", "notify_sos", "is_primary")


SESSION_DAYS = 30
KNOWN_UNIVERSITIES = {"bham.ac.uk": "UoB", "kcl.ac.uk": "KCL", "ucl.ac.uk": "UCL"}
AVATAR_COLORS = ("#4F46E5", "#0EA5E9", "#F97316", "#DB2777", "#16A34A", "#9333EA", "#CA8A04")


class NotFound(Exception):
    """Raised when a row does not exist or does not belong to the caller."""


class Conflict(Exception):
    """Raised when a unique value (e.g. an e-mail address) is already taken."""


def normalize_email(email: str) -> str:
    return email.strip().lower()


# ---------------------------------------------------------------- users & sessions
def list_demo_users(conn: sqlite3.Connection, emails: tuple[str, ...]) -> list[dict]:
    marks = ",".join("?" * len(emails))
    rows = conn.execute(
        f"SELECT name, email, initial, avatar_color, avatar, role, university FROM users WHERE email IN ({marks}) ORDER BY id",
        emails,
    ).fetchall()
    return as_dicts(rows)


def auth_by_email(conn: sqlite3.Connection, email: str) -> tuple[int, str | None] | None:
    row = conn.execute("SELECT id, password_hash FROM users WHERE email = ?", (normalize_email(email),)).fetchone()
    return (row["id"], row["password_hash"]) if row else None


def create_user(conn: sqlite3.Connection, name: str, email: str, password: str) -> dict:
    email = normalize_email(email)
    if conn.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
        raise Conflict
    name = name.strip()
    domain = email.rsplit("@", 1)[-1]
    student = domain.endswith(".ac.uk")
    university = (KNOWN_UNIVERSITIES.get(domain) or domain.split(".")[0].upper()) if student else None
    color = AVATAR_COLORS[zlib.crc32(email.encode()) % len(AVATAR_COLORS)]
    cur = conn.execute(
        "INSERT INTO users (name, email, initial, avatar_color, role, uni_verified, university, password_hash, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (name, email, name[:1].upper(), color, "student" if student else "contact", int(student), university,
         hash_password(password), now_iso()),
    )
    user_id = cur.lastrowid
    conn.execute("INSERT INTO preferences (user_id) VALUES (?)", (user_id,))
    # Anyone who already added this e-mail as a trusted contact is now linked to the account.
    conn.execute("UPDATE contacts SET contact_user_id = ? WHERE email = ? AND contact_user_id IS NULL", (user_id, email))
    conn.commit()
    return get_user(conn, user_id)  # type: ignore[arg-type,return-value]


def set_password(conn: sqlite3.Connection, user_id: int, password: str) -> None:
    conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (hash_password(password), user_id))
    conn.commit()


def get_user(conn: sqlite3.Connection, user_id: int) -> dict | None:
    row = conn.execute(f"SELECT {USER_FIELDS} FROM users WHERE id = ?", (user_id,)).fetchone()
    return as_dict(row, ("uni_verified",))


def update_user(conn: sqlite3.Connection, user_id: int, changes: dict[str, Any]) -> dict:
    allowed = {"name", "home_label", "home_lat", "home_lng"}
    changes = {k: v for k, v in changes.items() if k in allowed}
    if "name" in changes and changes["name"]:
        changes["initial"] = changes["name"].strip()[:1].upper()
    if changes:
        cols = ", ".join(f"{k} = ?" for k in changes)
        conn.execute(f"UPDATE users SET {cols} WHERE id = ?", (*changes.values(), user_id))
        conn.commit()
    user = get_user(conn, user_id)
    if user is None:
        raise NotFound
    return user


def create_session(conn: sqlite3.Connection, user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    expires = (datetime.now(timezone.utc) + timedelta(days=SESSION_DAYS)).isoformat(timespec="seconds")
    conn.execute(
        "INSERT INTO sessions (token, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
        (token, user_id, now_iso(), expires),
    )
    conn.commit()
    return token


def user_by_token(conn: sqlite3.Connection, token: str) -> dict | None:
    row = conn.execute(
        f"SELECT {', '.join('u.' + f.strip() for f in USER_FIELDS.split(','))} "
        "FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.token = ? AND s.expires_at > ?",
        (token, now_iso()),
    ).fetchone()
    return as_dict(row, ("uni_verified",))


def delete_session(conn: sqlite3.Connection, token: str) -> None:
    conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
    conn.commit()


# ---------------------------------------------------------------- preferences
def get_preferences(conn: sqlite3.Connection, user_id: int) -> dict:
    row = conn.execute("SELECT * FROM preferences WHERE user_id = ?", (user_id,)).fetchone()
    if row is None:
        conn.execute("INSERT INTO preferences (user_id) VALUES (?)", (user_id,))
        conn.commit()
        row = conn.execute("SELECT * FROM preferences WHERE user_id = ?", (user_id,)).fetchone()
    return as_dict(row, PREF_BOOLS)  # type: ignore[return-value]


def update_preferences(conn: sqlite3.Connection, user_id: int, changes: dict[str, Any]) -> dict:
    get_preferences(conn, user_id)  # make sure the row exists
    allowed = {
        "language", "theme", "sunset_reminder", "sunset_offset_min", "weather_alerts",
        "share_during_companion", "no_response_seconds", "auto_delete_days", "auto_theme",
    }
    changes = {k: (int(v) if isinstance(v, bool) else v) for k, v in changes.items() if k in allowed}
    if changes:
        cols = ", ".join(f"{k} = ?" for k in changes)
        conn.execute(f"UPDATE preferences SET {cols} WHERE user_id = ?", (*changes.values(), user_id))
        conn.commit()
    return get_preferences(conn, user_id)


# ---------------------------------------------------------------- contacts
CONTACT_SELECT = (
    "SELECT c.id, c.owner_id, c.contact_user_id, c.name, c.email, c.phone, c.relation, c.can_view_trips, "
    "c.notify_sos, c.is_primary, c.created_at, u.initial AS initial, u.avatar_color AS avatar_color, u.avatar AS avatar "
    "FROM contacts c LEFT JOIN users u ON u.id = c.contact_user_id "
)


def _contact_out(row: sqlite3.Row) -> dict:
    data = as_dict(row, CONTACT_BOOLS) or {}
    data["initial"] = data.get("initial") or (data["name"][:1].upper() if data.get("name") else "?")
    data["avatar_color"] = data.get("avatar_color") or "#64748B"
    return data


def list_contacts(conn: sqlite3.Connection, owner_id: int) -> list[dict]:
    rows = conn.execute(CONTACT_SELECT + "WHERE c.owner_id = ? ORDER BY c.is_primary DESC, c.id", (owner_id,)).fetchall()
    return [_contact_out(r) for r in rows]


def get_contact(conn: sqlite3.Connection, owner_id: int, contact_id: int) -> dict:
    row = conn.execute(CONTACT_SELECT + "WHERE c.owner_id = ? AND c.id = ?", (owner_id, contact_id)).fetchone()
    if row is None:
        raise NotFound
    return _contact_out(row)


def create_contact(conn: sqlite3.Connection, owner_id: int, data: dict[str, Any]) -> dict:
    # Link to a WalkGuard account when the e-mail belongs to one (they can then see shared trips).
    email = normalize_email(data["email"]) if data.get("email") else None
    linked = None
    if email:
        row = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        linked = row["id"] if row and row["id"] != owner_id else None
    cur = conn.execute(
        "INSERT INTO contacts (owner_id, contact_user_id, name, email, phone, relation, can_view_trips, notify_sos, "
        "is_primary, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            owner_id, linked, data["name"].strip(), email, data.get("phone"), data.get("relation"),
            int(data.get("can_view_trips", True)), int(data.get("notify_sos", True)), int(data.get("is_primary", False)),
            now_iso(),
        ),
    )
    conn.commit()
    return get_contact(conn, owner_id, cur.lastrowid)  # type: ignore[arg-type]


def update_contact(conn: sqlite3.Connection, owner_id: int, contact_id: int, changes: dict[str, Any]) -> dict:
    get_contact(conn, owner_id, contact_id)
    allowed = {"name", "email", "phone", "relation", "can_view_trips", "notify_sos", "is_primary"}
    changes = {k: (int(v) if isinstance(v, bool) else v) for k, v in changes.items() if k in allowed}
    if "email" in changes:
        changes["email"] = normalize_email(changes["email"]) if changes["email"] else None
        row = conn.execute("SELECT id FROM users WHERE email = ?", (changes["email"],)).fetchone() if changes["email"] else None
        changes["contact_user_id"] = row["id"] if row and row["id"] != owner_id else None
    if changes:
        cols = ", ".join(f"{k} = ?" for k in changes)
        conn.execute(f"UPDATE contacts SET {cols} WHERE id = ? AND owner_id = ?", (*changes.values(), contact_id, owner_id))
        conn.commit()
    return get_contact(conn, owner_id, contact_id)


def delete_contact(conn: sqlite3.Connection, owner_id: int, contact_id: int) -> None:
    cur = conn.execute("DELETE FROM contacts WHERE id = ? AND owner_id = ?", (contact_id, owner_id))
    conn.commit()
    if cur.rowcount == 0:
        raise NotFound


# ---------------------------------------------------------------- trips
TRIP_FIELDS = (
    "t.id, t.user_id, t.origin_label, t.dest_label, t.route_kind, t.distance_m, t.status, t.transport, "
    "t.started_at, t.eta, t.ended_at, t.last_seen_at, t.battery_level, t.battery_charging, t.battery_low_at"
)


def list_trips(conn: sqlite3.Connection, user_id: int, limit: int = 50) -> list[dict]:
    rows = conn.execute(
        f"SELECT {TRIP_FIELDS}, f.rating AS rating, "
        "(SELECT COUNT(*) FROM safety_checks c WHERE c.trip_id = t.id) AS safety_checks "
        "FROM trips t LEFT JOIN route_feedback f ON f.trip_id = t.id "
        "WHERE t.user_id = ? ORDER BY t.started_at DESC LIMIT ?",
        (user_id, limit),
    ).fetchall()
    return as_dicts(rows)


def active_trip(conn: sqlite3.Connection, user_id: int) -> dict | None:
    row = conn.execute(
        f"SELECT {TRIP_FIELDS} FROM trips t WHERE t.user_id = ? AND t.status = 'active' "
        "ORDER BY t.started_at DESC LIMIT 1",
        (user_id,),
    ).fetchone()
    trip = as_dict(row)
    if trip:
        loc = conn.execute(
            "SELECT lat, lng, accuracy_m, recorded_at FROM locations WHERE trip_id = ? ORDER BY recorded_at DESC LIMIT 1",
            (trip["id"],),
        ).fetchone()
        trip["last_location"] = as_dict(loc)
    return trip


WALK_SPEED = 1.35  # m/s


class Forbidden(Exception):
    """The caller may not see or change this row."""


def _iso_in(seconds: float) -> str:
    return (datetime.now(timezone.utc) + timedelta(seconds=seconds)).isoformat(timespec="seconds")


def start_trip(conn: sqlite3.Connection, user_id: int, data: dict[str, Any]) -> dict:
    """Start Companion Mode. Any trip still active is closed first (one at a time)."""
    now = now_iso()
    conn.execute("UPDATE trips SET status = 'ended', ended_at = ? WHERE user_id = ? AND status = 'active'", (now, user_id))
    o, d = data["origin"], data["dest"]
    points = [[round(p[0], 6), round(p[1], 6)] for p in data["points"]]
    cur = conn.execute(
        "INSERT INTO trips (user_id, origin_label, origin_lat, origin_lng, dest_label, dest_lat, dest_lng, route_kind, "
        "route_geojson, distance_m, status, transport, started_at, eta) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active', 'walking', ?, ?)",
        (user_id, o["label"], o["lat"], o["lng"], d["label"], d["lat"], d["lng"], data["route_kind"], json.dumps(points),
         round(data["distance_m"]), now, _iso_in(data["duration_s"])),
    )
    trip_id = cur.lastrowid
    conn.execute(
        "INSERT INTO locations (trip_id, lat, lng, accuracy_m, speed_mps, recorded_at) VALUES (?, ?, ?, NULL, NULL, ?)",
        (trip_id, o["lat"], o["lng"], now),
    )
    conn.commit()
    return get_trip(conn, trip_id)  # type: ignore[return-value]


def get_trip(conn: sqlite3.Connection, trip_id: int) -> dict | None:
    row = conn.execute(
        f"SELECT {TRIP_FIELDS}, t.origin_lat, t.origin_lng, t.dest_lat, t.dest_lng, t.route_geojson, f.rating AS rating "
        "FROM trips t LEFT JOIN route_feedback f ON f.trip_id = t.id WHERE t.id = ?",
        (trip_id,),
    ).fetchone()
    trip = as_dict(row)
    if trip is None:
        return None
    trip["points"] = json.loads(trip.pop("route_geojson") or "[]")
    loc = conn.execute(
        "SELECT lat, lng, accuracy_m, speed_mps, recorded_at FROM locations WHERE trip_id = ? ORDER BY id DESC LIMIT 1",
        (trip_id,),
    ).fetchone()
    trip["last_location"] = as_dict(loc)
    trip["progress"] = _progress(trip)
    return trip


def _progress(trip: dict) -> dict:
    """How far along the planned route the latest location is."""
    loc = trip.get("last_location")
    points = [tuple(p) for p in trip.get("points") or []]
    if not loc or len(points) < 2:
        return {"remaining_m": trip.get("distance_m"), "fraction": 0.0, "off_route_m": 0.0}
    here = (loc["lat"], loc["lng"])
    total = path_length(points)
    along, off = project_on_path(points, here)
    remaining = max(total - along, 0.0)
    if off > 50 and trip.get("dest_lat") is not None:
        # Walking a different way: estimate from the straight line instead.
        remaining = max(remaining, haversine(here, (trip["dest_lat"], trip["dest_lng"])) * 1.2)
    return {
        "remaining_m": round(remaining),
        "fraction": round(min(along / total, 1.0), 3) if total else 0.0,
        "off_route_m": round(off),
    }


def can_view_trip(conn: sqlite3.Connection, viewer_id: int, trip: dict) -> bool:
    """The walker, or a trusted contact they allowed to see trips while sharing is on."""
    if trip["user_id"] == viewer_id:
        return True
    in_alert = conn.execute(
        "SELECT 1 FROM alerts a JOIN contacts c ON c.owner_id = a.user_id AND c.contact_user_id = ? AND c.notify_sos = 1 "
        "WHERE a.user_id = ? AND a.status = 'active'",
        (viewer_id, trip["user_id"]),
    ).fetchone()
    if in_alert:
        return True  # an SOS / no-response alert always shares the location with SOS contacts
    allowed = conn.execute(
        "SELECT 1 FROM contacts WHERE owner_id = ? AND contact_user_id = ? AND can_view_trips = 1",
        (trip["user_id"], viewer_id),
    ).fetchone()
    return bool(allowed) and trip["status"] == "active" and get_preferences(conn, trip["user_id"])["share_during_companion"]


def _own_trip(conn: sqlite3.Connection, user_id: int, trip_id: int) -> dict:
    trip = get_trip(conn, trip_id)
    if trip is None:
        raise NotFound
    if trip["user_id"] != user_id:
        raise Forbidden
    return trip


def add_location(conn: sqlite3.Connection, user_id: int, trip_id: int, data: dict[str, Any]) -> dict:
    trip = _own_trip(conn, user_id, trip_id)
    if trip["status"] != "active":
        raise Forbidden
    conn.execute(
        "INSERT INTO locations (trip_id, lat, lng, accuracy_m, speed_mps, recorded_at) VALUES (?, ?, ?, ?, ?, ?)",
        (trip_id, data["lat"], data["lng"], data.get("accuracy_m"), data.get("speed_mps"), now_iso()),
    )
    trip = get_trip(conn, trip_id)  # type: ignore[assignment]
    speed = data.get("speed_mps") or WALK_SPEED
    speed = min(max(speed, 0.8), 25.0)  # demo "fast-forward" may send higher speeds
    eta = _iso_in(trip["progress"]["remaining_m"] / speed)
    conn.execute("UPDATE trips SET eta = ? WHERE id = ?", (eta, trip_id))
    conn.commit()
    trip["eta"] = eta
    return trip


def end_trip(conn: sqlite3.Connection, user_id: int, trip_id: int, status: str) -> dict:
    trip = _own_trip(conn, user_id, trip_id)
    if trip["status"] == "active":
        conn.execute("UPDATE trips SET status = ?, ended_at = ? WHERE id = ?", (status, now_iso(), trip_id))
        conn.commit()
    return get_trip(conn, trip_id)  # type: ignore[return-value]


def save_feedback(conn: sqlite3.Connection, user_id: int, trip_id: int, rating: int, issues: list[str]) -> dict:
    _own_trip(conn, user_id, trip_id)
    conn.execute(
        "INSERT INTO route_feedback (trip_id, rating, issues, created_at) VALUES (?, ?, ?, ?) "
        "ON CONFLICT(trip_id) DO UPDATE SET rating = excluded.rating, issues = excluded.issues",
        (trip_id, rating, json.dumps(issues), now_iso()),
    )
    conn.commit()
    return get_trip(conn, trip_id)  # type: ignore[return-value]


# ---------------------------------------------------------------- sharing
def sharing_outgoing(conn: sqlite3.Connection, user_id: int) -> dict:
    prefs = get_preferences(conn, user_id)
    trip = active_trip(conn, user_id)
    people = [c for c in list_contacts(conn, user_id)]
    sharing_now = bool(trip and prefs["share_during_companion"] and any(p["can_view_trips"] for p in people))
    return {
        "sharing_now": sharing_now,
        "active_trip_id": trip["id"] if trip else None,
        "share_during_companion": prefs["share_during_companion"],
        "people": people,
    }


def sharing_incoming(conn: sqlite3.Connection, user_id: int) -> list[dict]:
    """People who list this user as a trusted contact allowed to view trips."""
    rows = conn.execute(
        "SELECT u.id AS user_id, u.name, u.initial, u.avatar_color, u.avatar, c.relation "
        "FROM contacts c JOIN users u ON u.id = c.owner_id "
        "WHERE c.contact_user_id = ? AND c.can_view_trips = 1 ORDER BY u.name",
        (user_id,),
    ).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        prefs = get_preferences(conn, item["user_id"])
        trip = active_trip(conn, item["user_id"]) if prefs["share_during_companion"] else None
        item["sharing"] = trip is not None
        item["trip"] = trip
        alert = conn.execute(
            "SELECT a.kind FROM alerts a JOIN contacts c ON c.owner_id = a.user_id AND c.contact_user_id = ? "
            "AND c.notify_sos = 1 WHERE a.user_id = ? AND a.status = 'active' ORDER BY a.id DESC LIMIT 1",
            (user_id, item["user_id"]),
        ).fetchone()
        item["alert"] = alert["kind"] if alert else None
        result.append(item)
    result.sort(key=lambda r: (r["alert"] is None, not r["sharing"], r["name"]))
    return result


def stop_all_sharing(conn: sqlite3.Connection, user_id: int) -> dict:
    update_preferences(conn, user_id, {"share_during_companion": False})
    return sharing_outgoing(conn, user_id)


# ---------------------------------------------------------------- privacy
def delete_user_data(conn: sqlite3.Connection, user_id: int) -> dict:
    counts = {}
    for table, where in (
        ("trips", "user_id = ?"),
        ("alerts", "user_id = ?"),
        ("walk_requests", "user_id = ?"),
        ("reports", "reporter_id = ?"),
    ):
        cur = conn.execute(f"DELETE FROM {table} WHERE {where}", (user_id,))
        counts[table] = cur.rowcount
    conn.commit()
    return counts


# ---------------------------------------------------------------- avatars
AVATAR_FACE_PATTERN = r"^face:[0-4],[0-5],[0-3]$"
PHOTO_MAX_BYTES = 400_000
PHOTO_TYPES = {"image/jpeg": b"\xff\xd8\xff", "image/png": b"\x89PNG", "image/webp": b"RIFF"}


def set_avatar(conn: sqlite3.Connection, user_id: int, avatar: str | None, color: str | None) -> dict:
    """Default face (None) or a custom illustrated face; optionally a new avatar colour."""
    conn.execute("UPDATE users SET avatar = ? WHERE id = ?", (avatar, user_id))
    if color:
        conn.execute("UPDATE users SET avatar_color = ? WHERE id = ?", (color, user_id))
    conn.execute("DELETE FROM avatar_photos WHERE user_id = ?", (user_id,))
    conn.commit()
    return get_user(conn, user_id)  # type: ignore[return-value]


def set_avatar_photo(conn: sqlite3.Connection, user_id: int, mime: str, data: bytes) -> dict:
    if mime not in PHOTO_TYPES or not data.startswith(PHOTO_TYPES[mime]) or len(data) > PHOTO_MAX_BYTES:
        raise ValueError("unsupported image")
    token = secrets.token_urlsafe(12)
    conn.execute(
        "INSERT INTO avatar_photos (user_id, token, mime, data, updated_at) VALUES (?, ?, ?, ?, ?) "
        "ON CONFLICT(user_id) DO UPDATE SET token = excluded.token, mime = excluded.mime, data = excluded.data, "
        "updated_at = excluded.updated_at",
        (user_id, token, mime, data, now_iso()),
    )
    conn.execute("UPDATE users SET avatar = ? WHERE id = ?", (f"photo:{user_id}/{token}", user_id))
    conn.commit()
    return get_user(conn, user_id)  # type: ignore[return-value]


def avatar_photo(conn: sqlite3.Connection, user_id: int, token: str) -> tuple[str, bytes] | None:
    row = conn.execute("SELECT mime, data, token FROM avatar_photos WHERE user_id = ?", (user_id,)).fetchone()
    if row is None or not secrets.compare_digest(row["token"], token):
        return None
    return row["mime"], bytes(row["data"])


# ---------------------------------------------------------------- cache
def cache_get(conn: sqlite3.Connection, key: str) -> dict | None:
    row = conn.execute("SELECT payload, fetched_at FROM api_cache WHERE key = ?", (key,)).fetchone()
    return as_dict(row)


def cache_put(conn: sqlite3.Connection, key: str, payload: str) -> None:
    conn.execute(
        "INSERT INTO api_cache (key, payload, fetched_at) VALUES (?, ?, ?) "
        "ON CONFLICT(key) DO UPDATE SET payload = excluded.payload, fetched_at = excluded.fetched_at",
        (key, payload, now_iso()),
    )
    conn.commit()
