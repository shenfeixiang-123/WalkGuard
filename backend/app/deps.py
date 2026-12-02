"""Shared FastAPI dependencies."""
from __future__ import annotations

import sqlite3
from typing import Optional

from fastapi import Depends, Header, HTTPException

from . import repo
from .db import get_conn


def bearer_token(authorization: Optional[str] = Header(default=None)) -> Optional[str]:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization.split(" ", 1)[1].strip()
    return None


def current_user(
    token: Optional[str] = Depends(bearer_token),
    conn: sqlite3.Connection = Depends(get_conn),
) -> dict:
    if not token:
        raise HTTPException(status_code=401, detail="Not signed in")
    user = repo.user_by_token(conn, token)
    if user is None:
        raise HTTPException(status_code=401, detail="Session expired")
    return user
