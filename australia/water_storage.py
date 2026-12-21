"""BoM Water Data Online storage connector for representative Australian cotton valleys."""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any

import pandas as pd
import requests

from australia.common import (
    BaseConnector,
    OBSERVATION_COLUMNS,
    PROCESSED_DIR,
    RAW_DIR,
    SOURCE_HEALTH_PATH,
    utc_now,
)

SOURCE = "Bureau of Meteorology Water Data Online"
WATER_PATH = PROCESSED_DIR / "australia_water_storage.parquet"
WATER_METADATA = PROCESSED_DIR / "australia_water_storage_metadata.json"
DAM_REFERENCE = Path(__file__).resolve().parents[1] / "data" / "reference" / "australia_water_dams.json"
API_URL = "https://www.bom.gov.au/waterdata/services"
LOGGER = logging.getLogger(__name__)


class WaterStorageConnector(BaseConnector):
    source = SOURCE
    expected_update_frequency_days = 1

    def __init__(self, *, data_path: Path = WATER_PATH, health_path: Path = SOURCE_HEALTH_PATH):
        self.data_path = data_path
        self.health_path = health_path
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "Australia-cotton-monitor/1.0", "Accept": "application/json,text/plain,*/*"})

    def _get(self, params: dict[str, str]) -> Any:
        last_error = None
        request_params = {**params, "datasource": "0"}
        for attempt in range(4):
            try:
                response = self.session.get(API_URL, params=request_params, timeout=60)
                LOGGER.info("BoM HTTP status=%d request=%s", response.status_code, params.get("request"))
                response.raise_for_status()
                return response.json()
            except requests.RequestException as exc:
                last_error = exc
                if attempt < 3:
                    import time
                    time.sleep(2 ** attempt)
        raise last_error

    def _station_id(self, station_no: str) -> str:
        raw = self._get({"service": "kisters", "type": "QueryServices", "request": "getStationList", "format": "json", "station_no": station_no})
        if isinstance(raw, list) and len(raw) > 1:
            header = raw[0]
            for row in raw[1:]:
                record = dict(zip(header, row))
                if record.get("station_no") == station_no:
                    return str(record["station_id"])
        raise RuntimeError(f"BoM station_id not found for station {station_no}")

    def _timeseries_id(self, station_id: str) -> str:
        raw = self._get({"service": "kisters", "type": "QueryServices", "request": "getTimeseriesList", "format": "json", "station_id": station_id})
        candidates = []
        if isinstance(raw, list) and raw:
            header = raw[0]
            for row in raw[1:]:
                record = dict(zip(header, row))
                if record.get("parametertype_name") == "Storage Volume":
                    candidates.append(record)
        preferred = [row for row in candidates if any(term in str(row.get("ts_name", "")) for term in ("DailyMean", "Merged", "Harmonised", "Combined"))]
        if preferred:
            return str(preferred[0]["ts_id"])
        if candidates:
            return str(candidates[0]["ts_id"])
        raise RuntimeError(f"No BoM storage-volume timeseries found for station_id {station_id}")

    def fetch(self) -> dict[str, Any]:
        reference = json.loads(DAM_REFERENCE.read_text(encoding="utf-8"))
        now = pd.Timestamp.now(tz="UTC").normalize()
        start = (now - pd.Timedelta(days=3650)).strftime("%Y-%m-%dT00:00:00Z")
        end = now.strftime("%Y-%m-%dT23:59:59Z")
        dam_values = {}
        latest_dates = {}
        for dam in reference["dams"]:
            station_no = dam["station_no"]
            station_id = self._station_id(station_no)
            ts_id = self._timeseries_id(station_id)
            chunks = []
            for year in range((now - pd.Timedelta(days=3650)).year, now.year + 1):
                chunk_start = pd.Timestamp(year=year, month=1, day=1, tz="UTC")
                chunk_end = pd.Timestamp(year=year, month=12, day=31, tz="UTC")
                chunk_end = min(chunk_end, now)
                raw = self._get({"service": "kisters", "type": "QueryServices", "request": "getTimeseriesValues", "format": "json", "ts_id": ts_id, "from": chunk_start.strftime("%Y-%m-%dT00:00:00Z"), "to": chunk_end.strftime("%Y-%m-%dT23:59:59Z")})
                chunks.append(raw)
            dam_values[dam["dam"]] = {"dam": dam, "raw": chunks}
            if isinstance(chunks, list) and chunks:
                latest_dates[dam["dam"]] = now
        return {"dams": dam_values, "latest_dates": latest_dates}

    def parse(self, raw: dict[str, Any]) -> pd.DataFrame:
        rows = []
        ingested = utc_now()
        reference = json.loads(DAM_REFERENCE.read_text(encoding="utf-8"))
        dam_payload = raw["dams"]
        by_valley_date = {}

        for dam in reference["dams"]:
            payload = dam_payload.get(dam["dam"])
            if not payload:
                continue
            response = payload["raw"]
            items = []
            for chunk in response if isinstance(response, list) else []:
                items.extend(chunk if isinstance(chunk, list) else [])
            for item in items:
                data = item.get("data", []) if isinstance(item, dict) else []
                for timestamp, volume in data:
                    date = pd.to_datetime(timestamp, errors="coerce", utc=True)
                    if pd.isna(date) or volume is None:
                        continue
                    ml = float(volume)
                    if ml < 0:
                        continue
                    for valley in dam["valleys"]:
                        key = (valley, date.normalize())
                        bucket = by_valley_date.setdefault(key, {"storage_ml": 0.0, "capacity_ml": 0.0})
                        bucket["storage_ml"] += ml
                        bucket["capacity_ml"] += float(dam["capacity_ml"])

        for (valley, date), bucket in sorted(by_valley_date.items(), key=lambda item: (item[0][1], item[0][0])):
            storage_ml = float(bucket["storage_ml"])
            capacity_ml = float(bucket["capacity_ml"])
            pct = 100.0 * storage_ml / capacity_ml if capacity_ml > 0 else 0.0
            if pct > 120:
                pct = 120.0
            for series, value, unit in (("storage_ml", storage_ml, "ML"), ("storage_pct", pct, "percent")):
                rows.append({"date": date, "series": series, "region": valley, "value": value, "unit": unit, "source": SOURCE, "published_at": ingested, "ingested_at": ingested})

        frame = pd.DataFrame(rows, columns=OBSERVATION_COLUMNS)
        if frame.empty:
            raise RuntimeError("No BoM storage observations were parsed.")
        return frame

    def validate(self, frame: pd.DataFrame) -> None:
        super().validate(frame)
        storage_pct = frame[frame["series"] == "storage_pct"]
        if not storage_pct.empty:
            values = pd.to_numeric(storage_pct["value"], errors="coerce")
            if (values < 0).any() or (values > 120).any():
                raise ValueError("Storage percent is outside the sane range.")

    def save(self, frame: pd.DataFrame) -> int:
        from australia.common import save_observations
        added = save_observations(frame, self.data_path)
        latest = frame["date"].max()
        metadata = {
            "source": SOURCE,
            "licence": "BoM Water Data Online: CC BY 3.0 AU unless otherwise noted",
            "source_url": "https://www.bom.gov.au/waterdata/",
            "api_url": API_URL,
            "latest_data_date": pd.to_datetime(latest).strftime("%Y-%m-%d") if pd.notna(latest) else None,
            "history_days": 3650,
            "dams": str(DAM_REFERENCE),
        }
        temporary = WATER_METADATA.with_suffix(".tmp")
        temporary.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
        temporary.replace(WATER_METADATA)
        return added


def refresh_australia_water_storage(dry_run: bool = False) -> dict[str, Any]:
    return WaterStorageConnector().run(dry_run=dry_run)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level="INFO", format="%(asctime)s %(levelname)s %(message)s")
    result = refresh_australia_water_storage(dry_run=args.dry_run)
    return 0 if result["status"] == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
