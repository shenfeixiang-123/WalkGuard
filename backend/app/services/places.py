"""Built-in Birmingham places: used for search when Nominatim is unreachable, as quick picks,
and as Walk Together meeting points (busy, well-lit public places)."""
from __future__ import annotations

PLACES = [
    {"label": "University of Birmingham", "detail": "Chancellor's Court, Edgbaston, Birmingham B15 2TT", "lat": 52.4508, "lng": -1.9305},
    {"label": "University Station", "detail": "Edgbaston, Birmingham B15 2FB", "lat": 52.4512, "lng": -1.9363},
    {"label": "Main Library, UoB", "detail": "Edgbaston Park Road, Birmingham B15 2TT", "lat": 52.4497, "lng": -1.9315},
    {"label": "Selly Oak Station", "detail": "Bristol Road, Selly Oak, Birmingham B29 6PE", "lat": 52.4417, "lng": -1.9359},
    {"label": "Five Ways Station", "detail": "Islington Row, Birmingham B15 1SL", "lat": 52.4712, "lng": -1.9136},
    {"label": "Bristol Road, Bournbrook", "detail": "Selly Oak, Birmingham B29", "lat": 52.4462, "lng": -1.9301},
    {"label": "Harborne High Street", "detail": "Harborne, Birmingham B17 9NT", "lat": 52.4600, "lng": -1.9535},
    {"label": "Birmingham New Street", "detail": "Station Street, Birmingham B2 4QA", "lat": 52.4778, "lng": -1.8990},
    {"label": "Bullring", "detail": "Birmingham B5 4BU", "lat": 52.4774, "lng": -1.8937},
    {"label": "Broad Street", "detail": "Birmingham B1 2HF", "lat": 52.4769, "lng": -1.9112},
]


def search_builtin(query: str) -> list[dict]:
    q = query.strip().lower()
    return [p for p in PLACES if q in p["label"].lower() or q in p["detail"].lower()][:6]
