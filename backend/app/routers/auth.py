"""Sign-in with e-mail + password, sign-up and sign-out."""
from __future__ import annotations

import sqlite3
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Response

from .. import repo
from ..config import DEMO_MODE
from ..db import get_conn
from ..deps import bearer_token, current_user
from ..schemas import LoginIn, PasswordChange, RegisterIn
from ..security import DUMMY_HASH, throttle, verify_password
from ..seed import DEMO_EMAILS, DEMO_PASSWORD

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _signed_in(conn: sqlite3.Connection, user_id: int) -> dict:
    token = repo.create_session(conn, user_id)
    return {"token": token, "user": repo.get_user(conn, user_id), "preferences": repo.get_preferences(conn, user_id)}


@router.get("/demo-accounts")
def demo_accounts(conn: sqlite3.Connection = Depends(get_conn)) -> dict:
    """Demo builds show the seeded accounts on the sign-in page (turn off with WALKGUARD_DEMO=0)."""
    if not DEMO_MODE:
        return {"enabled": False, "password": None, "accounts": []}
    return {"enabled": True, "password": DEMO_PASSWORD, "accounts": repo.list_demo_users(conn, DEMO_EMAILS)}


@router.post("/login")
def login(body: LoginIn, conn: sqlite3.Connection = Depends(get_conn)) -> dict:
    key = repo.normalize_email(body.email)
    if throttle.blocked(key):
        raise HTTPException(status_code=429, detail="Too many attempts. Try again in a few minutes.")
    found = repo.auth_by_email(conn, key)
    ok = verify_password(body.password, found[1] if found else DUMMY_HASH) and found is not None
    if not ok:
        throttle.fail(key)
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    throttle.clear(key)
    return _signed_in(conn, found[0])  # type: ignore[index]


@router.post("/register", status_code=201)
def register(body: RegisterIn, conn: sqlite3.Connection = Depends(get_conn)) -> dict:
    try:
        user = repo.create_user(conn, body.name, body.email, body.password)
    except repo.Conflict:
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    return _signed_in(conn, user["id"])


@router.post("/password", status_code=204)
def change_password(
    body: PasswordChange, user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)
) -> Response:
    found = repo.auth_by_email(conn, user["email"])
    if not found or not verify_password(body.current_password, found[1]):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    repo.set_password(conn, user["id"], body.new_password)
    return Response(status_code=204)


@router.post("/logout", status_code=204)
def logout(token: Optional[str] = Depends(bearer_token), conn: sqlite3.Connection = Depends(get_conn)) -> Response:
    if token:
        repo.delete_session(conn, token)
    return Response(status_code=204)
