"""A made-up 31-run ensemble forecast, shaped like a response from Open-Meteo's ensemble API.

A cold front arrives on the afternoon of 2026-11-18, and the runs disagree about its timing and rain. The
mock API and scripts/make_samples.py both use it, so lessons and practice files share the same numbers.
"""

import math
import random

DATE = "2026-11-18"
MEMBERS = 30


def _member(rng):
    """Hourly rain (inches) and temperature (°F) for one run, 48 hours from 00Z on DATE."""
    arrival = rng.gauss(22.0, 4.5)          # hour (UTC) the front's rain starts
    amount = max(0.0, rng.gauss(0.16, 0.13))  # total rain from the front, inches
    duration = rng.uniform(3, 7)
    warm = rng.gauss(0, 2.0)                  # how warm this run's afternoon is
    rain, temp = [], []
    for h in range(48):
        r = 0.0
        if arrival <= h < arrival + duration:
            r = amount / duration
        rain.append(round(r, 3))
        local = (h - 5) % 24
        before = 41 + 11 * math.exp(-((local - 14) / 4.5) ** 2) + warm
        cooling = 7 * min(1.0, max(0.0, (h - arrival) / 6))
        temp.append(round(before - cooling + 1.5 * (h < arrival), 1))
    return rain, temp


def ensemble():
    rng = random.Random(1118)
    hourly = {"time": []}
    units = {"time": "iso8601"}
    for h in range(48):
        day = 18 + h // 24
        hourly["time"].append(f"2026-11-{day:02d}T{h % 24:02d}:00")
    names = ["precipitation"] + [f"precipitation_member{i:02d}" for i in range(1, MEMBERS + 1)]
    temps = ["temperature_2m"] + [f"temperature_2m_member{i:02d}" for i in range(1, MEMBERS + 1)]
    runs = [_member(rng) for _ in names]
    for name, (rain, _) in zip(names, runs):
        hourly[name] = rain
        units[name] = "inch"
    for name, (_, temp) in zip(temps, runs):
        hourly[name] = temp
        units[name] = "°F"
    return {
        "latitude": 35.5, "longitude": -97.5, "generationtime_ms": 0.5, "utc_offset_seconds": 0,
        "timezone": "GMT", "timezone_abbreviation": "GMT", "elevation": 397.0,
        "hourly_units": units, "hourly": hourly,
    }
