"""The signed-in user: profile, preferences and data deletion."""
from __future__ import annotations

import base64
import binascii
import re
import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Response

from .. import repo
from ..db import get_conn
from ..deps import current_user
from ..schemas import AvatarIn, AvatarPhotoIn, MeUpdate, PreferencesUpdate

router = APIRouter(prefix="/api/me", tags=["me"])
# Photos are fetched by <img> tags, which can't send the bearer token: the unguessable
# token in the URL is the permission, and it changes on every upload.
public = APIRouter(prefix="/api/avatars", tags=["me"])
DATA_URL = re.compile(r"^data:(image/(?:jpeg|png|webp));base64,([A-Za-z0-9+/=\s]+)$")


@router.get("")
def get_me(user: dict = Depends(current_user)) -> dict:
    return user


@router.patch("")
def update_me(body: MeUpdate, user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)) -> dict:
    return repo.update_user(conn, user["id"], body.model_dump(exclude_unset=True))


@router.patch("/avatar")
def set_avatar(body: AvatarIn, user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)) -> dict:
    return repo.set_avatar(conn, user["id"], body.avatar, body.color)


@router.post("/avatar/photo")
def upload_photo(body: AvatarPhotoIn, user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)) -> dict:
    match = DATA_URL.match(body.data)
    if not match:
        raise HTTPException(status_code=422, detail="Expected a JPEG, PNG or WebP image")
    try:
        data = base64.b64decode(match.group(2), validate=False)
        return repo.set_avatar_photo(conn, user["id"], match.group(1), data)
    except (binascii.Error, ValueError):
        raise HTTPException(status_code=422, detail="Image is not valid or is too large") from None


@public.get("/{user_id}/{token}")
def get_photo(user_id: int, token: str, conn: sqlite3.Connection = Depends(get_conn)) -> Response:
    found = repo.avatar_photo(conn, user_id, token)
    if found is None:
        raise HTTPException(status_code=404, detail="Not found")
    mime, data = found
    return Response(content=data, media_type=mime, headers={"Cache-Control": "public, max-age=31536000, immutable"})


@router.get("/preferences")
def get_preferences(user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)) -> dict:
    return repo.get_preferences(conn, user["id"])


@router.patch("/preferences")
def update_preferences(
    body: PreferencesUpdate, user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)
) -> dict:
    return repo.update_preferences(conn, user["id"], body.model_dump(exclude_unset=True))


@router.delete("/data")
def delete_my_data(user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)) -> dict:
    return {"deleted": repo.delete_user_data(conn, user["id"])}
