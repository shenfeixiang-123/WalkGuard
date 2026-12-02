"""WalkGuard API entry point.

Development:  uvicorn app.main:app --reload            (run inside backend/)
Demo:         python run.py                             (from the project root)
API docs:     http://localhost:8000/docs
"""
from __future__ import annotations

import asyncio
import contextlib
import os
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from .config import APP_VERSION, DEMO_MODE, FRONTEND_DIST, env
from .db import connect, init_db
from .routers import alerts, auth, buddy, contacts, context, crime, me, routes, sharing, system, trips
from .safety import detect_lost, escalate_overdue
from .seed import ensure_demo_credentials, seed_if_empty, upgrade_demo_data

ESCALATION_INTERVAL_S = 5


def _prefetch() -> None:
    from .services.lighting import prefetch_demo_area

    try:
        prefetch_demo_area()
    except Exception:  # best effort only
        pass


def _escalate_once() -> None:
    conn = connect()
    try:
        escalate_overdue(conn)
        detect_lost(conn)
    finally:
        conn.close()


async def _escalation_loop() -> None:
    """Unanswered safety checks and phones that went quiet become alerts even if nobody has the app open."""
    while True:
        await asyncio.sleep(ESCALATION_INTERVAL_S)
        try:
            await asyncio.to_thread(_escalate_once)
        except Exception:  # never let the loop die; the next tick retries
            pass


@asynccontextmanager
async def lifespan(_: FastAPI):
    conn = connect()
    try:
        init_db(conn)
        seed_if_empty(conn)
        upgrade_demo_data(conn)
        ensure_demo_credentials(conn)
    finally:
        conn.close()
    task = asyncio.create_task(_escalation_loop())
    if DEMO_MODE and not env("NO_PREFETCH"):
        # Street lighting + safety points for the demo neighbourhoods, fetched slowly in the background.
        threading.Thread(target=_prefetch, name="osm-prefetch", daemon=True).start()
    yield
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await task


app = FastAPI(title="WalkGuard API", version=APP_VERSION, lifespan=lifespan)

# The Vite dev server (5173) normally proxies /api, but allow direct calls too.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

for module in (system, auth, me, contacts, trips, routes, crime, alerts, buddy, sharing, context):
    app.include_router(module.router)
app.include_router(me.public)


# ---------------------------------------------------------------- built frontend
@app.get("/{full_path:path}", include_in_schema=False)
def spa(full_path: str):
    """Serve the built Vue app; unknown paths fall back to index.html (client-side routing)."""
    if full_path.startswith("api/") or full_path == "api":
        raise HTTPException(status_code=404, detail="Not found")
    index = FRONTEND_DIST / "index.html"
    if not index.exists():
        return JSONResponse(
            {"detail": "Frontend not built yet. Run `npm run build` in frontend/, or use the Vite dev server on :5173."},
            status_code=503,
        )
    target = (FRONTEND_DIST / full_path).resolve()
    if full_path and target.is_file() and FRONTEND_DIST.resolve() in target.parents:
        # Hashed bundles never change; everything else is re-checked so updates show on refresh.
        immutable = target.parent.name == "assets"
        return FileResponse(target, headers={"Cache-Control": "public, max-age=31536000, immutable" if immutable else "no-cache"})
    return FileResponse(index, headers={"Cache-Control": "no-cache"})
