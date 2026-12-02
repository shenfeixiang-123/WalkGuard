"""Choosing an avatar: custom illustrated face, uploaded photo, back to the default."""
import base64

from tests.test_api import client, login  # noqa: F401  (fixture + helper)

# Smallest valid PNG header + a few bytes is enough for the type check.
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def test_custom_face_and_colour(client):
    h = login(client)
    assert client.get("/api/me", headers=h).json()["avatar"] is None  # existing avatars stay the default
    r = client.patch("/api/me/avatar", headers=h, json={"avatar": "face:2,1,3", "color": "#7C66D9"})
    assert r.status_code == 200, r.text
    me = r.json()
    assert me["avatar"] == "face:2,1,3" and me["avatar_color"] == "#7C66D9"
    # Shows up for the people who see Emily (Mum is her contact and shares with her).
    mum = login(client, "mum@bham.ac.uk")
    incoming = client.get("/api/sharing/incoming", headers=mum).json()
    assert any(p["avatar"] == "face:2,1,3" for p in incoming)
    assert client.patch("/api/me/avatar", headers=h, json={"avatar": "face:9,9,9"}).status_code == 422
    assert client.patch("/api/me/avatar", headers=h, json={"avatar": None}).json()["avatar"] is None


def test_photo_upload_and_public_url(client):
    h = login(client)
    data = "data:image/png;base64," + base64.b64encode(PNG).decode()
    r = client.post("/api/me/avatar/photo", headers=h, json={"data": data})
    assert r.status_code == 200, r.text
    ref = r.json()["avatar"]
    assert ref.startswith("photo:")
    img = client.get(f"/api/avatars/{ref[6:]}")
    assert img.status_code == 200 and img.content == PNG and img.headers["content-type"] == "image/png"
    user_id = ref[6:].split("/")[0]
    assert client.get(f"/api/avatars/{user_id}/wrong-token").status_code == 404
    # Not an image → rejected; back to illustrated removes the photo.
    bad = "data:image/png;base64," + base64.b64encode(b"<svg>nope</svg>" * 4).decode()
    assert client.post("/api/me/avatar/photo", headers=h, json={"data": bad}).status_code == 422
    client.patch("/api/me/avatar", headers=h, json={"avatar": None})
    assert client.get(f"/api/avatars/{ref[6:]}").status_code == 404
