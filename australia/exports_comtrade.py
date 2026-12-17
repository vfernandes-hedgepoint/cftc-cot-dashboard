"""UN Comtrade connector for Australian raw cotton (HS 5201) exports."""

from __future__ import annotations

import argparse
import json
import logging
import os
import time
import tomllib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import requests

from australia.common import (
    BaseConnector,
    EXPORTS_METADATA_PATH,
    EXPORTS_PATH,
    RAW_DIR,
    ROOT_DIR,
    SOURCE_HEALTH_PATH,
    load_observations,
    marketing_year,
    save_observations,
    utc_now,
)

LOGGER = logging.getLogger(__name__)
SOURCE = "UN Comtrade HS 5201 exports"
BASE_URL = "https://comtradeapi.un.org"
FIRST_PERIOD = "201001"
LOOKBACK_MONTHS = 3
MAX_RECORDS = 100_000
REQUEST_TIMEOUT_SECONDS = 45
MAX_RETRIES = 5
WORLD_TOTAL_RELATIVE_TOLERANCE = 0.01
# Fallback labels for principal Australian raw-cotton destination markets. Comtrade's
# API often omits partner descriptions; unknown partners retain their stable M49 code.
PARTNER_NAMES = {
    32: "Argentina", 50: "Bangladesh", 64: "Bhutan", 76: "Brazil", 104: "Myanmar",
    116: "Cambodia", 144: "Sri Lanka", 156: "China", 356: "India", 360: "Indonesia",
    410: "South Korea", 458: "Malaysia", 462: "Maldives", 586: "Pakistan", 608: "Philippines",
    392: "Japan", 398: "Kazakhstan", 702: "Singapore", 704: "Vietnam", 764: "Thailand",
    784: "United Arab Emirates", 792: "Türkiye", 826: "United Kingdom", 840: "United States",
}


def get_api_key(secrets_path: Path | None = None) -> str | None:
    """Use COMTRADE_API_KEY from the environment, then local Streamlit secrets."""
    environment_key = os.getenv("COMTRADE_API_KEY")
    if environment_key and environment_key.strip():
        return environment_key.strip()
    path = secrets_path or ROOT_DIR / ".streamlit" / "secrets.toml"
    try:
        # Only the named credential is read from this file; no secrets are logged.
        with path.open("rb") as secret_file:
            value = tomllib.load(secret_file).get("COMTRADE_API_KEY")
    except (OSError, tomllib.TOMLDecodeError):
        return None
    return value.strip() if isinstance(value, str) and value.strip() else None


def _month_periods(start: str, end: str) -> list[str]:
    periods = pd.period_range(start=pd.Period(start, freq="M"), end=pd.Period(end, freq="M"), freq="M")
    return [period.strftime("%Y%m") for period in periods]


def _period_chunks(periods: list[str], size: int = 12) -> list[list[str]]:
    return [periods[index : index + size] for index in range(0, len(periods), size)]


def _as_month_start(period: str) -> pd.Timestamp:
    return pd.to_datetime(period, format="%Y%m").normalize()


class ComtradeExportsConnector(BaseConnector):
    source = SOURCE
    expected_update_frequency_days = 7

    def __init__(
        self,
        *,
        session: requests.Session | None = None,
        data_path: Path = EXPORTS_PATH,
        metadata_path: Path = EXPORTS_METADATA_PATH,
        raw_dir: Path = RAW_DIR,
        health_path: Path = SOURCE_HEALTH_PATH,
        secrets_path: Path | None = None,
        api_key: str | None = None,
    ) -> None:
        self.session = session or requests.Session()
        self.data_path = Path(data_path)
        self.metadata_path = Path(metadata_path)
        self.raw_dir = Path(raw_dir)
        self.health_path = Path(health_path)
        self.api_key = api_key if api_key is not None else get_api_key(secrets_path)
        self._last_request_at = 0.0

    def _request_json(self, path: str, params: dict[str, Any], *, authenticated: bool) -> dict[str, Any]:
        url = f"{BASE_URL}/{path.lstrip('/')}"
        headers = {"Accept": "application/json"}
        if authenticated:
            if not self.api_key:
                raise RuntimeError("COMTRADE_API_KEY is not configured.")
            headers["Ocp-Apim-Subscription-Key"] = self.api_key

        for attempt in range(MAX_RETRIES):
            wait_for = 1.05 - (time.monotonic() - self._last_request_at)
            if wait_for > 0:
                time.sleep(wait_for)
            try:
                response = self.session.get(
                    url,
                    params=params,
                    headers=headers,
                    timeout=REQUEST_TIMEOUT_SECONDS,
                    verify=True,
                )
                self._last_request_at = time.monotonic()
            except requests.RequestException as exc:
                self._last_request_at = time.monotonic()
                if attempt + 1 == MAX_RETRIES:
                    raise RuntimeError(f"UN Comtrade network request failed ({type(exc).__name__}).") from None
                time.sleep(min(2**attempt, 30))
                continue

            if response.status_code == 429:
                if attempt + 1 == MAX_RETRIES:
                    raise RuntimeError("UN Comtrade rate limit reached after retries (HTTP 429).")
                retry_after = response.headers.get("Retry-After", "")
                try:
                    delay = max(float(retry_after), 1.1)
                except ValueError:
                    delay = min(2**attempt, 30)
                time.sleep(delay)
                continue
            if response.status_code == 403 and authenticated:
                try:
                    error_payload = response.json()
                except ValueError:
                    error_payload = {}
                detail = str(error_payload.get("message", "")) if isinstance(error_payload, dict) else ""
                if "quota" in detail.lower():
                    retry_after = response.headers.get("Retry-After", "")
                    suffix = f" Retry after {retry_after} seconds." if retry_after.isdigit() else ""
                    raise RuntimeError(f"UN Comtrade call volume quota exhausted (HTTP 403).{suffix}")
                raise RuntimeError("UN Comtrade API access denied (HTTP 403).")
            if response.status_code == 401 and authenticated:
                raise RuntimeError("UN Comtrade API authentication rejected (HTTP 401).")
            if response.status_code >= 400:
                raise RuntimeError(f"UN Comtrade request failed (HTTP {response.status_code}).")
            try:
                payload = response.json()
            except ValueError:
                raise RuntimeError("UN Comtrade returned invalid JSON.") from None
            if payload.get("error"):
                raise RuntimeError("UN Comtrade returned an API error.")
            return payload
        raise RuntimeError("UN Comtrade request failed after retries.")

    def _fetch_availability(self, periods: list[str]) -> dict[str, dict[str, Any]]:
        available: dict[str, dict[str, Any]] = {}
        for chunk in _period_chunks(periods):
            payload = self._request_json(
                "/public/v1/getDA/C/M/HS",
                {"reporterCode": 36, "period": ",".join(chunk)},
                authenticated=False,
            )
            for dataset in payload.get("data", []):
                if int(dataset.get("reporterCode", 0)) != 36:
                    continue
                if dataset.get("classificationSearchCode") != "HS":
                    continue
                period = str(dataset.get("period", ""))
                if period in chunk:
                    available[period] = dataset
        return available

    def _fetch_period(self, period: str) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        offset = 0
        while True:
            payload = self._request_json(
                "/data/v1/get/C/M/HS",
                {
                    "reporterCode": 36,
                    "period": period,
                    "cmdCode": "5201",
                    "flowCode": "X",
                    "motCode": 0,
                    "customsCode": "C00",
                    "partner2Code": 0,
                    "maxRecords": MAX_RECORDS,
                    "offset": offset,
                },
                authenticated=True,
            )
            page = payload.get("data", [])
            if not isinstance(page, list):
                raise RuntimeError("UN Comtrade returned an invalid data page.")
            rows.extend(page)
            if len(page) < MAX_RECORDS:
                break
            offset += len(page)
        return rows

    def fetch(self) -> dict[str, Any]:
        """Fetch missing periods and the three most recent available months."""
        if not self.api_key:
            raise RuntimeError("COMTRADE_API_KEY is not configured.")
        now = utc_now()
        latest_completed = now.tz_localize(None).to_period("M") - 1
        periods = _month_periods(FIRST_PERIOD, latest_completed.strftime("%Y%m"))
        available = self._fetch_availability(periods)
        if not available:
            raise RuntimeError("UN Comtrade reports no monthly HS data for Australia in the requested period range.")

        existing = load_observations(self.data_path)
        existing_periods = set()
        if not existing.empty:
            existing_periods = set(pd.to_datetime(existing.loc[existing["source"] == SOURCE, "date"]).dt.strftime("%Y%m"))
        latest_available = max(available)
        recent_periods = set(_month_periods(
            (pd.Period(latest_available, freq="M") - (LOOKBACK_MONTHS - 1)).strftime("%Y%m"),
            latest_available,
        ))
        to_fetch = [period for period in sorted(available) if period not in existing_periods or period in recent_periods]
        if not to_fetch:
            raise RuntimeError("No available periods were selected for the refresh.")

        publication_by_period = {
            period: dataset.get("lastReleased") or dataset.get("firstReleased")
            for period, dataset in available.items()
        }
        records: list[dict[str, Any]] = []
        for chunk in _period_chunks(to_fetch):
            period_records = self._fetch_period(",".join(chunk))
            for record in period_records:
                record = dict(record)
                period = str(record.get("period", ""))
                if period not in chunk:
                    raise ValueError("Comtrade response contains an unrequested period.")
                record["_australia_published_at"] = publication_by_period.get(period)
                records.append(record)
        return {
            "data": records,
            "periods_requested": to_fetch,
            "latest_available_period": latest_available,
            "fetched_at": now.isoformat(),
        }

    @staticmethod
    def _aggregate_rows(raw: dict[str, Any]) -> list[dict[str, Any]]:
        """Keep the all-transport, all-customs and no-secondary-partner rows only."""
        selected = []
        for item in raw.get("data", []):
            required = ("period", "reporterCode", "partnerCode", "partner2Code", "motCode", "customsCode", "cmdCode", "flowCode")
            if any(item.get(column) is None for column in required):
                raise ValueError("Comtrade response is missing an identifying or breakdown field.")
            if str(item["reporterCode"]) != "36" or str(item["cmdCode"]) != "5201" or item["flowCode"] != "X":
                raise ValueError("Comtrade response contains an unexpected reporter, commodity, or flow.")
            if str(item["motCode"]) == "0" and item["customsCode"] == "C00" and str(item["partner2Code"]) == "0":
                selected.append(item)
        return selected

    def parse(self, raw: dict[str, Any]) -> pd.DataFrame:
        observations: list[dict[str, Any]] = []
        ingested_at = raw.get("fetched_at") or utc_now().isoformat()
        for item in self._aggregate_rows(raw):
            try:
                period = str(item["period"])
                partner_code = int(item["partnerCode"])
                date = _as_month_start(period)
            except (KeyError, TypeError, ValueError):
                continue
            # partnerCode 0 is the world aggregate, not a destination country.
            if partner_code <= 0:
                continue
            label = item.get("partnerDesc") or item.get("partnerISO") or PARTNER_NAMES.get(partner_code)
            region = str(label) if label else f"UN partner {partner_code}"
            publication = item.get("_australia_published_at") or raw.get("published_at_by_period", {}).get(period)
            weight_kg = item.get("netWgt")
            value_usd = item.get("primaryValue")
            if weight_kg is not None and pd.notna(weight_kg):
                observations.append({
                    "date": date,
                    "series": "exports_volume_t",
                    "region": region,
                    "value": float(weight_kg) / 1000.0,
                    "unit": "tonnes",
                    "source": SOURCE,
                    "published_at": publication,
                    "ingested_at": ingested_at,
                })
            if value_usd is not None and pd.notna(value_usd):
                observations.append({
                    "date": date,
                    "series": "exports_value_usd",
                    "region": region,
                    "value": float(value_usd),
                    "unit": "USD",
                    "source": SOURCE,
                    "published_at": publication,
                    "ingested_at": ingested_at,
                })
        frame = pd.DataFrame(observations, columns=[
            "date", "series", "region", "value", "unit", "source", "published_at", "ingested_at"
        ])
        if not frame.empty:
            frame["date"] = pd.to_datetime(frame["date"], errors="coerce").dt.normalize()
            frame["published_at"] = pd.to_datetime(frame["published_at"], errors="coerce", utc=True)
            frame["ingested_at"] = pd.to_datetime(frame["ingested_at"], errors="coerce", utc=True)
            frame["value"] = pd.to_numeric(frame["value"], errors="coerce")
        return frame

    def quality_warnings(self, raw: dict[str, Any], frame: pd.DataFrame) -> list[str]:
        """Compare available country sums with World for both weight and value."""
        selected = self._aggregate_rows(raw)
        periods: dict[str, list[dict[str, Any]]] = {}
        for item in selected:
            periods.setdefault(str(item["period"]), []).append(item)
        warnings = []
        for period, rows in sorted(periods.items()):
            world = [row for row in rows if int(row["partnerCode"]) == 0]
            countries = [row for row in rows if int(row["partnerCode"]) > 0]
            if len(world) != 1:
                warnings.append(f"{period}: expected one aggregate World row, found {len(world)}; totals not checked")
                continue
            for field, label in (("netWgt", "net weight kg"), ("primaryValue", "value USD")):
                world_value = world[0].get(field)
                values = [row.get(field) for row in countries]
                if world_value is None or not values or any(value is None for value in values):
                    warnings.append(f"{period}: {label} World comparison unavailable (missing values)")
                    continue
                total = sum(float(value) for value in values)
                expected = float(world_value)
                tolerance = max(abs(expected) * WORLD_TOTAL_RELATIVE_TOLERANCE, 0.01)
                if abs(total - expected) > tolerance:
                    warnings.append(
                        f"{period}: {label} country sum {total:,.2f} differs from World {expected:,.2f} by more than 1%"
                    )
        return warnings

    def validate(self, frame: pd.DataFrame) -> None:
        super().validate(frame)
        if frame["source"].ne(SOURCE).any():
            raise ValueError("Observations contain an unexpected source label.")
        if frame["value"].max() > 1_000_000_000_000:
            raise ValueError("Export observation exceeds the sanity-check ceiling.")
        if frame["series"].eq("exports_volume_t").any() and frame.loc[
            frame["series"] == "exports_volume_t", "value"
        ].max() > 100_000_000:
            raise ValueError("Export volume exceeds the sanity-check ceiling.")

    def save(self, frame: pd.DataFrame) -> int:
        added = save_observations(frame, self.data_path)
        self.raw_dir.mkdir(parents=True, exist_ok=True)
        raw_by_period: dict[str, list[dict[str, Any]]] = {}
        # Save only the response records, never request headers or credentials.
        for record in getattr(self, "_last_raw", {}).get("data", []):
            period = str(record.get("period", "unknown"))
            raw_by_period.setdefault(period, []).append(record)
        for period, records in raw_by_period.items():
            (self.raw_dir / f"comtrade_hs5201_{period}.json").write_text(
                json.dumps({"data": records}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
            )
        latest = pd.to_datetime(frame["date"]).max()
        metadata = {
            "source": SOURCE,
            "classification": "HS 2017 (H6) where reported; Comtrade HS search",
            "commodity_code": "5201",
            "frequency": "monthly",
            "latest_data_date": latest.strftime("%Y-%m-%d"),
            "last_fetched_utc": utc_now().isoformat(),
            "observation_rows": len(load_observations(self.data_path)),
        }
        self.metadata_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.metadata_path.with_suffix(self.metadata_path.suffix + ".tmp")
        temporary.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
        os.replace(temporary, self.metadata_path)
        return added

    def run(self, dry_run: bool = False) -> dict[str, Any]:
        original_fetch = self.fetch

        def tracked_fetch() -> dict[str, Any]:
            self._last_raw = original_fetch()
            return self._last_raw

        self.fetch = tracked_fetch  # type: ignore[method-assign]
        try:
            return super().run(dry_run=dry_run)
        finally:
            self.fetch = original_fetch  # type: ignore[method-assign]


def refresh_australia_cotton_exports(dry_run: bool = False) -> dict[str, Any]:
    """Refresh Australian raw-cotton export observations from UN Comtrade."""
    return ComtradeExportsConnector().run(dry_run=dry_run)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Fetch and validate without writing any files.")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    result = refresh_australia_cotton_exports(dry_run=args.dry_run)
    return 0 if result["status"] == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
