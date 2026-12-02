"""WalkGuard one-command launcher.

    python run.py            # build the frontend if needed, start the server, open the browser
    python run.py --rebuild  # force a fresh frontend build
    python run.py --reset    # wipe the demo database and reseed it
    python run.py --no-open  # don't open the browser

The app is served at http://127.0.0.1:8000 (API under /api, the Vue app everywhere else).
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
DIST = FRONTEND / "dist"
HOST, PORT = "127.0.0.1", 8000


def npm() -> str:
    exe = shutil.which("npm") or shutil.which("npm.cmd")
    if not exe:
        sys.exit("✗ npm not found. Install Node.js 20+ from https://nodejs.org, then run again.")
    return exe


def build_frontend(force: bool) -> None:
    if DIST.joinpath("index.html").exists() and not force:
        return
    if not FRONTEND.joinpath("node_modules").exists():
        print("→ Installing frontend packages (first run only)…")
        subprocess.run([npm(), "install"], cwd=FRONTEND, check=True)
    print("→ Building the Vue frontend…")
    subprocess.run([npm(), "run", "build"], cwd=FRONTEND, check=True)


def reset_db() -> None:
    sys.path.insert(0, str(BACKEND))
    from app.db import connect, init_db  # noqa: E402
    from app.seed import reset  # noqa: E402

    conn = connect()
    init_db(conn)
    reset(conn)
    conn.close()
    print("→ Demo data reset.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Start WalkGuard")
    parser.add_argument("--rebuild", action="store_true", help="rebuild the frontend")
    parser.add_argument("--reset", action="store_true", help="reset the demo database")
    parser.add_argument("--no-open", action="store_true", help="don't open the browser")
    args = parser.parse_args()

    try:
        import uvicorn
    except ImportError:
        sys.exit("✗ Backend packages missing. Run:  pip install -r backend/requirements.txt")

    build_frontend(args.rebuild)
    if args.reset:
        reset_db()

    url = f"http://{HOST}:{PORT}"
    if not args.no_open:
        threading.Thread(target=lambda: (time.sleep(1.5), webbrowser.open(url)), daemon=True).start()
    print(f"\n  WalkGuard is running →  {url}")
    print("  Chrome: F12 → device toolbar (Ctrl/Cmd+Shift+M) → iPhone 14 Pro for phone mode.")
    print("  Press Ctrl+C to stop.\n")
    uvicorn.run("app.main:app", host=HOST, port=PORT, app_dir=str(BACKEND), log_level="warning")


if __name__ == "__main__":
    main()
