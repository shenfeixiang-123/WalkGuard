# WalkGuard

**English** | [简体中文](README.zh-CN.md)

A web app that helps university students get home safely after dark: safer walking routes, a companion mode that checks in and alerts trusted contacts when something seems wrong, one-tap SOS, a fake call, and walking home with a verified classmate.

**Demo video:** <https://youtu.be/7EoLuPutSL8> (about 2 min)

University of Birmingham · Human-Computer Interaction · **Group 36**: Yuchen Zhang, Xinyue Wang, Yiran Zhang, Feixiang Shen, Zerong Zhang

## Features

- **Safer routes**: several walking routes compared by street crime (police.uk), street lighting (OpenStreetMap) and time, with a crime map, a lit-route option and safe spots along the way.
- **Companion Mode**: live location for chosen contacts; if you stop, go off route or stop responding, the app asks "Are you OK?" and alerts your contacts after 60 seconds without an answer. Lost-contact and low-battery alerts too.
- **SOS**: hold for 2 seconds to alert contacts with your location; call 999 from the alert screen.
- **Fake call**: a realistic incoming call with pre-recorded voices.
- **Walk Together**: match with a verified student heading the same way.
- Day and night themes, English and Chinese, designed for phones (works in Chrome's device mode).

## Tech stack

Vue 3 + Vite + TypeScript · MapLibre GL (OpenFreeMap) · Python FastAPI · SQLite

## Quick start

Requires **Python 3.10+** and **Node.js 20+**.

```bash
git clone https://github.com/shenfeixiang-123/WalkGuard.git
cd WalkGuard
./start-mac.command        # macOS (run chmod +x start-mac.command once)
start-windows.bat          # Windows
```

The script installs dependencies, builds the front end and opens <http://127.0.0.1:8000>. Stop it with `Ctrl + C`.

<details>
<summary>Manual start</summary>

```bash
python3 -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt
cd frontend && npm install && npm run build && cd ..
python run.py              # --rebuild, --reset (fresh demo data), --no-open
```
</details>

## Demo accounts

Password for all: `WalkGuard2026` (one-click sign-in on the login page).

| Email | Role |
|---|---|
| emily@bham.ac.uk | Student (main user) |
| mum@bham.ac.uk | Trusted contact |
| alex@bham.ac.uk | Flatmate, sharing a live trip |
| jack@bham.ac.uk | Student looking for a walking buddy |

Tip: sign in as Emily in a normal window and as Mum in an incognito window to see both sides at once.

## Configuration and tests

| Variable | Default | Purpose |
|---|---|---|
| `WALKGUARD_DB` | `data/walkguard.db` | Database file |
| `WALKGUARD_DEMO` | `1` | `0` hides the demo accounts |

```bash
cd backend && pytest        # back-end tests
```

## Project structure

```
backend/    FastAPI app, SQLite schema, demo data, tests
frontend/   Vue app (pages, components, i18n, styles)
tools/      fake-call audio splitter, demo-video stage page
docs/       detailed feature guide (Chinese)
run.py      build + start
```

Full feature details: [docs/GUIDE.zh-CN.md](docs/GUIDE.zh-CN.md) (Chinese).

## Data sources and credits

- Maps and places: © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors (ODbL); map tiles by [OpenFreeMap](https://openfreemap.org); routing by OSRM and Valhalla; lighting and safe spots via Overpass; search via Nominatim.
- Crime data: [police.uk](https://data.police.uk), Open Government Licence v3.0.
- Postcodes: [postcodes.io](https://postcodes.io). Contains OS data © Crown copyright and database right; Contains Royal Mail data © Royal Mail copyright and database right; Source: Office for National Statistics, Open Government Licence v3.0.
- Weather and sunset: [Open-Meteo](https://open-meteo.com) (CC BY 4.0).
- Fake-call voices and video narration: [ElevenLabs](https://elevenlabs.io) (free plan, non-commercial coursework).
- Font: Plus Jakarta Sans (SIL OFL). Icons: lucide (ISC).

WalkGuard is a coursework prototype, not an emergency service. If you are in danger, call 999.
