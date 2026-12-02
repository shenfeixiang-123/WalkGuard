"""Sunset time without any network access.

Uses the classic sunrise/sunset algorithm from the Almanac for Computers
(US Naval Observatory, 1990). Accurate to about one minute, which is plenty
for a "sunset in 30 minutes" reminder.
"""
from __future__ import annotations

import math
from datetime import date, datetime, timedelta, timezone

ZENITH = 90.833  # official sunset, includes refraction


def _sin(deg: float) -> float:
    return math.sin(math.radians(deg))


def _cos(deg: float) -> float:
    return math.cos(math.radians(deg))


def sunset_utc(lat: float, lng: float, day: date) -> datetime | None:
    """Sunset on `day` at (lat, lng) as an aware UTC datetime, or None (polar day/night)."""
    n = day.timetuple().tm_yday
    lng_hour = lng / 15
    t = n + ((18 - lng_hour) / 24)

    m = 0.9856 * t - 3.289
    l = (m + 1.916 * _sin(m) + 0.020 * _sin(2 * m) + 282.634) % 360

    ra = math.degrees(math.atan(0.91764 * math.tan(math.radians(l)))) % 360
    ra += (math.floor(l / 90) * 90) - (math.floor(ra / 90) * 90)
    ra /= 15

    sin_dec = 0.39782 * _sin(l)
    cos_dec = _cos(math.degrees(math.asin(sin_dec)))

    cos_h = (_cos(ZENITH) - sin_dec * _sin(lat)) / (cos_dec * _cos(lat))
    if cos_h < -1 or cos_h > 1:
        return None
    h = math.degrees(math.acos(cos_h)) / 15

    local_mean = h + ra - 0.06571 * t - 6.622
    ut = (local_mean - lng_hour) % 24

    midnight = datetime(day.year, day.month, day.day, tzinfo=timezone.utc)
    return midnight + timedelta(hours=ut)


def _local_date(now: datetime):
    """'Today' as people in the UK see it (BST shifts the date at midnight local time, not UTC)."""
    try:
        from zoneinfo import ZoneInfo

        return now.astimezone(ZoneInfo("Europe/London")).date()
    except Exception:  # no time-zone database installed: UTC is within an hour of UK time
        return now.date()


def sun_context(lat: float, lng: float, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    today = sunset_utc(lat, lng, _local_date(now))
    if today is None:
        return {"sunset": None, "minutes_to_sunset": None, "is_dark": False}
    minutes = round((today - now).total_seconds() / 60)
    return {
        "sunset": today.isoformat(timespec="seconds"),
        "minutes_to_sunset": minutes,
        "is_dark": minutes < 0,
    }
