-- WalkGuard database schema (SQLite)
-- Created automatically on first start by app.db.init_db().

PRAGMA foreign_keys = ON;

-- ---------- people ----------
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY,
    name          TEXT    NOT NULL,
    email         TEXT    NOT NULL UNIQUE,
    initial       TEXT    NOT NULL,
    avatar_color  TEXT    NOT NULL DEFAULT '#4F46E5',
    role          TEXT    NOT NULL DEFAULT 'student' CHECK (role IN ('student', 'contact')),
    uni_verified  INTEGER NOT NULL DEFAULT 0,
    university    TEXT,
    home_label    TEXT,
    home_lat      REAL,
    home_lng      REAL,
    password_hash TEXT,
    avatar        TEXT,   -- NULL: default illustrated face; 'face:skin,hair,style'; 'photo:<user_id>/<token>'
    created_at    TEXT    NOT NULL
);

-- Uploaded profile photos (small JPEG/PNG/WebP), served at /api/avatars/{user_id}/{token}.
CREATE TABLE IF NOT EXISTS avatar_photos (
    user_id    INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    token      TEXT    NOT NULL,
    mime       TEXT    NOT NULL,
    data       BLOB    NOT NULL,
    updated_at TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    token       TEXT    PRIMARY KEY,
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at  TEXT    NOT NULL,
    expires_at  TEXT
);

CREATE TABLE IF NOT EXISTS preferences (
    user_id                 INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    language                TEXT    NOT NULL DEFAULT 'en'   CHECK (language IN ('en', 'zh')),
    theme                   TEXT    NOT NULL DEFAULT 'dark' CHECK (theme IN ('dark', 'light')),
    sunset_reminder         INTEGER NOT NULL DEFAULT 1,
    sunset_offset_min       INTEGER NOT NULL DEFAULT 30,
    weather_alerts          INTEGER NOT NULL DEFAULT 1,
    share_during_companion  INTEGER NOT NULL DEFAULT 1,
    no_response_seconds     INTEGER NOT NULL DEFAULT 60,
    auto_delete_days        INTEGER NOT NULL DEFAULT 30,
    auto_theme              INTEGER NOT NULL DEFAULT 0   -- follow sunrise / sunset instead of `theme`
);

CREATE TABLE IF NOT EXISTS contacts (
    id               INTEGER PRIMARY KEY,
    owner_id         INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    contact_user_id  INTEGER REFERENCES users(id) ON DELETE SET NULL,
    name             TEXT    NOT NULL,
    email            TEXT,
    phone            TEXT,
    relation         TEXT,
    can_view_trips   INTEGER NOT NULL DEFAULT 1,
    notify_sos       INTEGER NOT NULL DEFAULT 1,
    is_primary       INTEGER NOT NULL DEFAULT 0,
    created_at       TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_contacts_owner ON contacts(owner_id);
CREATE INDEX IF NOT EXISTS idx_contacts_user  ON contacts(contact_user_id);

-- ---------- trips & companion mode ----------
CREATE TABLE IF NOT EXISTS trips (
    id             INTEGER PRIMARY KEY,
    user_id        INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    origin_label   TEXT    NOT NULL,
    origin_lat     REAL,
    origin_lng     REAL,
    dest_label     TEXT    NOT NULL,
    dest_lat       REAL,
    dest_lng       REAL,
    route_kind     TEXT    NOT NULL DEFAULT 'safety' CHECK (route_kind IN ('safety', 'main', 'fastest', 'lit')),
    route_geojson  TEXT,
    distance_m     INTEGER,
    status         TEXT    NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'arrived', 'ended')),
    transport      TEXT    NOT NULL DEFAULT 'walking',
    started_at     TEXT    NOT NULL,
    eta            TEXT,
    ended_at       TEXT,
    -- the walker's phone: last heartbeat / location, battery, and what friends were told
    last_seen_at     TEXT,
    battery_level    REAL,
    battery_charging INTEGER,
    battery_low_at   TEXT,
    lost_alerted_at  TEXT
);
CREATE INDEX IF NOT EXISTS idx_trips_user ON trips(user_id, status);

CREATE TABLE IF NOT EXISTS locations (
    id           INTEGER PRIMARY KEY,
    trip_id      INTEGER NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
    lat          REAL    NOT NULL,
    lng          REAL    NOT NULL,
    accuracy_m   REAL,
    speed_mps    REAL,
    recorded_at  TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_locations_trip ON locations(trip_id, recorded_at);

CREATE TABLE IF NOT EXISTS safety_checks (
    id            INTEGER PRIMARY KEY,
    trip_id       INTEGER NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
    trigger       TEXT    NOT NULL CHECK (trigger IN ('stopped', 'off_route', 'speed')),
    created_at    TEXT    NOT NULL,
    deadline      TEXT    NOT NULL,
    response      TEXT    CHECK (response IN ('ok', 'changed_transport', 'help', 'none')),
    responded_at  TEXT
);
CREATE INDEX IF NOT EXISTS idx_checks_trip ON safety_checks(trip_id);

-- ---------- alerts ----------
CREATE TABLE IF NOT EXISTS alerts (
    id           INTEGER PRIMARY KEY,
    user_id      INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    trip_id      INTEGER REFERENCES trips(id) ON DELETE SET NULL,
    kind         TEXT    NOT NULL CHECK (kind IN ('sos', 'no_response', 'lost_contact')),
    targets      TEXT    NOT NULL DEFAULT 'contacts' CHECK (targets IN ('contacts', '999', 'both')),
    status       TEXT    NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'resolved')),
    lat          REAL,
    lng          REAL,
    created_at   TEXT    NOT NULL,
    resolved_at  TEXT,
    battery_level REAL,      -- last known battery when the alert was raised (lost contact)
    last_seen_at  TEXT       -- last time the phone was heard from (lost contact)
);
CREATE INDEX IF NOT EXISTS idx_alerts_user ON alerts(user_id, status);

CREATE TABLE IF NOT EXISTS alert_deliveries (
    id            INTEGER PRIMARY KEY,
    alert_id      INTEGER NOT NULL REFERENCES alerts(id) ON DELETE CASCADE,
    contact_id    INTEGER NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
    status        TEXT    NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'delivered', 'failed')),
    delivered_at  TEXT
);

CREATE TABLE IF NOT EXISTS alert_responses (
    id          INTEGER PRIMARY KEY,
    alert_id    INTEGER NOT NULL REFERENCES alerts(id) ON DELETE CASCADE,
    viewer_id   INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    action      TEXT    NOT NULL CHECK (action IN ('on_my_way', 'called')),
    created_at  TEXT    NOT NULL
);

-- ---------- walk together ----------
CREATE TABLE IF NOT EXISTS walk_requests (
    id          INTEGER PRIMARY KEY,
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    from_area   TEXT    NOT NULL,
    to_area     TEXT    NOT NULL,
    from_lat    REAL,
    from_lng    REAL,
    to_lat      REAL,
    to_lng      REAL,
    depart_at   TEXT    NOT NULL,
    status      TEXT    NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'matched', 'closed')),
    created_at  TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS buddy_matches (
    id          INTEGER PRIMARY KEY,
    request_a   INTEGER NOT NULL REFERENCES walk_requests(id) ON DELETE CASCADE,
    request_b   INTEGER NOT NULL REFERENCES walk_requests(id) ON DELETE CASCADE,
    status      TEXT    NOT NULL DEFAULT 'invited' CHECK (status IN ('invited', 'meeting', 'walking', 'arrived', 'left')),
    meet_point  TEXT,
    created_at  TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS messages (
    id          INTEGER PRIMARY KEY,
    match_id    INTEGER NOT NULL REFERENCES buddy_matches(id) ON DELETE CASCADE,
    sender_id   INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    text        TEXT    NOT NULL,
    created_at  TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS reports (
    id           INTEGER PRIMARY KEY,
    reporter_id  INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    target_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    match_id     INTEGER REFERENCES buddy_matches(id) ON DELETE SET NULL,
    reason       TEXT    NOT NULL,
    created_at   TEXT    NOT NULL
);

-- ---------- history ----------
CREATE TABLE IF NOT EXISTS route_feedback (
    id          INTEGER PRIMARY KEY,
    trip_id     INTEGER NOT NULL UNIQUE REFERENCES trips(id) ON DELETE CASCADE,
    rating      INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    issues      TEXT    NOT NULL DEFAULT '[]',
    created_at  TEXT    NOT NULL
);

-- ---------- external API cache ----------
CREATE TABLE IF NOT EXISTS api_cache (
    key         TEXT PRIMARY KEY,
    payload     TEXT NOT NULL,
    fetched_at  TEXT NOT NULL
);

-- ---------- app settings ----------
CREATE TABLE IF NOT EXISTS app_meta (
    key    TEXT PRIMARY KEY,
    value  TEXT NOT NULL
);
