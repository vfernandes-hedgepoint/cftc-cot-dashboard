"""Compact Australia cotton-map previews for observed and forecast rainfall."""

from __future__ import annotations

import argparse
import json
import logging
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from australia.common import PROCESSED_DIR, load_observations
from australia.footprint import FOOTPRINT_GEOJSON, VALLEY_CENTROIDS

LOGGER = logging.getLogger(__name__)
OBSERVED_PATH = PROCESSED_DIR / "australia_weather_observed.parquet"
FORECAST_PATH = PROCESSED_DIR / "australia_rainfall_forecast_preview.parquet"
OBSERVED_7 = PROCESSED_DIR / "australia_rainfall_observed_7d_preview.parquet"
OBSERVED_15 = PROCESSED_DIR / "australia_rainfall_observed_15d_preview.parquet"
MAP_METADATA = PROCESSED_DIR / "australia_map_previews_metadata.json"


def build_map_previews(*, dry_run: bool = False) -> dict[str, Path]:
    end_date = pd.Timestamp(date.today()).normalize()
    rows_7 = []
    rows_15 = []
    if OBSERVED_PATH.exists():
        observed = pd.read_parquet(OBSERVED_PATH)
        observed["date"] = pd.to_datetime(observed["date"], errors="coerce")
        rain = observed[observed["series"] == "rainfall_mm"].copy()
        latest = rain["date"].max() if not rain.empty else None
        if pd.notna(latest):
            end_date = pd.Timestamp(latest).normalize()
        for region, (lat, lon) in VALLEY_CENTROIDS.items():
            region_rain = rain[rain["region"] == region]
            for days, target in ((7, rows_7), (15, rows_15)):
                window = region_rain[(region_rain["date"] > end_date - timedelta(days=days)) & (region_rain["date"] <= end_date)]
                target.append({"latitude": lat, "longitude": lon, "valley": region, "rainfall_mm": float(window["value"].sum())})

    if not rows_7:
        rows_7 = [{"latitude": lat, "longitude": lon, "valley": name, "rainfall_mm": 0.0} for name, (lat, lon) in VALLEY_CENTROIDS.items()]
    if not rows_15:
        rows_15 = [{"latitude": lat, "longitude": lon, "valley": name, "rainfall_mm": 0.0} for name, (lat, lon) in VALLEY_CENTROIDS.items()]

    forecast = pd.DataFrame()
    if FORECAST_PATH.exists():
        forecast = pd.read_parquet(FORECAST_PATH)

    metadata = {
        "end_date": end_date.strftime("%Y-%m-%d"),
        "observed_source": "NASA POWER Daily AG" if OBSERVED_PATH.exists() else "No observed data",
        "forecast_source": "ECMWF Open Data 7-day rainfall" if FORECAST_PATH.exists() else "No forecast data",
        "footprint": str(FOOTPRINT_GEOJSON),
        "caveat": "Valley-point previews are compact representatives and do not claim exact CLUM commodity area coverage.",
    }

    if dry_run:
        return {}

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows_7).to_parquet(OBSERVED_7, index=False)
    pd.DataFrame(rows_15).to_parquet(OBSERVED_15, index=False)
    if not forecast.empty:
        forecast.to_parquet(PROCESSED_DIR / "australia_rainfall_forecast_preview.parquet", index=False)
    MAP_METADATA.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    LOGGER.info("Wrote compact Australia rainfall map previews.")
    return {"7d": OBSERVED_7, "15d": OBSERVED_15, "forecast": FORECAST_PATH, "metadata": MAP_METADATA}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    build_map_previews(dry_run=args.dry_run)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
