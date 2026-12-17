"""Daily Australian cotton-belt weather observations from NASA POWER."""

from __future__ import annotations

import argparse
import json
import logging
import time
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pandas as pd
import requests

from australia.common import (
    BaseConnector,
    OBSERVATION_COLUMNS,
    PROCESSED_DIR,
    ROOT_DIR,
    utc_now,
    save_observations,
)
from australia.footprint import VALLEY_CENTROIDS

LOGGER = logging.getLogger(__name__)
SOURCE = "NASA POWER Daily AG"
WEATHER_PATH = PROCESSED_DIR / "australia_weather_observed.parquet"
WEATHER_METADATA = PROCESSED_DIR / "australia_weather_observed_metadata.json"
RAW_DIR = ROOT_DIR / "data" / "raw" / "australia" / "power"
POWER_URL = "https://power.larc.nasa.gov/api/temporal/daily/point"
PARAMETERS = "PRECTOTCORR,T2M_MAX,T2M_MIN"
FIRST_YEAR = 2016


def _period_chunks(start: date, end: date, chunk_days: int = 366) -> list[tuple[date, date]]:
    chunks = []
    cursor = start
    while cursor <= end:
        stop = min(cursor + timedelta(days=chunk_days - 1), end)
        chunks.append((cursor, stop))
        cursor = stop + timedelta(days=1)
    return chunks


class ObservedWeatherConnector(BaseConnector):
    source = SOURCE
    expected_update_frequency_days = 1

    def __init__(
        self,
        *,
        session: requests.Session | None = None,
        data_path: Path = WEATHER_PATH,
        health_path: Path = PROCESSED_DIR / "australia_source_health.json",
    ) -> None:
        self.session = session or requests.Session()
        self.data_path = Path(data_path)
        self.health_path = Path(health_path)
        self.api_key = None

    def fetch(self) -> dict[str, Any]:
        end = date.today()
        start = date(FIRST_YEAR, 1, 1)
        regions = {"Australia cotton belt": (-30.5, 149.5), **VALLEY_CENTROIDS}
        raw_records: list[dict[str, Any]] = []
        for region, (lat, lon) in regions.items():
            for chunk_start, chunk_end in _period_chunks(start, end):
                response = self.session.get(
                    POWER_URL,
                    params={
                        "start": chunk_start.strftime("%Y%m%d"),
                        "end": chunk_end.strftime("%Y%m%d"),
                        "latitude": lat,
                        "longitude": lon,
                        "community": "ag",
                        "parameters": PARAMETERS,
                        "format": "JSON",
                        "units": "metric",
                    },
                    timeout=120,
                    verify=True,
                )
                if response.status_code == 429:
                    raise RuntimeError("NASA POWER rate limit reached (HTTP 429).")
                if response.status_code >= 400:
                    raise RuntimeError(f"NASA POWER request failed (HTTP {response.status_code}).")
                payload = response.json()
                raw_records.append({"region": region, "payload": payload})
                time.sleep(0.15)
        return {"records": raw_records, "fetched_at": utc_now().isoformat()}

    def parse(self, raw: dict[str, Any]) -> pd.DataFrame:
        observations: list[dict[str, Any]] = []
        ingested_at = raw.get("fetched_at") or utc_now().isoformat()
        for chunk in raw.get("records", []):
            region = chunk["region"]
            properties = chunk["payload"].get("properties", {})
            parameters = properties.get("parameter", {})
            for series, source_name, unit in (
                ("rainfall_mm", "PRECTOTCORR", "mm"),
                ("tmax_c", "T2M_MAX", "degC"),
                ("tmin_c", "T2M_MIN", "degC"),
            ):
                for date_key, value in parameters.get(source_name, {}).items():
                    try:
                        date_value = pd.to_datetime(date_key, format="%Y%m%d").normalize()
                        numeric = float(value)
                    except (TypeError, ValueError):
                        continue
                    if numeric in (-999.0, -9999.0):
                        continue
                    observations.append({
                        "date": date_value,
                        "series": series,
                        "region": region,
                        "value": numeric,
                        "unit": unit,
                        "source": SOURCE,
                        "published_at": ingested_at,
                        "ingested_at": ingested_at,
                    })
        frame = pd.DataFrame(observations, columns=OBSERVATION_COLUMNS)
        if not frame.empty:
            frame["date"] = pd.to_datetime(frame["date"], errors="coerce").dt.normalize()
            frame["published_at"] = pd.to_datetime(frame["published_at"], errors="coerce", utc=True)
            frame["ingested_at"] = pd.to_datetime(frame["ingested_at"], errors="coerce", utc=True)
            frame["value"] = pd.to_numeric(frame["value"], errors="coerce")
        return frame

    def validate(self, frame: pd.DataFrame) -> None:
        if frame.empty:
            raise ValueError("NASA POWER observation data is empty.")
        super().validate(frame)
        allowed = {"rainfall_mm", "tmax_c", "tmin_c"}
        if not set(frame["series"]).issubset(allowed):
            raise ValueError("Unexpected Australia weather series.")

    def save(self, frame: pd.DataFrame) -> int:
        added = save_observations(frame, self.data_path)
        RAW_DIR.mkdir(parents=True, exist_ok=True)
        latest = pd.to_datetime(frame["date"]).max()
        metadata = {
            "source": SOURCE,
            "licence": "NASA POWER: public open data; cite project and data version/access date",
            "source_url": "https://power.larc.nasa.gov/docs/referencing/",
            "api_url": POWER_URL,
            "parameters": PARAMETERS,
            "first_year": FIRST_YEAR,
            "latest_data_date": latest.strftime("%Y-%m-%d"),
            "observation_rows": len(pd.read_parquet(self.data_path)) if self.data_path.exists() else len(frame),
            "area_weighting": "Point samples from provisional valley/whole-belt locations; exact CLUM weights pending.",
        }
        WEATHER_METADATA.parent.mkdir(parents=True, exist_ok=True)
        temporary = WEATHER_METADATA.with_suffix(".tmp")
        temporary.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
        return added


def refresh_australia_observed_weather(dry_run: bool = False) -> dict[str, Any]:
    return ObservedWeatherConnector().run(dry_run=dry_run)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    import logging
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    result = refresh_australia_observed_weather(dry_run=args.dry_run)
    return 0 if result["status"] == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
