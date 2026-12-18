"""What the sky is doing at the home station, for the live background and the weather badges.

Source: the station's latest observation from the National Weather Service API. Cached for 10 minutes
(a failed lookup is cached too, so a slow NWS never slows the site down).
"""

import math
import time
from datetime import datetime, timezone

import httpx
from fastapi import APIRouter

from .location import home

router = APIRouter()

URL = "https://api.weather.gov/stations/{station}/observations/latest"
HEADERS = {"User-Agent": "SkyCode (self-hosted Python course)", "Accept": "application/geo+json"}
TTL = 600
_cache: dict = {"at": 0.0, "data": None}

SCENES = ["clear", "partly", "cloudy", "rain", "snow", "storm", "fog"]


def scene_from(icon: str | None, text: str | None) -> tuple[str, bool, bool]:
    """(scene, night, windy) from an NWS icon URL like .../icons/land/night/tsra,40?size=medium."""
    night = False
    codes: list[str] = []
    if icon and "/icons/" in icon:
        path = icon.split("?")[0].split("/icons/")[1].split("/")  # ["land", "night", "tsra,40", ...]
        night = len(path) > 1 and path[1] == "night"
        codes = [p.split(",")[0] for p in path[2:]]
    t = (text or "").lower()
    windy = any(c.startswith("wind_") for c in codes) or "wind" in t
    codes = [c.removeprefix("wind_") for c in codes]
    joined = " ".join(codes) + " " + t

    def has(*words):
        return any(w in joined for w in words)

    if has("tsra", "thunder", "tornado", "hurricane", "tropical"):
        return "storm", night, windy
    if has("snow", "sleet", "blizzard", "ice pellets"):
        return "snow", night, windy
    if has("rain", "fzra", "drizzle", "showers"):
        return "rain", night, windy
    if has("fog", "haze", "smoke", "dust", "mist"):
        return "fog", night, windy
    if has("ovc", "overcast", "cloudy") and not has("partly", "mostly sunny", "mostly clear"):
        return "cloudy", night, windy
    if has("sct", "bkn", "partly", "mostly"):
        return "partly", night, windy
    return "clear", night, windy


def sun_is_down(when: datetime, lat: float, lon: float) -> bool:
    """Is the sun below the horizon? (Standard solar-position approximation, good to ~1 degree.)"""
    when = when.astimezone(timezone.utc)
    day = when.timetuple().tm_yday
    hour = when.hour + when.minute / 60
    g = 2 * math.pi / 365 * (day - 1 + (hour - 12) / 24)
    decl = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g)
            + 0.000907 * math.sin(2 * g) - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    eqtime = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g)
                       - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
    solar_minutes = hour * 60 + eqtime + 4 * lon
    ha = math.radians(solar_minutes / 4 - 180)
    phi = math.radians(lat)
    elevation = math.asin(math.sin(phi) * math.sin(decl) + math.cos(phi) * math.cos(decl) * math.cos(ha))
    return math.degrees(elevation) < -0.83


async def _fetch() -> dict | None:
    async with httpx.AsyncClient(timeout=4, headers=HEADERS) as client:
        r = await client.get(URL.format(station=home().id))
        r.raise_for_status()
        p = r.json()["properties"]
    temp_c = (p.get("temperature") or {}).get("value")
    wind_kmh = (p.get("windSpeed") or {}).get("value")
    scene, night, windy = scene_from(p.get("icon"), p.get("textDescription"))
    if not p.get("icon"):
        night = sun_is_down(datetime.now(timezone.utc), home().lat, home().lon)
    return {
        "scene": scene,
        "night": night,
        "windy": windy,
        "text": p.get("textDescription") or "",
        "temp_f": round(temp_c * 9 / 5 + 32) if temp_c is not None else None,
        "wind_mph": round(wind_kmh * 0.621371) if wind_kmh is not None else None,
        "observed_at": p.get("timestamp"),
    }


async def current() -> dict | None:
    if time.time() - _cache["at"] > TTL:
        try:
            _cache["data"] = await _fetch()
        except Exception:
            _cache["data"] = None
        _cache["at"] = time.time()
    return _cache["data"]


@router.get("/api/sky")
async def sky():
    data = await current()
    return data or {"scene": None}
