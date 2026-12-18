#!/usr/bin/env python3
"""Build the student-friendly datasets in sandbox/data/ from the official NOAA files.

    python scripts/build_data.py SPC_CSV HURDAT2_TXT

Sources (download the newest versions):
  SPC tornado database:  https://www.spc.noaa.gov/wcm/#data   (e.g. 1950-2024_actual_tornadoes.csv)
  NHC HURDAT2 Atlantic:  https://www.nhc.noaa.gov/data/hurdat/ (e.g. hurdat2-1851-2025-092326.txt)

Outputs:
  tornadoes.csv     one row per tornado (whole-track rows only), friendly column names
  ok_tornadoes.csv  the Oklahoma subset
  hurricanes.csv    every Atlantic track point from 1950 on, one row per 6-hourly fix
"""

import csv
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "sandbox" / "data"

TOR_COLS = ["date", "year", "month", "day", "time_cst", "state", "magnitude", "injuries", "fatalities",
            "start_lat", "start_lon", "end_lat", "end_lon", "length_mi", "width_yd"]


def build_tornadoes(src):
    rows = []
    with open(src, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            # sg=1 is the entire track; sg=2 rows are extra per-state pieces of the same tornado.
            if r["sg"] not in ("1", "-9"):
                continue
            end_lat, end_lon = r["elat"], r["elon"]
            if float(end_lat or 0) == 0:  # SPC uses 0.0 for "no end point recorded"
                end_lat, end_lon = r["slat"], r["slon"]
            rows.append({
                "date": r["date"], "year": int(r["yr"]), "month": int(r["mo"]), "day": int(r["dy"]),
                "time_cst": r["time"][:5], "state": r["st"], "magnitude": int(r["mag"]),
                "injuries": int(r["inj"]), "fatalities": int(r["fat"]),
                "start_lat": r["slat"], "start_lon": r["slon"], "end_lat": end_lat, "end_lon": end_lon,
                "length_mi": r["len"], "width_yd": r["wid"],
            })
    rows.sort(key=lambda r: (r["date"], r["time_cst"]))
    for name, subset in [("tornadoes.csv", rows), ("ok_tornadoes.csv", [r for r in rows if r["state"] == "OK"])]:
        with open(OUT / name, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=TOR_COLS)
            w.writeheader()
            w.writerows(subset)
        print(f"{name}: {len(subset)} rows")


def coord(text):
    value = float(text[:-1])
    return -value if text[-1] in "SW" else value


def build_hurricanes(src):
    out = []
    with open(src, encoding="utf-8") as f:
        lines = f.read().splitlines()
    i = 0
    while i < len(lines):
        head = [p.strip() for p in lines[i].split(",")]
        storm_id, name, count = head[0], head[1].title(), int(head[2])
        year = int(storm_id[4:8])
        for line in lines[i + 1:i + 1 + count]:
            p = [x.strip() for x in line.split(",")]
            if year < 1950:
                continue
            pressure = int(p[7])
            out.append({
                "storm_id": storm_id, "name": name, "year": year,
                "date": f"{p[0][:4]}-{p[0][4:6]}-{p[0][6:]}", "time_utc": p[1], "record": p[2],
                "status": p[3], "lat": coord(p[4]), "lon": coord(p[5]), "wind_kt": int(p[6]),
                "pressure_mb": "" if pressure < 0 else pressure,
            })
        i += 1 + count
    with open(OUT / "hurricanes.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        w.writerows(out)
    print(f"hurricanes.csv: {len(out)} rows, {len({r['storm_id'] for r in out})} storms")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    OUT.mkdir(parents=True, exist_ok=True)
    build_tornadoes(sys.argv[1])
    build_hurricanes(sys.argv[2])
