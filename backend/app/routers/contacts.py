"""Trusted contacts."""
from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Response

from .. import repo
from ..db import get_conn
from ..deps import current_user
from ..schemas import ContactIn, ContactUpdate

router = APIRouter(prefix="/api/contacts", tags=["contacts"])


@router.get("")
def list_contacts(user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)) -> list[dict]:
    return repo.list_contacts(conn, user["id"])


@router.post("", status_code=201)
def create_contact(body: ContactIn, user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)) -> dict:
    return repo.create_contact(conn, user["id"], body.model_dump())


@router.patch("/{contact_id}")
def update_contact(
    contact_id: int, body: ContactUpdate, user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)
) -> dict:
    try:
        return repo.update_contact(conn, user["id"], contact_id, body.model_dump(exclude_unset=True))
    except repo.NotFound:
        raise HTTPException(status_code=404, detail="Contact not found")


@router.delete("/{contact_id}", status_code=204)
def delete_contact(contact_id: int, user: dict = Depends(current_user), conn: sqlite3.Connection = Depends(get_conn)) -> Response:
    try:
        repo.delete_contact(conn, user["id"], contact_id)
    except repo.NotFound:
        raise HTTPException(status_code=404, detail="Contact not found")
    return Response(status_code=204)
