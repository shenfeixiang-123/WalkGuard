"""Phase 4: Walk Together matching, invitations, chat, status and reports."""
import pytest

from app import buddy, repo
from app.db import connect, init_db
from app.seed import refresh_demo_buddy, seed

FEI, MUM, ALEX, CHEN = 1, 2, 3, 4  # Emily, Mum, Alex, Jack
STRAND = {"label": "University of Birmingham", "lat": 52.4508, "lng": -1.9305}   # campus
BATTERSEA = {"label": "Selly Oak B29", "lat": 52.4405, "lng": -1.9385}           # Emily's home area
CAMDEN = {"label": "Sutton Coldfield B72", "lat": 52.5640, "lng": -1.8230}       # far away


@pytest.fixture()
def conn():
    c = connect(":memory:")
    init_db(c)
    seed(c)
    yield c
    c.close()


def test_only_verified_students(conn):
    with pytest.raises(buddy.NotAllowed):
        buddy.create_request(conn, MUM, STRAND, BATTERSEA, 0)
    assert buddy.overview(conn, MUM)["eligible"] is False


def test_matching_rules(conn):
    buddy.create_request(conn, FEI, STRAND, BATTERSEA, 15)
    found = buddy.suggestions(conn, FEI)
    assert [s["person"]["name"] for s in found] == ["Jack"]  # Jack: campus → Harborne, leaving in ~20 min
    s = found[0]
    assert s["start_m"] == 0 and s["end_m"] < 3000 and "email" not in s["person"] and s["person"]["uni_verified"]
    # Far destination → no match; far departure time → no match.
    buddy.create_request(conn, FEI, STRAND, CAMDEN, 15)
    assert buddy.suggestions(conn, FEI) == []
    buddy.create_request(conn, FEI, STRAND, BATTERSEA, 120)
    assert buddy.suggestions(conn, FEI) == []


def test_invite_accept_chat_walk_arrive(conn):
    buddy.create_request(conn, FEI, STRAND, BATTERSEA, 15)
    chen_req = buddy.suggestions(conn, FEI)[0]["request_id"]
    m = buddy.invite(conn, FEI, chen_req)
    assert m["status"] == "invited" and m["role"] == "inviter" and m["buddy"]["name"] == "Jack"
    assert buddy.invite(conn, FEI, chen_req)["id"] == m["id"]  # no duplicates
    assert buddy.suggestions(conn, FEI)[0]["invited_match_id"] == m["id"]

    # Chen sees the invitation; Alex can't see the match at all.
    inv = buddy.invitations(conn, CHEN)
    assert inv[0]["id"] == m["id"] and inv[0]["buddy"]["name"] == "Emily"
    with pytest.raises(repo.NotFound):
        buddy.match_detail(conn, ALEX, m["id"])
    with pytest.raises(buddy.NotAllowed):
        buddy.send_message(conn, FEI, m["id"], "hi")  # not accepted yet

    m = buddy.respond_invite(conn, CHEN, m["id"], True)
    assert m["status"] == "meeting" and m["meet_point"]["label"] == "University of Birmingham"
    assert buddy.active_match(conn, FEI)["id"] == m["id"]
    buddy.send_message(conn, FEI, m["id"], "I'm at the entrance")
    msgs = buddy.send_message(conn, CHEN, m["id"], "  2 min away ")["messages"]
    assert [x["text"] for x in msgs] == ["I'm at the entrance", "2 min away"]

    with pytest.raises(buddy.NotAllowed):
        buddy.set_status(conn, FEI, m["id"], "arrived")  # must start walking first
    buddy.set_status(conn, FEI, m["id"], "walking")
    done = buddy.set_status(conn, CHEN, m["id"], "arrived")
    assert done["status"] == "arrived" and buddy.active_match(conn, FEI) is None
    assert buddy.my_request(conn, FEI) is None  # request closed


def test_decline_and_withdraw(conn):
    buddy.create_request(conn, FEI, STRAND, BATTERSEA, 15)
    req = buddy.suggestions(conn, FEI)[0]["request_id"]
    m = buddy.invite(conn, FEI, req)
    assert buddy.respond_invite(conn, CHEN, m["id"], False)["status"] == "left"
    with pytest.raises(buddy.NotAllowed):
        buddy.respond_invite(conn, CHEN, m["id"], True)
    m2 = buddy.invite(conn, FEI, req)
    withdrawn = buddy.set_status(conn, FEI, m2["id"], "left")
    assert withdrawn["status"] == "left" and buddy.my_request(conn, FEI)["status"] == "open"


def test_report_ends_walk_and_hides_each_other(conn):
    buddy.create_request(conn, FEI, STRAND, BATTERSEA, 15)
    m = buddy.invite(conn, FEI, buddy.suggestions(conn, FEI)[0]["request_id"])
    buddy.respond_invite(conn, CHEN, m["id"], True)
    reported = buddy.report(conn, FEI, m["id"], "made_me_uncomfortable")
    assert reported["status"] == "left" and reported["reported"] is True
    refresh_demo_buddy(conn)  # Jack posts again …
    buddy.create_request(conn, FEI, STRAND, BATTERSEA, 15)
    assert buddy.suggestions(conn, FEI) == []  # … but never shows up for Fei again


def test_demo_request_is_kept_fresh(conn):
    conn.execute("UPDATE walk_requests SET depart_at = '2000-01-01T00:00:00+00:00' WHERE user_id = ?", (CHEN,))
    refresh_demo_buddy(conn)
    buddy.create_request(conn, FEI, STRAND, BATTERSEA, 10)
    assert buddy.suggestions(conn, FEI)[0]["person"]["name"] == "Jack"
