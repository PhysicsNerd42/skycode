"""The server's home weather station, resolved from a ZIP code or an airport ID.

Lessons refer to it with placeholders such as {{station}} and {{city}}, so one curriculum works anywhere
in the United States. All lookups use bundled tables; nothing is sent to an outside service.
"""

import csv
import gzip
import math
import os
import re
from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

DATA = Path(__file__).resolve().parent / "data"
DEFAULT_STATION = "KOKC"
ZONE_NAMES = {"EST": "Eastern", "CST": "Central", "MST": "Mountain", "PST": "Pacific",
              "AKST": "Alaska", "HST": "Hawaii"}

# Two comparison stations used by the practice API. The alternate is used when the home station is in
# the same state, so each state's alerts stay distinct.
NEAR = [
    {"station": "KBUF", "state": "NY", "area": "Erie, NY", "office": "NWS Buffalo NY"},
    {"station": "KPIT", "state": "PA", "area": "Allegheny, PA", "office": "NWS Pittsburgh PA"},
]
FAR = [
    {"station": "KDDC", "state": "KS", "area": "Ford, KS; Gray, KS", "counties": "Ford and Gray",
     "office": "NWS Dodge City KS"},
    {"station": "KLBF", "state": "NE", "area": "Lincoln, NE; Keith, NE", "counties": "Lincoln and Keith",
     "office": "NWS North Platte NE"},
]
PLACEHOLDER = re.compile(r"\{\{(\w+)(?::(\d+))?\}\}")


class LocationError(ValueError):
    pass


@dataclass(frozen=True)
class Station:
    id: str
    iem_id: str
    city: str
    airport: str
    state: str
    lat: float
    lon: float
    elevation_m: int
    tz: str
    office: str

    @property
    def utc_offset(self) -> int:
        """Whole hours behind UTC in standard time."""
        offset = datetime(2026, 1, 15, tzinfo=ZoneInfo(self.tz)).utcoffset()
        return round(-offset.total_seconds() / 3600)

    @property
    def tz_abbr(self) -> str:
        return datetime(2026, 1, 15, tzinfo=ZoneInfo(self.tz)).strftime("%Z")


@lru_cache(maxsize=1)
def stations() -> dict[str, Station]:
    with open(DATA / "stations.csv", newline="", encoding="utf-8") as f:
        return {
            r["id"]: Station(**{**r, "lat": float(r["lat"]), "lon": float(r["lon"]),
                                "elevation_m": int(r["elevation_m"])})
            for r in csv.DictReader(f)
        }


def distance_km(lat1, lon1, lat2, lon2) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (math.sin((p2 - p1) / 2) ** 2
         + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2)
    return 2 * 6371 * math.asin(math.sqrt(a))


def zip_center(code: str) -> tuple[float, float]:
    """The center of a ZIP code. PO-box-only codes have no area, so the closest code number with the
    same three-digit prefix is used for those."""
    if not re.fullmatch(r"\d{5}", code):
        raise LocationError(f"SKYCODE_ZIP must be a 5-digit U.S. ZIP code, not {code!r}.")
    best = None
    with gzip.open(DATA / "zips.csv.gz", "rt", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["zip"][:3] != code[:3]:
                continue
            gap = abs(int(row["zip"]) - int(code))
            if best is None or gap < best[0]:
                best = (gap, float(row["lat"]), float(row["lon"]))
    if best is None:
        raise LocationError(f"ZIP code {code} isn't in the lookup table. Set SKYCODE_STATION instead.")
    return best[1], best[2]


def resolve(zip_code: str = "", station_id: str = "") -> Station:
    table = stations()
    if station_id:
        key = station_id.strip().upper()
        if key not in table and f"K{key}" in table:
            key = f"K{key}"
        if key not in table:
            raise LocationError(f"SKYCODE_STATION {station_id!r} isn't a supported airport. "
                                "See backend/app/data/stations.csv.")
        return table[key]
    if zip_code:
        lat, lon = zip_center(zip_code.strip())
        return min(table.values(), key=lambda s: distance_km(lat, lon, s.lat, s.lon))
    return table[DEFAULT_STATION]


@lru_cache(maxsize=1)
def home() -> Station:
    return resolve(os.environ.get("SKYCODE_ZIP", ""), os.environ.get("SKYCODE_STATION", ""))


def neighbors(station: Station) -> tuple[dict, dict]:
    near = next(n for n in NEAR if n["state"] != station.state)
    far = next(f for f in FAR if f["state"] != station.state)
    return near, far


def _clock(hour: int) -> str:
    special = {0: "12 AM (midnight)", 12: "12 PM (noon)"}
    return special.get(hour, f"{hour % 12 or 12} {'AM' if hour < 12 else 'PM'}")


def _minus(number) -> str:
    return str(number).replace("-", "−")


def placeholders(station: Station) -> dict[str, str]:
    near, far = neighbors(station)
    table = stations()
    lat, lon = round(station.lat, 2), round(station.lon, 2)
    values = {
        "station": station.id, "iem_id": station.iem_id, "city": station.city, "airport": station.airport,
        "state": station.state, "lat": str(lat), "lon": str(lon), "lon_text": _minus(lon), "tz": station.tz,
        "tz_abbr": station.tz_abbr, "tz_name": ZONE_NAMES.get(station.tz_abbr, station.tz_abbr),
        "utc_offset": str(station.utc_offset), "quiet_state": "VT" if station.state == "ME" else "ME",
        "far_counties": far["counties"],
    }
    for name, other in (("near", near), ("far", far)):
        values |= {f"{name}_station": other["station"], f"{name}_state": other["state"],
                   f"{name}_area": other["area"], f"{name}_city": table[other["station"]].city}
    return values


def clock_functions(station: Station) -> dict:
    """Placeholders that take a Zulu hour, such as {{local:17}}."""
    offset = station.utc_offset
    return {
        "local": lambda z: str((z - offset) % 24),
        "clock": lambda z: _clock((z - offset) % 24),
        "minus": lambda z: str(z - offset),
        "minus_text": lambda z: _minus(z - offset),
        "behind": lambda z: str(offset - z),
    }


def unknown_placeholders(text: str, station: Station | None = None) -> list[str]:
    station = station or home()
    values, functions = placeholders(station), clock_functions(station)
    return [m[0] for m in PLACEHOLDER.finditer(text) if m[1] not in (functions if m[2] else values)]


def localize(node, station: Station | None = None):
    """Fill in every placeholder inside a parsed YAML structure. Unknown ones are left as they are."""
    station = station or home()
    values, functions = placeholders(station), clock_functions(station)

    def replace(match):
        name, argument = match[1], match[2]
        if argument is not None:
            return functions[name](int(argument)) if name in functions else match[0]
        return values.get(name, match[0])

    def walk(value):
        if isinstance(value, str):
            return PLACEHOLDER.sub(replace, value)
        if isinstance(value, list):
            return [walk(v) for v in value]
        if isinstance(value, dict):
            return {k: walk(v) for k, v in value.items()}
        return value

    return walk(node)
