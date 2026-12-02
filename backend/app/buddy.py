"""Walk Together: verified students heading the same way at the same time walk home together.

Matching rules (kept simple and explainable to users):
* both people are verified university students;
* they set off within MAX_TIME_GAP of each other;
* they start within MAX_START_M of each other (same campus / station);
* their destinations are within MAX_END_M (same part of town).

Privacy: other students only see a first name, the university badge, the
destination *area* label and how far their own destination is — never a home
address. The meeting point is a busy public place near both starts.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone

from . import repo
from .db import as_dict, as_dicts, now_iso
from .services.geo import haversine
from .services.places import PLACES

MAX_TIME_GAP = timedelta(minutes=45)
MAX_START_M = 1000
MAX_END_M = 3000
ACTIVE = ("invited", "meeting", "walking")
QUICK_REPLIES = ("at_entrance", "running_late", "wearing", "on_my_way", "here")


class NotAllowed(Exception):
    """E.g. not a verified student, or the match isn't in a state that allows this."""


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _first_name(name: str) -> str:
    return name.split(" ")[0]


def _public_user(conn: sqlite3.Connection, user_id: int) -> dict:
    u = repo.get_user(conn, user_id) or {}
    return {
        "id": u.get("id"), "name": _first_name(u.get("name", "")), "initial": u.get("initial"),
        "avatar_color": u.get("avatar_color"), "avatar": u.get("avatar"), "uni_verified": u.get("uni_verified"), "university": u.get("university"),
    }


def _require_student(conn: sqlite3.Connection, user_id: int) -> dict:
    user = repo.get_user(conn, user_id)
    if not user or not user["uni_verified"]:
        raise NotAllowed("Walk Together is for verified university students")
    return user


def _blocked_ids(conn: sqlite3.Connection, user_id: int) -> set[int]:
    rows = conn.execute(
        "SELECT target_id AS other FROM reports WHERE reporter_id = ? UNION SELECT reporter_id FROM reports WHERE target_id = ?",
        (user_id, user_id),
    ).fetchall()
    return {r["other"] for r in rows}


# ---------------------------------------------------------------- requests
def my_request(conn: sqlite3.Connection, user_id: int) -> dict | None:
    return as_dict(conn.execute(
        "SELECT * FROM walk_requests WHERE user_id = ? AND status IN ('open', 'matched') ORDER BY id DESC LIMIT 1", (user_id,)
    ).fetchone())


def create_request(conn: sqlite3.Connection, user_id: int, origin: dict, dest: dict, depart_in_min: int) -> dict:
    _require_student(conn, user_id)
    if active_match(conn, user_id):
        raise NotAllowed("Finish your current Walk Together first")
    conn.execute("UPDATE walk_requests SET status = 'closed' WHERE user_id = ? AND status = 'open'", (user_id,))
    depart = (_now() + timedelta(minutes=depart_in_min)).isoformat(timespec="seconds")
    cur = conn.execute(
        "INSERT INTO walk_requests (user_id, from_area, to_area, from_lat, from_lng, to_lat, to_lng, depart_at, status, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'open', ?)",
        (user_id, origin["label"], dest["label"], origin["lat"], origin["lng"], dest["lat"], dest["lng"], depart, now_iso()),
    )
    conn.commit()
    return as_dict(conn.execute("SELECT * FROM walk_requests WHERE id = ?", (cur.lastrowid,)).fetchone())  # type: ignore[return-value]


def cancel_request(conn: sqlite3.Connection, user_id: int) -> None:
    conn.execute("UPDATE walk_requests SET status = 'closed' WHERE user_id = ? AND status = 'open'", (user_id,))
    conn.commit()


def suggestions(conn: sqlite3.Connection, user_id: int) -> list[dict]:
    """Open requests from other students that fit mine, best first."""
    mine = my_request(conn, user_id)
    if not mine or mine["status"] != "open" or mine["from_lat"] is None:
        return []
    blocked = _blocked_ids(conn, user_id)
    depart = datetime.fromisoformat(mine["depart_at"])
    rows = conn.execute(
        "SELECT r.* FROM walk_requests r JOIN users u ON u.id = r.user_id "
        "WHERE r.status = 'open' AND r.user_id != ? AND u.uni_verified = 1 AND r.from_lat IS NOT NULL",
        (user_id,),
    ).fetchall()
    pending = {r["request_b"]: r["id"] for r in conn.execute(
        "SELECT id, request_b FROM buddy_matches WHERE request_a = ? AND status = 'invited'", (mine["id"],)
    ).fetchall()}
    result = []
    for r in rows:
        if r["user_id"] in blocked:
            continue
        gap = abs(datetime.fromisoformat(r["depart_at"]) - depart)
        start_m = haversine((mine["from_lat"], mine["from_lng"]), (r["from_lat"], r["from_lng"]))
        end_m = haversine((mine["to_lat"], mine["to_lng"]), (r["to_lat"], r["to_lng"]))
        if gap > MAX_TIME_GAP or start_m > MAX_START_M or end_m > MAX_END_M:
            continue
        result.append({
            "request_id": r["id"], "person": _public_user(conn, r["user_id"]),
            "from_area": r["from_area"], "to_area": r["to_area"], "depart_at": r["depart_at"],
            "start_m": round(start_m), "end_m": round(end_m), "gap_min": round(gap.total_seconds() / 60),
            "invited_match_id": pending.get(r["id"]),
        })
    result.sort(key=lambda m: (m["end_m"] + m["start_m"] + 40 * m["gap_min"]))
    return result


# ---------------------------------------------------------------- matches
def _meeting_point(a: sqlite3.Row, b: sqlite3.Row) -> dict:
    """A well-known public place near both starting points (campus entrance, station)."""
    mid = ((a["from_lat"] + b["from_lat"]) / 2, (a["from_lng"] + b["from_lng"]) / 2)
    best = min(PLACES, key=lambda p: haversine(mid, (p["lat"], p["lng"])))
    if haversine(mid, (best["lat"], best["lng"])) <= 600:
        return {"label": best["label"], "detail": best["detail"], "lat": best["lat"], "lng": best["lng"]}
    return {"label": a["from_area"], "detail": "", "lat": a["from_lat"], "lng": a["from_lng"]}


def _match_row(conn: sqlite3.Connection, match_id: int) -> sqlite3.Row:
    row = conn.execute(
        "SELECT m.*, ra.user_id AS user_a, rb.user_id AS user_b FROM buddy_matches m "
        "JOIN walk_requests ra ON ra.id = m.request_a JOIN walk_requests rb ON rb.id = m.request_b WHERE m.id = ?",
        (match_id,),
    ).fetchone()
    if row is None:
        raise repo.NotFound
    return row


def _member(row: sqlite3.Row, user_id: int) -> None:
    if user_id not in (row["user_a"], row["user_b"]):
        raise repo.NotFound  # don't reveal other people's matches


def invite(conn: sqlite3.Connection, user_id: int, request_id: int) -> dict:
    _require_student(conn, user_id)
    mine = my_request(conn, user_id)
    if not mine or mine["status"] != "open":
        raise NotAllowed("Post your own trip first")
    if request_id not in {s["request_id"] for s in suggestions(conn, user_id)}:
        raise NotAllowed("That walk is no longer available")
    existing = conn.execute(
        "SELECT id FROM buddy_matches WHERE request_a = ? AND request_b = ? AND status = 'invited'", (mine["id"], request_id)
    ).fetchone()
    if existing:
        return match_detail(conn, user_id, existing["id"])
    cur = conn.execute(
        "INSERT INTO buddy_matches (request_a, request_b, status, created_at) VALUES (?, ?, 'invited', ?)",
        (mine["id"], request_id, now_iso()),
    )
    conn.commit()
    return match_detail(conn, user_id, cur.lastrowid)  # type: ignore[arg-type]


def respond_invite(conn: sqlite3.Connection, user_id: int, match_id: int, accept: bool) -> dict:
    row = _match_row(conn, match_id)
    if row["user_b"] != user_id:
        raise repo.NotFound
    if row["status"] != "invited":
        raise NotAllowed("This invitation has already been answered")
    if accept:
        a = conn.execute("SELECT * FROM walk_requests WHERE id = ?", (row["request_a"],)).fetchone()
        b = conn.execute("SELECT * FROM walk_requests WHERE id = ?", (row["request_b"],)).fetchone()
        point = _meeting_point(a, b)
        conn.execute("UPDATE buddy_matches SET status = 'meeting', meet_point = ? WHERE id = ?", (json.dumps(point), match_id))
        conn.execute("UPDATE walk_requests SET status = 'matched' WHERE id IN (?, ?)", (row["request_a"], row["request_b"]))
        # Any other invitations involving either request are withdrawn.
        conn.execute(
            "UPDATE buddy_matches SET status = 'left' WHERE id != ? AND status = 'invited' "
            "AND (request_a IN (?, ?) OR request_b IN (?, ?))",
            (match_id, row["request_a"], row["request_b"], row["request_a"], row["request_b"]),
        )
    else:
        conn.execute("UPDATE buddy_matches SET status = 'left' WHERE id = ?", (match_id,))
    conn.commit()
    return match_detail(conn, user_id, match_id)


NEXT_STATUS = {"meeting": {"walking", "left"}, "walking": {"arrived", "left"}}


def set_status(conn: sqlite3.Connection, user_id: int, match_id: int, status: str) -> dict:
    row = _match_row(conn, match_id)
    _member(row, user_id)
    if status == "left" and row["status"] == "invited" and row["user_a"] == user_id:
        pass  # withdrawing an invitation
    elif status not in NEXT_STATUS.get(row["status"], set()):
        raise NotAllowed(f"Can't go from {row['status']} to {status}")
    conn.execute("UPDATE buddy_matches SET status = ? WHERE id = ?", (status, match_id))
    if status in ("arrived", "left"):
        conn.execute("UPDATE walk_requests SET status = 'closed' WHERE id IN (?, ?)", (row["request_a"], row["request_b"]))
        if status == "left" and row["status"] == "invited":
            conn.execute("UPDATE walk_requests SET status = 'open' WHERE id = ?", (row["request_a"],))
    conn.commit()
    return match_detail(conn, user_id, match_id)


def send_message(conn: sqlite3.Connection, user_id: int, match_id: int, text: str) -> dict:
    row = _match_row(conn, match_id)
    _member(row, user_id)
    if row["status"] not in ("meeting", "walking"):
        raise NotAllowed("Chat is open once the invitation is accepted")
    conn.execute(
        "INSERT INTO messages (match_id, sender_id, text, created_at) VALUES (?, ?, ?, ?)", (match_id, user_id, text.strip(), now_iso())
    )
    conn.commit()
    return match_detail(conn, user_id, match_id)


def report(conn: sqlite3.Connection, user_id: int, match_id: int, reason: str) -> dict:
    row = _match_row(conn, match_id)
    _member(row, user_id)
    other = row["user_b"] if row["user_a"] == user_id else row["user_a"]
    conn.execute(
        "INSERT INTO reports (reporter_id, target_id, match_id, reason, created_at) VALUES (?, ?, ?, ?, ?)",
        (user_id, other, match_id, reason, now_iso()),
    )
    if row["status"] in ACTIVE:
        conn.execute("UPDATE buddy_matches SET status = 'left' WHERE id = ?", (match_id,))
        conn.execute("UPDATE walk_requests SET status = 'closed' WHERE id IN (?, ?)", (row["request_a"], row["request_b"]))
    conn.commit()
    return match_detail(conn, user_id, match_id)


def match_detail(conn: sqlite3.Connection, user_id: int, match_id: int) -> dict:
    row = _match_row(conn, match_id)
    _member(row, user_id)
    mine_id, theirs_id = (row["request_a"], row["request_b"]) if row["user_a"] == user_id else (row["request_b"], row["request_a"])
    theirs = conn.execute("SELECT * FROM walk_requests WHERE id = ?", (theirs_id,)).fetchone()
    mine = conn.execute("SELECT * FROM walk_requests WHERE id = ?", (mine_id,)).fetchone()
    other = row["user_b"] if row["user_a"] == user_id else row["user_a"]
    return {
        "id": row["id"],
        "status": row["status"],
        "role": "inviter" if row["user_a"] == user_id else "invitee",
        "meet_point": json.loads(row["meet_point"]) if row["meet_point"] else None,
        "buddy": _public_user(conn, other),
        "buddy_request": {"from_area": theirs["from_area"], "to_area": theirs["to_area"], "depart_at": theirs["depart_at"]},
        "my_request": {"from_area": mine["from_area"], "to_area": mine["to_area"], "depart_at": mine["depart_at"],
                       "from_lat": mine["from_lat"], "from_lng": mine["from_lng"]},
        "messages": as_dicts(conn.execute(
            "SELECT id, sender_id, text, created_at FROM messages WHERE match_id = ? ORDER BY id", (match_id,)
        ).fetchall()),
        "reported": bool(conn.execute(
            "SELECT 1 FROM reports WHERE reporter_id = ? AND match_id = ?", (user_id, match_id)
        ).fetchone()),
        "created_at": row["created_at"],
    }


def active_match(conn: sqlite3.Connection, user_id: int) -> dict | None:
    row = conn.execute(
        "SELECT m.id FROM buddy_matches m JOIN walk_requests ra ON ra.id = m.request_a JOIN walk_requests rb ON rb.id = m.request_b "
        "WHERE m.status IN ('meeting', 'walking') AND ? IN (ra.user_id, rb.user_id) ORDER BY m.id DESC LIMIT 1",
        (user_id,),
    ).fetchone()
    return match_detail(conn, user_id, row["id"]) if row else None


def invitations(conn: sqlite3.Connection, user_id: int) -> list[dict]:
    """Invitations waiting for me to answer."""
    rows = conn.execute(
        "SELECT m.id FROM buddy_matches m JOIN walk_requests rb ON rb.id = m.request_b "
        "WHERE m.status = 'invited' AND rb.user_id = ? ORDER BY m.id DESC",
        (user_id,),
    ).fetchall()
    return [match_detail(conn, user_id, r["id"]) for r in rows]


def overview(conn: sqlite3.Connection, user_id: int) -> dict:
    user = repo.get_user(conn, user_id) or {}
    return {
        "eligible": bool(user.get("uni_verified")),
        "request": my_request(conn, user_id),
        "suggestions": suggestions(conn, user_id),
        "invitations": invitations(conn, user_id),
        "active": active_match(conn, user_id),
    }
