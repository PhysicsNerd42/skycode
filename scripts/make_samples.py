#!/usr/bin/env python3
"""Generate the practice files in sandbox/data/ used by the capstone and the Forecast Lab project.

They have the exact shape of real API responses, but the weather in them is made up: a severe-weather
day in spring, then a cool day behind a cold front.

    python scripts/make_samples.py
"""

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "sandbox" / "data"
sys.path.insert(0, str(ROOT / "mockapi"))

from mockapi.ensemble import ensemble  # noqa: E402


def bump(h, peak, width):
    """A smooth hump centered on hour `peak`."""
    return math.exp(-((h - peak) / width) ** 2)


def forecast():
    hourly = {k: [] for k in ["time", "temperature_2m", "dew_point_2m", "pressure_msl", "wind_speed_10m",
                              "wind_direction_10m", "wind_gusts_10m", "precipitation_probability", "cape",
                              "wind_speed_925hPa", "wind_direction_925hPa", "wind_speed_500hPa",
                              "wind_direction_500hPa"]}
    for i in range(48):
        day, h = divmod(i, 24)
        hourly["time"].append(f"2026-05-{14 + day:02d}T{h:02d}:00")
        front = i >= 21  # a cold front passes at 9 PM on day 1
        if not front:
            temp = 66 + 20 * bump(h, 16, 5.5)
            dew = 61 + 8 * min(1, h / 12)
            pres = 1008.5 - 7.5 * (i / 20)
            wdir, wspd = 170 + i, 10 + 6 * bump(h, 16, 6)
            gust = wspd + 8 + 20 * bump(h, 18, 1.5)
            pop = 10 + 75 * bump(h, 18.5, 2.5)
            cape = 2900 * bump(h, 16, 3.5)
            dir925, spd925 = 200 + i // 2, 32 + 6 * bump(h, 18, 4)
            dir500, spd500 = 245 + i // 3, 58 + 6 * bump(h, 18, 5)
        else:
            k = i - 21
            temp = 64 - 6 * min(1, k / 8) + 8 * bump(h, 15, 4) * (day == 1)
            dew = 58 - 13 * min(1, k / 10)
            pres = 1001.5 + 12 * min(1, k / 22)
            wdir, wspd = 300, 14 - 3 * min(1, k / 20)
            gust = wspd + 10
            pop = max(5, 60 - 8 * k)
            cape = 150 * bump(h, 14, 3) * (day == 1)
            dir925, spd925 = 310, 22
            dir500, spd500 = 280, 45
        hourly["temperature_2m"].append(round(temp, 1))
        hourly["dew_point_2m"].append(round(dew, 1))
        hourly["pressure_msl"].append(round(pres, 1))
        hourly["wind_speed_10m"].append(round(wspd, 1))
        hourly["wind_direction_10m"].append(int(wdir))
        hourly["wind_gusts_10m"].append(round(gust, 1))
        hourly["precipitation_probability"].append(int(round(pop)))
        hourly["cape"].append(round(cape, 1))
        hourly["wind_speed_925hPa"].append(round(spd925, 1))
        hourly["wind_direction_925hPa"].append(int(dir925))
        hourly["wind_speed_500hPa"].append(round(spd500, 1))
        hourly["wind_direction_500hPa"].append(int(dir500))
    return {
        "_note": "SkyCode PRACTICE data: shaped exactly like an Open-Meteo response, but the weather is made up.",
        "latitude": 35.39, "longitude": -97.6, "timezone": "America/Chicago", "elevation": 397.0,
        "hourly_units": {"time": "iso8601", "temperature_2m": "°F", "dew_point_2m": "°F", "pressure_msl": "hPa",
                         "wind_speed_10m": "kn", "wind_direction_10m": "°", "wind_gusts_10m": "kn",
                         "precipitation_probability": "%", "cape": "J/kg", "wind_speed_925hPa": "kn",
                         "wind_direction_925hPa": "°", "wind_speed_500hPa": "kn", "wind_direction_500hPa": "°"},
        "hourly": hourly,
    }


def alerts():
    def alert(i, event, severity, urgency, area, headline, onset, ends, instruction):
        return {"id": f"skycode-practice-{i}", "type": "Feature", "properties": {
            "event": event, "severity": severity, "certainty": "Likely", "urgency": urgency, "areaDesc": area,
            "senderName": "NWS Practice Office", "headline": headline, "onset": onset, "ends": ends,
            "description": "PRACTICE ALERT for SkyCode. Not a real warning.", "instruction": instruction}}

    return {
        "_note": "SkyCode PRACTICE data: shaped like api.weather.gov alerts, but these alerts are made up.",
        "type": "FeatureCollection", "title": "Practice alerts (not real)",
        "features": [
            alert(1, "Severe Thunderstorm Warning", "Severe", "Immediate", "Practice County",
                  "Severe Thunderstorm Warning issued May 14 at 5:52PM until 6:45PM",
                  "2026-05-14T17:52:00-05:00", "2026-05-14T18:45:00-05:00",
                  "Move to an interior room on the lowest floor of a building."),
            alert(2, "Tornado Watch", "Extreme", "Future", "Practice County; Example County",
                  "Tornado Watch issued May 14 at 1:10PM until 9:00PM",
                  "2026-05-14T13:10:00-05:00", "2026-05-14T21:00:00-05:00",
                  "Review your severe weather safety plan."),
        ],
    }


# ---------- Forecast Lab (Unit 12) ----------
# A made-up stretch of November: rain on the 17th, then a front on the 18th ("today").

def obs_csv():
    """Hourly observations shaped like the Iowa Environmental Mesonet ASOS download (UTC times)."""
    lines = ["station,valid,tmpf,dwpf,alti,sknt,p01i"]
    rain_17 = {14: 0.02, 15: 0.06, 16: 0.07, 17: 0.04, 18: 0.02}  # 0.21" on the 17th, 12Z-00Z
    for i in range(38):  # 2026-11-17 00:54 through 2026-11-18 13:54
        day, h = divmod(i, 24)
        local = (h - 5) % 24
        if day == 0:
            temp = 44 + 4 * math.exp(-((local - 13) / 4) ** 2)
            dew = 40 + 2 * (h >= 14)
            alti = 29.92 - 0.004 * h
            rain = rain_17.get(h + 1, 0.0)  # an ob at 13:54 covers the hour ending ~14Z
        else:
            temp = 45 + 5 * min(1, max(0, (h - 6) / 6))
            dew = 42 + 2 * min(1, h / 12)
            alti = 29.90 - 0.03 * max(0, h - 5) / 3 if h <= 11 else 29.81 - 0.01 * (h - 11)
            rain = 0.0
        if day == 1 and h == 8:
            alti = 29.86
        if day == 1 and h == 11:
            temp, dew, alti = 50, 44, 29.81
        lines.append(f"LGA,2026-11-{17 + day} {h:02d}:54,{temp:.2f},{dew:.2f},{alti:.2f},"
                     f"{4 + (h % 5):.2f},{rain:.2f}")
    return "\n".join(lines) + "\n"


def nws_forecast():
    """Trimmed to the part of an api.weather.gov gridpoint forecast the project reads."""
    return {
        "_note": "SkyCode PRACTICE data: shaped like an api.weather.gov forecast, but made up.",
        "properties": {"periods": [
            {"number": 1, "name": "Today", "temperature": 53, "temperatureUnit": "F",
             "probabilityOfPrecipitation": {"unitCode": "wmoUnit:percent", "value": 60},
             "shortForecast": "Showers Likely"},
            {"number": 2, "name": "Tonight", "temperature": 38, "temperatureUnit": "F",
             "probabilityOfPrecipitation": {"unitCode": "wmoUnit:percent", "value": 70},
             "shortForecast": "Rain Showers"},
        ]},
    }


def forecast_log():
    """Two weeks of made-up past forecasts (date, p_clim, p_analog, p_ens, p_final, p_nws) and outcomes."""
    #        day  clim  analog ens   nws   rained
    rows = [(4, 0.27, 0.15, 0.10, 0.10, False), (5, 0.28, 0.20, 0.06, 0.10, False),
            (6, 0.27, 0.55, 0.81, 0.70, True), (7, 0.26, 0.40, 0.65, 0.60, True),
            (8, 0.26, 0.30, 0.42, 0.30, False), (9, 0.27, 0.10, 0.03, 0.00, False),
            (10, 0.27, 0.25, 0.13, 0.20, False), (11, 0.28, 0.35, 0.32, 0.40, True),
            (12, 0.28, 0.20, 0.00, 0.00, False), (13, 0.27, 0.45, 0.61, 0.50, False),
            (14, 0.27, 0.50, 0.87, 0.80, True), (15, 0.28, 0.15, 0.06, 0.10, False),
            (16, 0.27, 0.20, 0.16, 0.20, False), (17, 0.27, 0.45, 0.74, 0.70, None)]
    log = ["date,p_clim,p_analog,p_ens,p_final,p_nws"]
    outcomes = ["date,rained"]
    for day, c, a, e, nws, rained in rows:
        final = round((0.2 * c + 0.3 * a + 0.5 * e) * 10) / 10
        log.append(f"2026-11-{day:02d},{c},{a},{e},{final},{nws}")
        if rained is not None:  # the 17th gets checked when the program runs on the 18th
            outcomes.append(f"2026-11-{day:02d},{rained}")
    return "\n".join(log) + "\n", "\n".join(outcomes) + "\n"


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "sample_forecast.json").write_text(json.dumps(forecast(), indent=1))
    (OUT / "sample_alerts.json").write_text(json.dumps(alerts(), indent=1))
    ens = ensemble()
    ens = {"_note": "SkyCode PRACTICE data: shaped exactly like an Open-Meteo ensemble response, but made up.",
           **ens}
    (OUT / "sample_ensemble.json").write_text(json.dumps(ens, indent=1))
    (OUT / "sample_obs.csv").write_text(obs_csv())
    (OUT / "sample_nws.json").write_text(json.dumps(nws_forecast(), indent=1))
    log, outcomes = forecast_log()
    (OUT / "sample_forecast_log.csv").write_text(log)
    (OUT / "sample_outcomes.csv").write_text(outcomes)
    print("wrote the capstone and Forecast Lab practice files")
