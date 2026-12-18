"""Daily climate records built from a station's hourly METARs.

Source: Iowa Environmental Mesonet ASOS archive, https://mesonet.agron.iastate.edu/request/download.phtml

Each row combines the 12Z observation with what happened over the next 12 hours (12Z to 00Z).
Days with a missing morning observation, or more than one missing hour of rain data, are skipped.
"""

import csv
import io
import time
from datetime import datetime, timedelta
from pathlib import Path

import httpx

URL = "https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py"
FIRST_YEAR, LAST_YEAR = 1996, 2025
INHG_TO_MB = 33.8639
REQUEST_DELAY = 2
COLUMNS = ["date", "year", "month", "doy", "temp_f", "dewpt_f", "pressure_mb", "pres_change_3h",
           "wind_kt", "precip_in", "rained", "high_f"]


def download_year(client: httpx.Client, iem_id: str, year: int) -> str:
    params = {
        "station": iem_id, "data": ["tmpf", "dwpf", "alti", "sknt", "p01i"],
        "year1": year, "month1": 1, "day1": 1, "year2": year + 1, "month2": 1, "day2": 2,
        "tz": "Etc/UTC", "format": "onlycomma", "latlon": "no", "missing": "M", "trace": "T", "report_type": 3,
    }
    for attempt in range(4):
        response = client.get(URL, params=params)
        if response.status_code not in (429, 503):
            break
        time.sleep(15 * (attempt + 1))
    response.raise_for_status()
    if not response.text.startswith("station,"):
        raise ValueError(f"unexpected response for {iem_id} {year}: {response.text[:100]!r}")
    return response.text


def _number(text):
    return None if text in ("M", "", None) else float(text)


def hourly_slots(texts) -> dict:
    """Map each UTC hour to its observation. A report at 11:54 belongs to the 12Z slot."""
    slots = {}
    for text in texts:
        for row in csv.DictReader(io.StringIO(text)):
            at = datetime.strptime(row["valid"], "%Y-%m-%d %H:%M")
            slot = at.replace(minute=0) + timedelta(hours=1 if at.minute >= 30 else 0)
            rain = row["p01i"]
            # METARs omit the rain group on dry hours, and older archives leave those values blank.
            if rain == "M" and row["tmpf"] != "M":
                rain = "0"
            slots[slot] = {
                "temp": _number(row["tmpf"]), "dewpoint": _number(row["dwpf"]), "altimeter": _number(row["alti"]),
                "wind": _number(row["sknt"]), "rain": 0.0 if rain == "T" else _number(rain),
            }
    return slots


def daily_rows(slots: dict, first: int, last: int) -> list[dict]:
    rows = []
    day = datetime(first, 1, 1)
    while day.year <= last:
        morning = slots.get(day + timedelta(hours=12))
        earlier = slots.get(day + timedelta(hours=9))
        later = [o for h in range(13, 25) if (o := slots.get(day + timedelta(hours=h)))]
        rain = [o["rain"] for o in later if o["rain"] is not None]
        temps = [o["temp"] for o in [morning, *later] if o and o["temp"] is not None]
        complete = (
            morning and earlier and earlier["altimeter"] is not None
            and None not in (morning["temp"], morning["dewpoint"], morning["altimeter"], morning["wind"])
            and len(rain) >= 11 and len(temps) >= 10
        )
        if complete:
            pressure = morning["altimeter"] * INHG_TO_MB
            total = round(sum(rain), 2)
            rows.append({
                "date": day.date().isoformat(), "year": day.year, "month": day.month,
                "doy": day.timetuple().tm_yday,
                "temp_f": round(morning["temp"]), "dewpt_f": round(morning["dewpoint"]),
                "pressure_mb": round(pressure, 1),
                "pres_change_3h": round(pressure - earlier["altimeter"] * INHG_TO_MB, 1),
                "wind_kt": int(morning["wind"]), "precip_in": total, "rained": total >= 0.01,
                "high_f": round(max(temps)),
            })
        day += timedelta(days=1)
    return rows


def build(iem_id: str, dest: Path, first=FIRST_YEAR, last=LAST_YEAR, on_year=None) -> int:
    """Download a station's record and write it to dest. Returns the number of days."""
    texts = []
    with httpx.Client(timeout=180, headers={"User-Agent": "SkyCode (self-hosted Python course)"}) as client:
        for year in range(first, last + 1):
            if on_year:
                on_year(year)
            texts.append(download_year(client, iem_id, year))
            time.sleep(REQUEST_DELAY)
    rows = daily_rows(hourly_slots(texts), first, last)
    if not rows:
        raise ValueError(f"no usable days for {iem_id}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".tmp")
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(dest)
    return len(rows)
