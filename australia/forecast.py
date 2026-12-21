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
from australia.tls import inject_windows_truststore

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
        retrieval_error = None
        for candidate_issue in (issue, issue - pd.Timedelta(hours=6), issue - pd.Timedelta(hours=12), issue - pd.Timedelta(hours=18), issue - pd.Timedelta(hours=24)):
            candidate_issue = pd.Timestamp(candidate_issue).floor("6h")
            for source_name in ("ecmwf", "aws", "azure", "google"):
                try:
                    client = Client(source=source_name, verify=True)
                    client.retrieve(
                        model="ifs",
                        stream="oper",
                        type="fc",
                        levtype="sfc",
                        param="tp",
                        date=candidate_issue.strftime("%Y%m%d"),
                        time=candidate_issue.hour,
                        step=tuple(range(24, 169, 24)),
                        target=str(grib_path),
                    )
                    if grib_path.exists():
                        issue = candidate_issue
                        break
                except Exception as exc:
                    retrieval_error = exc
            if grib_path.exists():
                break
        if not grib_path.exists():
            raise RuntimeError(f"ECMWF open-data retrieval failed after source/cycle fallback ({type(retrieval_error).__name__ if retrieval_error else 'Unknown'}).")

        try:
            import importlib
            xr = importlib.import_module("xarray")
            with xr.open_dataset(grib_path, engine="cfgrib") as ds:
                tp = ds["tp"]
                lats = ds["latitude"].values
                lons = ds["longitude"].values
                values = tp.values
        except Exception as exc:
            raise RuntimeError(f"ECMWF forecast GRIB could not be opened ({type(exc).__name__}: {exc}).") from exc

        rows = []
        preview = {"accumulated": None, "lat_grid": None, "lon_grid": None}
        previous_field = None
        for forecast_hour in range(24, 169, 24):
            index = (forecast_hour // 24) - 1
            if index >= len(values):
                continue
            cumulative_field = np.asarray(values[index], dtype="float32") * 1000.0
            daily_field = cumulative_field if previous_field is None else np.maximum(cumulative_field - previous_field, 0.0)
            previous_field = cumulative_field

            if np.asarray(lats).ndim == 1:
                lat_grid, lon_grid = np.meshgrid(lats, lons, indexing="ij")
            else:
                lat_grid, lon_grid = np.asarray(lats), np.asarray(lons)

            weight_path = PROCESSED_DIR / "australia_cotton_grid_weights.parquet"
            if weight_path.exists():
                weights = pd.read_parquet(weight_path)
                for name in weights["valley"].dropna().unique():
                    region_weights = weights[weights["valley"] == name]
                    weighted_values = []
                    weight_values = []
                    for _, grid_row in region_weights.iterrows():
                        distances = (lat_grid - float(grid_row["grid_lat"])) ** 2 + (lon_grid - float(grid_row["grid_lon"])) ** 2
                        iy, ix = np.unravel_index(int(distances.argmin()), distances.shape)
                        weighted_values.append(float(daily_field[iy, ix]))
                        weight_values.append(float(grid_row["weight"]))
                    weight_sum = sum(weight_values)
                    rainfall = sum(value * weight for value, weight in zip(weighted_values, weight_values)) / weight_sum if weight_sum > 0 else 0.0
                    rows.append({"region": name, "forecast_hour": forecast_hour, "value": max(rainfall, 0.0), "issue": issue.isoformat()})
            else:
                for name, (lat, lon) in VALLEY_CENTROIDS.items():
                    distances = (lat_grid - lat) ** 2 + (lon_grid - lon) ** 2
                    iy, ix = np.unravel_index(int(distances.argmin()), distances.shape)
                    rainfall = float(daily_field[iy, ix])
                    rows.append({"region": name, "forecast_hour": forecast_hour, "value": max(rainfall, 0.0), "issue": issue.isoformat()})

            if preview["accumulated"] is None:
                preview = {"accumulated": np.zeros_like(daily_field, dtype="float32"), "lat_grid": lat_grid, "lon_grid": lon_grid}
            preview["accumulated"] = preview["accumulated"] + np.maximum(np.asarray(daily_field), 0.0)

        if preview["accumulated"] is None:
            raise RuntimeError("ECMWF GRIB contained no 24-hour forecast fields.")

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
        areas_path = PROCESSED_DIR / "australia_cotton_footprint_areas.parquet"
        if areas_path.exists():
            areas = pd.read_parquet(areas_path)
            area_lookup = areas.set_index("valley")["area_ha"].to_dict()
            frame = frame[frame["region"].astype(str) != "Australia cotton belt"].copy()
            belt_rows = []
            for (date_value, series), group in frame.groupby(["date", "series"]):
                values = group.set_index("region")["value"]
                weighted = sum(float(values[name]) * float(area_lookup.get(name, 0.0)) for name in values.index if name in area_lookup)
                total_area = sum(float(area_lookup.get(name, 0.0)) for name in values.index if name in area_lookup)
                if total_area > 0:
                    sample = group.iloc[0]
                    belt_rows.append({**sample.to_dict(), "region": "Australia cotton belt", "value": weighted / total_area})
            if belt_rows:
                frame = pd.concat([frame, pd.DataFrame(belt_rows, columns=OBSERVATION_COLUMNS)], ignore_index=True)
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
    inject_windows_truststore()
    result = refresh_australia_forecast(dry_run=args.dry_run)
    return 0 if result["status"] == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())

def cumulative_to_daily_fields(values: list | tuple | Any) -> list:
    import numpy as np

    previous = None
    daily_fields = []
    for value in values:
        cumulative = np.asarray(value, dtype="float32")
        daily = cumulative if previous is None else np.maximum(cumulative - previous, 0.0)
        daily_fields.append(daily)
        previous = cumulative
    return daily_fields
