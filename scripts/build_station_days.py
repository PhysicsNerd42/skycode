#!/usr/bin/env python3
"""Build sandbox/data/lga_days.csv, the practice climate record used by the Forecast Lab lessons.

    python scripts/build_station_days.py
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.climate import build  # noqa: E402

if __name__ == "__main__":
    days = build("LGA", ROOT / "sandbox" / "data" / "lga_days.csv", on_year=lambda y: print("downloading", y, flush=True))
    print(f"lga_days.csv: {days} days")
