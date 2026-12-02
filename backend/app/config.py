"""Paths and settings. Override with environment variables when needed."""
import os
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent          # backend/app
BACKEND_DIR = APP_DIR.parent                        # backend
ROOT_DIR = BACKEND_DIR.parent                       # project root


def env(name: str, default=None):
    """WALKGUARD_<name>; the older SAFEWALK_<name> spelling still works."""
    return os.environ.get(f"WALKGUARD_{name}", os.environ.get(f"SAFEWALK_{name}", default))


def db_path() -> Path:
    """Database file; read at call time so tests can point WALKGUARD_DB elsewhere."""
    return Path(env("DB", ROOT_DIR / "data" / "walkguard.db"))
SCHEMA_PATH = APP_DIR / "schema.sql"
FRONTEND_DIST = Path(env("DIST", ROOT_DIR / "frontend" / "dist"))

# Default location (University of Birmingham, Edgbaston) used when a user has no home set.
DEFAULT_LAT = 52.4508
DEFAULT_LNG = -1.9305

# Demo builds list the seeded accounts on the sign-in page. Set WALKGUARD_DEMO=0 to hide them.
DEMO_MODE = env("DEMO", "1") != "0"

APP_VERSION = "0.4.0"
