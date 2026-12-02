"""Weather for the home screen: Open-Meteo (free, no key) with a labelled demo fallback."""
from __future__ import annotations

import sqlite3
import math
from datetime import datetime, timedelta, timezone

from . import external
from .external import ExternalError

RAIN_CODES = {51, 53, 55, 56, 57, 61, 63, 80, 81}
HEAVY_CODES = {65, 66, 67, 82, 95, 96, 99}
SNOW_CODES = {71, 73, 75, 77, 85, 86}
FOG_CODES = {45, 48}


def _kind(code: int, wind: float) -> str:
    if code in HEAVY_CODES:
        return "heavy_rain"
    if code in SNOW_CODES:
        return "snow"
    if code in RAIN_CODES:
        return "light_rain"
    if code in FOG_CODES:
        return "fog"
    if wind >= 40:
        return "wind"
    return "clear" if code <= 1 else "cloudy"


def demo_weather(now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    start = (now + timedelta(minutes=55)).replace(second=0, microsecond=0)
    return {"summary": "light_rain", "from": start.isoformat(timespec="seconds"), "temperature_c": 8, "warning": None, "demo": True}


def weather(conn: sqlite3.Connection, lat: float, lng: float) -> dict:
    """Current conditions, or the first bad-weather hour in the next six."""
    try:
        data = external.open_meteo(conn, lat, lng)
        current = data["current"]
        now_kind = _kind(int(current["weather_code"]), float(current.get("wind_speed_10m") or 0))
        summary, start = now_kind, current["time"]
        if now_kind in ("clear", "cloudy"):
            hourly = data["hourly"]
            for t, code, wind in zip(hourly["time"], hourly["weather_code"], hourly["wind_speed_10m"]):
                k = _kind(int(code), float(wind or 0))
                if k not in ("clear", "cloudy") and t > current["time"]:
                    summary, start = k, t
                    break
        start_dt = datetime.fromisoformat(start).replace(tzinfo=timezone.utc)
        bad = summary in ("light_rain", "heavy_rain", "snow", "fog", "wind")
        return {
            "summary": summary,
            "from": start_dt.isoformat(timespec="seconds"),
            "temperature_c": round(float(current["temperature_2m"])),
            "warning": summary if bad else None,
            "demo": False,
        }
    except (ExternalError, KeyError, ValueError, TypeError):
        return demo_weather()


BAD = ("light_rain", "heavy_rain", "snow", "fog", "wind")


def _utc(t: str) -> str:
    """Open-Meteo returns naive UTC strings like 2026-11-20T18:00."""
    return datetime.fromisoformat(t).replace(tzinfo=timezone.utc).isoformat(timespec="seconds")


def demo_forecast(now: datetime | None = None) -> dict:
    """Plausible Birmingham November forecast for offline demos (clearly flagged)."""
    now = (now or datetime.now(timezone.utc)).replace(minute=0, second=0, microsecond=0)
    hourly = []
    for h in range(13):
        t = now + timedelta(hours=h)
        rain = 1 <= h <= 4
        hourly.append({
            "time": t.isoformat(timespec="seconds"),
            "temp": round(9 - 3 * math.sin(math.pi * ((t.hour - 3) % 24) / 24)),
            "kind": "light_rain" if rain else ("cloudy" if h % 3 else "clear"),
            "precip_prob": 70 if rain else 15,
            "wind": 18 + (h % 4) * 3,
            "is_day": 7 <= t.hour < 16,
        })
    daily = []
    for d in range(3):
        day = (now + timedelta(days=d)).date()
        daily.append({
            "date": day.isoformat(), "kind": ["light_rain", "cloudy", "clear"][d],
            "max": 11 - d, "min": 5 - d, "precip_prob": [70, 30, 10][d],
            "sunrise": f"{day.isoformat()}T07:25:00+00:00", "sunset": f"{day.isoformat()}T16:00:00+00:00",
        })
    first_bad = next((x for x in hourly if x["kind"] in BAD), None)
    return {
        "current": {"temp": hourly[0]["temp"], "feels_like": hourly[0]["temp"] - 2, "kind": hourly[0]["kind"],
                    "wind": hourly[0]["wind"], "is_day": hourly[0]["is_day"]},
        "hourly": hourly, "daily": daily,
        "warning": {"kind": first_bad["kind"], "from": first_bad["time"]} if first_bad else None,
        "demo": True,
    }


def forecast(conn: sqlite3.Connection, lat: float, lng: float) -> dict:
    """Current conditions, the next 12 hours and the next 3 days."""
    try:
        data = external.open_meteo_forecast(conn, lat, lng)
        cur = data["current"]
        now_hour = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
        h = data["hourly"]
        hourly = []
        for i, t in enumerate(h["time"]):
            when = datetime.fromisoformat(t).replace(tzinfo=timezone.utc)
            if when < now_hour:
                continue
            hourly.append({
                "time": when.isoformat(timespec="seconds"),
                "temp": round(float(h["temperature_2m"][i])),
                "kind": _kind(int(h["weather_code"][i]), float(h["wind_speed_10m"][i] or 0)),
                "precip_prob": int(h["precipitation_probability"][i] or 0),
                "wind": round(float(h["wind_speed_10m"][i] or 0)),
                "is_day": bool(h["is_day"][i]),
            })
            if len(hourly) == 13:
                break
        d = data["daily"]
        daily = [
            {
                "date": d["time"][i],
                "kind": _kind(int(d["weather_code"][i]), 0),
                "max": round(float(d["temperature_2m_max"][i])),
                "min": round(float(d["temperature_2m_min"][i])),
                "precip_prob": int(d["precipitation_probability_max"][i] or 0),
                "sunrise": _utc(d["sunrise"][i]),
                "sunset": _utc(d["sunset"][i]),
            }
            for i in range(len(d["time"]))
        ]
        first_bad = next((x for x in hourly if x["kind"] in BAD), None)
        return {
            "current": {
                "temp": round(float(cur["temperature_2m"])),
                "feels_like": round(float(cur.get("apparent_temperature", cur["temperature_2m"]))),
                "kind": _kind(int(cur["weather_code"]), float(cur.get("wind_speed_10m") or 0)),
                "wind": round(float(cur.get("wind_speed_10m") or 0)),
                "is_day": bool(cur.get("is_day", 1)),
            },
            "hourly": hourly,
            "daily": daily,
            "warning": {"kind": first_bad["kind"], "from": first_bad["time"]} if first_bad else None,
            "demo": False,
        }
    except (ExternalError, KeyError, ValueError, TypeError, IndexError):
        return demo_forecast()
