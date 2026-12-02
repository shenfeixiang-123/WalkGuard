"""Request bodies (validated by Pydantic)."""
from __future__ import annotations

from typing import List, Literal, Optional

from pydantic import BaseModel, Field


EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class LoginIn(BaseModel):
    email: str = Field(min_length=3, max_length=254, pattern=EMAIL_PATTERN)
    password: str = Field(min_length=1, max_length=128)


class RegisterIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    email: str = Field(min_length=3, max_length=254, pattern=EMAIL_PATTERN)
    password: str = Field(min_length=8, max_length=128)


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class MeUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=60)
    home_label: Optional[str] = Field(default=None, max_length=120)
    home_lat: Optional[float] = Field(default=None, ge=-90, le=90)
    home_lng: Optional[float] = Field(default=None, ge=-180, le=180)


class AvatarIn(BaseModel):
    # None = the default illustrated face; 'face:skin,hair,style' = a customised one.
    avatar: Optional[str] = Field(default=None, pattern=r"^face:[0-4],[0-5],[0-3]$")
    color: Optional[str] = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")


class AvatarPhotoIn(BaseModel):
    # data:image/jpeg;base64,... (the app crops and shrinks it to 320 px first)
    data: str = Field(min_length=32, max_length=600_000)


class PreferencesUpdate(BaseModel):
    language: Optional[Literal["en", "zh"]] = None
    theme: Optional[Literal["dark", "light"]] = None
    auto_theme: Optional[bool] = None  # switch with sunrise / sunset
    sunset_reminder: Optional[bool] = None
    sunset_offset_min: Optional[int] = Field(default=None, ge=5, le=120)
    weather_alerts: Optional[bool] = None
    share_during_companion: Optional[bool] = None
    no_response_seconds: Optional[int] = Field(default=None, ge=15, le=300)
    auto_delete_days: Optional[int] = Field(default=None, ge=1, le=365)


class ContactIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    email: Optional[str] = Field(default=None, max_length=254, pattern=EMAIL_PATTERN)
    phone: Optional[str] = Field(default=None, max_length=30)
    relation: Optional[str] = Field(default=None, max_length=30)
    can_view_trips: bool = True
    notify_sos: bool = True
    is_primary: bool = False


class ContactUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=60)
    email: Optional[str] = Field(default=None, max_length=254, pattern=EMAIL_PATTERN)
    phone: Optional[str] = Field(default=None, max_length=30)
    relation: Optional[str] = Field(default=None, max_length=30)
    can_view_trips: Optional[bool] = None
    notify_sos: Optional[bool] = None
    is_primary: Optional[bool] = None


class PlaceIn(BaseModel):
    label: str = Field(min_length=1, max_length=120)
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)


class RoutePlanIn(BaseModel):
    origin: PlaceIn
    dest: PlaceIn


class TripStartIn(BaseModel):
    origin: PlaceIn
    dest: PlaceIn
    route_kind: Literal["safety", "main", "fastest", "lit"]
    points: List[List[float]] = Field(min_length=2, max_length=5000)
    distance_m: float = Field(gt=0, le=100_000)
    duration_s: float = Field(gt=0, le=86_400)


class LocationIn(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    accuracy_m: Optional[float] = Field(default=None, ge=0, le=10_000)
    speed_mps: Optional[float] = Field(default=None, ge=0, le=100)
    demo: bool = False  # simulated walk: skip the vehicle-speed check
    battery_level: Optional[float] = Field(default=None, ge=0, le=1)
    battery_charging: Optional[bool] = None


class HeartbeatIn(BaseModel):
    """Sent every ~15 s in Companion Mode so the server notices if the phone goes quiet."""
    battery_level: Optional[float] = Field(default=None, ge=0, le=1)
    battery_charging: Optional[bool] = None


class InsightRouteIn(BaseModel):
    id: str = Field(min_length=1, max_length=20)
    points: List[List[float]] = Field(min_length=2, max_length=5000)


class PointIn(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)


class RouteInsightsIn(BaseModel):
    routes: List[InsightRouteIn] = Field(min_length=1, max_length=6)
    # With both: also find the best-lit route on the loaded street data.
    origin: Optional[PointIn] = None
    dest: Optional[PointIn] = None


class TripEndIn(BaseModel):
    status: Literal["arrived", "ended"] = "arrived"


class FeedbackIn(BaseModel):
    rating: int = Field(ge=1, le=5)
    issues: List[Literal["street_light", "crowded", "isolated", "construction", "felt_unsafe"]] = Field(
        default_factory=list, max_length=5
    )


class CheckResponseIn(BaseModel):
    response: Literal["ok", "changed_transport", "help"]


class DemoCheckIn(BaseModel):
    trigger: Literal["stopped", "off_route", "speed"] = "stopped"


class SosIn(BaseModel):
    lat: Optional[float] = Field(default=None, ge=-90, le=90)
    lng: Optional[float] = Field(default=None, ge=-180, le=180)
    call_999: bool = False


class AlertResponseIn(BaseModel):
    action: Literal["on_my_way", "called"]


class WalkRequestIn(BaseModel):
    origin: PlaceIn
    dest: PlaceIn
    depart_in_min: int = Field(default=0, ge=0, le=180)


class InviteIn(BaseModel):
    request_id: int


class MatchStatusIn(BaseModel):
    status: Literal["walking", "arrived", "left"]


class MessageIn(BaseModel):
    text: str = Field(min_length=1, max_length=300)


class ReportIn(BaseModel):
    reason: Literal["no_show", "made_me_uncomfortable", "inappropriate_messages", "other"]
