"""Database layer tests — need only the Python standard library + pytest."""
from datetime import date, datetime, timezone

import pytest

from app import repo
from app.db import SCHEMA_VERSION, connect, init_db
from app.seed import DEMO_EMAILS, DEMO_PASSWORD, ensure_demo_credentials, reset, seed
from app.security import hash_password, verify_password
from app.services.sun import sun_context, sunset_utc


@pytest.fixture()
def conn():
    c = connect(":memory:")
    init_db(c)
    seed(c)
    yield c
    c.close()


def test_schema_has_all_tables(conn):
    names = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    expected = {
        "users", "sessions", "preferences", "contacts", "trips", "locations", "safety_checks", "alerts",
        "alert_deliveries", "alert_responses", "walk_requests", "buddy_matches", "messages", "reports",
        "route_feedback", "api_cache",
    }
    assert expected <= names


def test_demo_users_and_session(conn):
    users = repo.list_demo_users(conn, DEMO_EMAILS)
    assert [u["name"] for u in users] == ["Emily Carter", "Mum", "Alex Johnson", "Jack Taylor"]
    assert "password_hash" not in users[0]
    assert repo.get_user(conn, 1)["uni_verified"] is True and repo.get_user(conn, 1)["university"] == "UoB"
    assert all(u["email"].endswith("@bham.ac.uk") for u in users)
    token = repo.create_session(conn, 1)
    assert repo.user_by_token(conn, token)["id"] == 1
    repo.delete_session(conn, token)
    assert repo.user_by_token(conn, token) is None


def test_preferences_update_and_bools(conn):
    prefs = repo.get_preferences(conn, 1)
    assert prefs["theme"] == "dark" and prefs["sunset_reminder"] is True
    prefs = repo.update_preferences(conn, 1, {"theme": "light", "language": "zh", "sunset_reminder": False, "bogus": 1})
    assert prefs["theme"] == "light" and prefs["language"] == "zh" and prefs["sunset_reminder"] is False
    assert "bogus" not in prefs


def test_contacts_crud_and_ownership(conn):
    contacts = repo.list_contacts(conn, 1)
    assert [c["name"] for c in contacts] == ["Mum", "Alex"]
    assert contacts[0]["is_primary"] is True and contacts[0]["initial"] == "M"
    new = repo.create_contact(conn, 1, {"name": "Sam", "phone": "+44 7700 900999", "relation": "friend"})
    assert new["avatar_color"] == "#64748B" and new["initial"] == "S"
    updated = repo.update_contact(conn, 1, new["id"], {"can_view_trips": False})
    assert updated["can_view_trips"] is False
    with pytest.raises(repo.NotFound):
        repo.update_contact(conn, 2, new["id"], {"name": "Hacker"})  # not Mum's contact
    repo.delete_contact(conn, 1, new["id"])
    with pytest.raises(repo.NotFound):
        repo.delete_contact(conn, 1, new["id"])


def test_trips_history_and_active(conn):
    history = repo.list_trips(conn, 1)
    assert len(history) == 2 and history[0]["rating"] == 4 and history[0]["safety_checks"] == 1
    assert repo.active_trip(conn, 1) is None
    alex = repo.active_trip(conn, 3)
    assert alex["status"] == "active" and 52.4405 <= alex["last_location"]["lat"] <= 52.4508  # somewhere on campus → Selly Oak


def test_sharing_both_directions(conn):
    incoming = repo.sharing_incoming(conn, 1)  # who shares with Fei
    assert [i["name"] for i in incoming] == ["Alex Johnson", "Mum"]  # Alex sharing now, so first
    assert incoming[0]["sharing"] is True and incoming[1]["sharing"] is False
    # Chen lists Fei but with can_view_trips = 0, so Chen must not appear.
    assert all(i["name"] != "Jack Taylor" for i in incoming)
    outgoing = repo.sharing_outgoing(conn, 1)
    assert outgoing["sharing_now"] is False and len(outgoing["people"]) == 2
    # Alex stops sharing -> disappears from Fei's "sharing now".
    repo.stop_all_sharing(conn, 3)
    assert repo.sharing_incoming(conn, 1)[0]["sharing"] is False


def test_delete_my_data_and_reset(conn):
    counts = repo.delete_user_data(conn, 1)
    assert counts["trips"] == 2
    assert repo.list_trips(conn, 1) == []
    assert conn.execute("SELECT COUNT(*) FROM route_feedback").fetchone()[0] == 0  # cascaded
    reset(conn)
    assert len(repo.list_trips(conn, 1)) == 2


def test_cache_roundtrip(conn):
    repo.cache_put(conn, "k", '{"a": 1}')
    repo.cache_put(conn, "k", '{"a": 2}')
    assert repo.cache_get(conn, "k")["payload"] == '{"a": 2}'


def test_london_sunset_is_about_four_pm_in_november():
    s = sunset_utc(51.5074, -0.1278, date(2026, 11, 18))
    assert s is not None
    minutes = s.hour * 60 + s.minute
    assert 15 * 60 + 55 <= minutes <= 16 * 60 + 10  # ~16:01 UTC


def test_sun_context_flags_darkness():
    evening = datetime(2026, 11, 18, 17, 0, tzinfo=timezone.utc)
    ctx = sun_context(51.5, -0.12, evening)
    assert ctx["is_dark"] is True and ctx["minutes_to_sunset"] < 0


def test_password_hashing():
    stored = hash_password("correct horse", iterations=1000)
    assert stored.startswith("pbkdf2_sha256$1000$")
    assert verify_password("correct horse", stored)
    assert not verify_password("wrong", stored)
    assert not verify_password("x", None) and not verify_password("x", "garbage")


def test_demo_accounts_have_passwords(conn):
    user_id, stored = repo.auth_by_email(conn, " EMILY@bham.ac.uk ")
    assert user_id == 1 and verify_password(DEMO_PASSWORD, stored)
    assert repo.auth_by_email(conn, "nobody@example.com") is None


def test_register_links_existing_contacts(conn):
    contact = repo.create_contact(conn, 1, {"name": "Priya", "email": "Priya@Example.com"})
    assert contact["contact_user_id"] is None and contact["email"] == "priya@example.com"
    priya = repo.create_user(conn, "Priya Patel", "priya@example.com", "longpassword")
    assert priya["role"] == "contact" and priya["initial"] == "P"
    assert repo.get_contact(conn, 1, contact["id"])["contact_user_id"] == priya["id"]
    assert [i["name"] for i in repo.sharing_incoming(conn, priya["id"])] == ["Emily Carter"]
    with pytest.raises(repo.Conflict):
        repo.create_user(conn, "Again", "PRIYA@example.com", "longpassword")
    brum = repo.create_user(conn, "Jo", "jo@bham.ac.uk", "longpassword")
    assert brum["university"] == "UoB" and brum["uni_verified"] is True
    student = repo.create_user(conn, "Sam", "sam@ucl.ac.uk", "longpassword")
    assert student["role"] == "student" and student["uni_verified"] is True and student["university"] == "UCL"


def test_expired_session_rejected(conn):
    token = repo.create_session(conn, 1)
    conn.execute("UPDATE sessions SET expires_at = '2000-01-01T00:00:00+00:00' WHERE token = ?", (token,))
    assert repo.user_by_token(conn, token) is None


def test_migrates_v1_database(tmp_path):
    """A database made by version 0.1 (no passwords) is upgraded in place."""
    path = tmp_path / "old.db"
    old = connect(path)
    old.executescript(
        "CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE, initial TEXT NOT NULL,"
        " avatar_color TEXT NOT NULL DEFAULT '#4F46E5', role TEXT NOT NULL DEFAULT 'student', uni_verified INTEGER NOT NULL DEFAULT 0,"
        " university TEXT, home_label TEXT, home_lat REAL, home_lng REAL, created_at TEXT NOT NULL);"
        "CREATE TABLE sessions (token TEXT PRIMARY KEY, user_id INTEGER NOT NULL, created_at TEXT NOT NULL);"
        "CREATE TABLE contacts (id INTEGER PRIMARY KEY, owner_id INTEGER NOT NULL, contact_user_id INTEGER, name TEXT NOT NULL,"
        " phone TEXT, relation TEXT, can_view_trips INTEGER NOT NULL DEFAULT 1, notify_sos INTEGER NOT NULL DEFAULT 1,"
        " is_primary INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL);"
        "INSERT INTO users (id, name, email, initial, created_at) VALUES (1, 'Feixiang Shen', 'fei@kcl.ac.uk', 'F', 'x'),"
        " (2, 'Mum', 'mum@example.com', 'M', 'x');"
        "INSERT INTO sessions VALUES ('old-token', 1, 'x');"
        "INSERT INTO contacts (owner_id, contact_user_id, name, created_at) VALUES (1, 2, 'Mum', 'x');"
    )
    old.commit()
    init_db(old)
    ensure_demo_credentials(old)
    assert old.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
    assert repo.auth_by_email(old, "fei@kcl.ac.uk") is None  # renamed
    assert verify_password(DEMO_PASSWORD, repo.auth_by_email(old, "emily@bham.ac.uk")[1])
    assert repo.user_by_token(old, "old-token") is None
    assert repo.list_contacts(old, 1)[0]["email"] == "mum@bham.ac.uk"
    old.close()


def test_demo_data_upgrade_keeps_registered_accounts(conn):
    from app.seed import upgrade_demo_data
    # Pretend this database was made by the London version, with a real user who added Emily.
    conn.execute("UPDATE users SET email = 'fei@bham.ac.uk', name = 'Feixiang Shen' WHERE id = 1")
    conn.execute("UPDATE contacts SET email = 'fei@bham.ac.uk' WHERE email = 'emily@bham.ac.uk'")
    conn.execute("UPDATE app_meta SET value = '1' WHERE key = 'demo_data_version'")
    conn.commit()
    priya = repo.create_user(conn, "Priya", "priya@bham.ac.uk", "longpassword")
    repo.create_contact(conn, priya["id"], {"name": "Fei", "email": "fei@bham.ac.uk"})

    assert upgrade_demo_data(conn) is True
    assert repo.get_user(conn, 1)["name"] == "Emily Carter" and repo.get_user(conn, 1)["home_label"].startswith("Selly Oak")
    assert repo.get_user(conn, 2)["home_label"] == "Moseley, Birmingham B13"
    assert repo.get_user(conn, priya["id"])["email"] == "priya@bham.ac.uk"           # kept
    linked = repo.list_contacts(conn, priya["id"])[0]
    assert linked["email"] == "emily@bham.ac.uk" and linked["contact_user_id"] == 1  # re-linked
    assert upgrade_demo_data(conn) is False                                          # only once


def test_sunset_uses_uk_date_in_summer_time():
    # 00:30 BST on 1 July is still 30 June in UTC; "today's" sunset must be 1 July's (still ahead).
    now = datetime(2026, 6, 30, 23, 30, tzinfo=timezone.utc)
    ctx = sun_context(52.45, -1.93, now)
    assert ctx["sunset"].startswith("2026-07-01") and ctx["minutes_to_sunset"] > 0 and ctx["is_dark"] is False


def test_avatar_face_photo_and_default(conn):
    emily = conn.execute("SELECT id FROM users WHERE email = ?", (DEMO_EMAILS[0],)).fetchone()["id"]
    assert repo.get_user(conn, emily)["avatar"] is None  # existing avatars keep the default face
    me = repo.set_avatar(conn, emily, "face:1,2,3", "#3442B8")
    assert me["avatar"] == "face:1,2,3" and me["avatar_color"] == "#3442B8"
    # Contacts and incoming-sharing lists carry the avatar too.
    mum = conn.execute("SELECT contact_user_id FROM contacts WHERE owner_id = ? AND contact_user_id IS NOT NULL", (emily,)).fetchone()[0]
    assert any(p["avatar"] == "face:1,2,3" for p in repo.sharing_incoming(conn, mum))

    png = b"\x89PNG\r\n\x1a\n" + b"\0" * 32
    me = repo.set_avatar_photo(conn, emily, "image/png", png)
    uid, token = me["avatar"].removeprefix("photo:").split("/")
    assert int(uid) == emily and repo.avatar_photo(conn, emily, token) == ("image/png", png)
    assert repo.avatar_photo(conn, emily, "guess") is None
    with pytest.raises(ValueError):
        repo.set_avatar_photo(conn, emily, "image/png", b"<svg/>")
    with pytest.raises(ValueError):
        repo.set_avatar_photo(conn, emily, "image/png", png + b"\0" * repo.PHOTO_MAX_BYTES)

    assert repo.set_avatar(conn, emily, None, None)["avatar"] is None
    assert repo.avatar_photo(conn, emily, token) is None  # photo removed



def test_auto_theme_preference(conn):
    emily = conn.execute("SELECT id FROM users WHERE email = ?", (DEMO_EMAILS[0],)).fetchone()["id"]
    assert repo.get_preferences(conn, emily)["auto_theme"] is False
    prefs = repo.update_preferences(conn, emily, {"auto_theme": True})
    assert prefs["auto_theme"] is True and prefs["theme"] in ("dark", "light")
