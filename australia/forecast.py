"""ECMWF open-data 7-day rainfall forecast for Australia cotton valleys."""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any

import pandas as pd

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
SOURCE = "ECMWF Open Data 7-day rainfall forecast"
FORECAST_PATH = PROCESSED_DIR / "australia_rainfall_forecast.parquet"
FORECAST_METADATA = PROCESSED_DIR / "australia_rainfall_forecast_metadata.json"
FORECAST_PREVIEW = PROCESSED_DIR / "australia_rainfall_forecast_preview.parquet"
RAW_DIR = ROOT_DIR / "data" / "raw" / "australia" / "ecmwf"


class ForecastConnector(BaseConnector):
    source = SOURCE
    expected_update_frequency_days = 1

    def __init__(self, *, data_path: Path = FORECAST_PATH, health_path: Path = PROCESSED_DIR / "australia_source_health.json"):
        self.data_path = Path(data_path)
        self.health_path = Path(health_path)
        self.api_key = None

    def fetch(self) -> dict[str, Any]:
        try:
            import importlib
            ecmwf_open = importlib.import_module("ecmwf.opendata")
            Client = getattr(ecmwf_open, "Client")
        except ImportError:
            raise RuntimeError("ecmwf-opendata is not installed; forecast fetch unavailable.")
        import numpy as np

        RAW_DIR.mkdir(parents=True, exist_ok=True)
        issue = utc_now().floor("12h")
        grib_path = RAW_DIR / f"ecmwf_tp_{issue.strftime('%Y%m%d_%H')}.grib2"
        client = Client(source="ecmwf", verify=True)
        client.retrieve(
            model="ifs",
            stream="oper",
            type="fc",
            levtype="sfc",
            param="tp",
            date=issue.strftime("%Y%m%d"),
            time=issue.hour,
            step=tuple(range(24, 169, 24)),
            target=str(grib_path),
        )
        if not grib_path.exists():
            raise RuntimeError("ECMWF open-data download did not create the GRIB target.")

        try:
            import importlib
            xr = importlib.import_module("xarray")
            with xr.open_dataset(grib_path, engine="cfgrib") as ds:
                tp = ds["tp"]
                lats = ds["latitude"].values
                lons = ds["longitude"].values
                values = tp.values
        except Exception as exc:
            raise RuntimeError(f"ECMWF forecast GRIB could not be opened ({type(exc).__name__}).") from None

        rows = []
        preview = []
        for forecast_hour in range(24, 169, 24):
            index = (forecast_hour // 24) - 1
            if index >= len(values):
                continue
            daily_field = np.asarray(values[index]) * 1000.0
            if len(lats.shape) == 1:
                lat_grid, lon_grid = np.meshgrid(lats, lons, indexing="ij")
            else:
                lat_grid, lon_grid = lats, lons
            for name, (lat, lon) in VALLEY_CENTROIDS.items():
                distances = (lat_grid - lat) ** 2 + (lon_grid - lon) ** 2
                iy, ix = np.unravel_index(int(distances.argmin()), distances.shape)
                rainfall = float(daily_field[iy, ix])
                rows.append({"region": name, "forecast_hour": forecast_hour, "value": max(rainfall, 0.0), "issue": issue.isoformat()})
            step_preview = np.asarray(daily_field)
            if not preview:
                accumulated_preview = np.zeros_like(step_preview, dtype="float32")
            else:
                accumulated_preview = np.asarray(preview["accumulated"]) if isinstance(preview, dict) else accumulated_preview
            accumulated_preview = accumulated_preview + np.maximum(step_preview, 0.0)
            preview = {"accumulated": accumulated_preview, "lat_grid": lat_grid, "lon_grid": lon_grid}

        valley_totals = {}
        for row in rows:
            valley_totals.setdefault(row["region"], 0.0)
            valley_totals[row["region"]] += float(row["value"])
        totals = [{"region": name, "forecast_hour": 168, "value": total, "issue": issue.isoformat()} for name, total in valley_totals.items()]

        step_preview = preview["accumulated"]
        preview_rows = []
        lat_grid = preview["lat_grid"]
        lon_grid = preview["lon_grid"]
        for iy in range(0, step_preview.shape[0], 5):
            for ix in range(0, step_preview.shape[1], 5):
                preview_rows.append({
                    "forecast_hour": 168,
                    "latitude": float(lat_grid[iy, ix]),
                    "longitude": float(lon_grid[iy, ix]),
                    "rainfall_mm": float(max(step_preview[iy, ix], 0.0)),
                })
        return {"rows": totals, "preview": preview_rows, "issue": issue.isoformat()}

    def parse(self, raw: dict[str, Any]) -> pd.DataFrame:
        observations = []
        issue = raw.get("issue") or utc_now().isoformat()
        self._last_preview = raw.get("preview", [])
        valid_end = pd.to_datetime(issue).tz_localize(None) + pd.Timedelta(hours=168)
        for row in raw.get("rows", []):
            observations.append({
                "date": valid_end.normalize(),
                "series": "forecast_rainfall_7d_mm",
                "region": row["region"],
                "value": float(row["value"]),
                "unit": "mm",
                "source": SOURCE,
                "published_at": issue,
                "ingested_at": utc_now().isoformat(),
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
            raise ValueError("ECMWF forecast data is empty.")
        super().validate(frame)

    def save(self, frame: pd.DataFrame) -> int:
        added = save_observations(frame, self.data_path)
        preview_path = self.data_path.with_name("australia_rainfall_forecast_preview.parquet")
        # The preview is refreshed rather than appended.
        preview_rows = getattr(self, "_last_preview", [])
        if preview_rows:
            import pandas as pd
            pd.DataFrame(preview_rows).to_parquet(preview_path, index=False)
        metadata = {
            "source": SOURCE,
            "licence": "ECMWF Open Data CC BY 4.0",
            "source_url": "https://www.ecmwf.int/en/forecasts/datasets/open-data",
            "latest_data_date": pd.to_datetime(frame["date"]).max().strftime("%Y-%m-%d"),
        }
        FORECAST_METADATA.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
        return added


def refresh_australia_forecast(dry_run: bool = False) -> dict[str, Any]:
    return ForecastConnector().run(dry_run=dry_run)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    result = refresh_australia_forecast(dry_run=args.dry_run)
    return 0 if result["status"] == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
