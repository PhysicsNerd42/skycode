#!/usr/bin/env python3
"""Build the ZIP code and airport tables used to look up a server's location offline.

    python scripts/build_locations.py CACHE_DIR

Outputs, in backend/app/data/:
  stations.csv   U.S. airports with hourly reports, a terminal forecast, and a long archive
  zips.csv.gz    the center point of every ZIP code area

Sources: Iowa Environmental Mesonet station metadata, the Aviation Weather Center station list,
and the U.S. Census Bureau ZCTA gazetteer.
"""

import csv
import gzip
import io
import json
import re
import sys
import time
import zipfile
from pathlib import Path

import httpx

OUT = Path(__file__).resolve().parents[1] / "backend" / "app" / "data"
NETWORK_URL = "https://mesonet.agron.iastate.edu/geojson/network/{state}_ASOS.geojson"
AIRPORTS_URL = "https://aviationweather.gov/data/cache/stations.cache.json.gz"
ZIPS_URL = ("https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2025_Gazetteer/"
            "2025_Gaz_zcta_national.zip")
STATES = ("AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY "
          "NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY").split()
ARCHIVE_SINCE = "1996-01-01"
EXCLUDED = {"PMDY"}
EXPANSIONS = {"Intl": "International", "Rgnl": "Regional", "Muni": "Municipal", "Arpt": "Airport", "Fld": "Field",
              "Cnty": "County", "Co": "County", "Mem": "Memorial", "Natl": "National",
              "N": "North", "S": "South", "E": "East", "W": "West", "Ft": "Fort", "Mtn": "Mountain",
              "Exec": "Executive", "Metro": "Metropolitan"}
NOT_CITY = set(EXPANSIONS) | set(EXPANSIONS.values())
COLUMNS = ["id", "iem_id", "city", "airport", "state", "lat", "lon", "elevation_m", "tz", "office"]


def fetch(client, cache, name, url) -> bytes:
    path = cache / name
    if not path.exists():
        response = client.get(url)
        response.raise_for_status()
        path.write_bytes(response.content)
        time.sleep(1)
    return path.read_bytes()


def airport_name(site: str) -> str:
    name = re.sub(r"[A-Za-z]+", lambda m: EXPANSIONS.get(m[0], m[0]), site)
    return name if re.search(r"Airport|Field|Base|AFB", name) else f"{name} Airport"


def city_name(site: str) -> str:
    words = [EXPANSIONS.get(w, w) for w in site.split("/")[0].split()]
    while len(words) > 1 and words[-1] in NOT_CITY:
        words.pop()
    return " ".join(words)


def build_stations(client, cache):
    airports = {a["icaoId"]: a["site"] for a in json.loads(
        gzip.decompress(fetch(client, cache, "airports.json.gz", AIRPORTS_URL))) if a.get("icaoId")}
    rows = []
    for state in STATES:
        data = json.loads(fetch(client, cache, f"{state}_ASOS.geojson", NETWORK_URL.format(state=state)))
        for feature in data["features"]:
            p = feature["properties"]
            attributes = p.get("attributes") or {}
            icao = p["sid"] if len(p["sid"]) == 4 else f"K{p['sid']}"
            if not (p["online"] and attributes.get("HASTAF") == "1" and attributes.get("HAS_PHOUR") == "1"
                    and (p["archive_begin"] or "9999") < ARCHIVE_SINCE and icao in airports and icao not in EXCLUDED):
                continue
            lon, lat = feature["geometry"]["coordinates"]
            rows.append({
                "id": icao, "iem_id": p["sid"], "city": city_name(airports[icao]),
                "airport": airport_name(airports[icao]), "state": state, "lat": round(lat, 4), "lon": round(lon, 4),
                "elevation_m": round(p["elevation"]), "tz": p["tzname"], "office": p["wfo"],
            })
    rows.sort(key=lambda r: r["id"])
    with open(OUT / "stations.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"stations.csv: {len(rows)} airports in {len({r['state'] for r in rows})} states")


def build_zips(client, cache):
    archive = zipfile.ZipFile(io.BytesIO(fetch(client, cache, "zips.zip", ZIPS_URL)))
    text = archive.read(archive.namelist()[0]).decode("utf-8-sig")
    lines = ["zip,lat,lon"]
    for row in csv.DictReader(io.StringIO(text), delimiter="|"):
        row = {k.strip(): v.strip() for k, v in row.items()}
        lines.append(f"{row['GEOID']},{float(row['INTPTLAT']):.3f},{float(row['INTPTLONG']):.3f}")
    (OUT / "zips.csv.gz").write_bytes(gzip.compress("\n".join(lines).encode(), mtime=0))
    print(f"zips.csv.gz: {len(lines) - 1} ZIP codes")


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    cache = Path(sys.argv[1])
    cache.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    with httpx.Client(timeout=120, follow_redirects=True) as client:
        build_stations(client, cache)
        build_zips(client, cache)


if __name__ == "__main__":
    main()
