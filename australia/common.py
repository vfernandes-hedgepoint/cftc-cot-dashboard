"""Shared storage, validation, marketing-year, and source-health helpers."""

from __future__ import annotations

import json
import logging
import math
import os
import re
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

LOGGER = logging.getLogger(__name__)
ROOT_DIR = Path(__file__).resolve().parents[1]
PROCESSED_DIR = ROOT_DIR / "data" / "processed"
EXPORTS_PATH = PROCESSED_DIR / "australia_cotton_exports.parquet"
EXPORTS_METADATA_PATH = PROCESSED_DIR / "australia_cotton_exports_metadata.json"
SOURCE_HEALTH_PATH = PROCESSED_DIR / "australia_source_health.json"
RAW_DIR = ROOT_DIR / "data" / "raw" / "australia"

OBSERVATION_COLUMNS = [
    "date",
    "series",
    "region",
    "value",
    "unit",
    "source",
    "published_at",
    "ingested_at",
]
OBSERVATION_KEY = ["date", "series", "region", "source", "published_at"]
EXPECTED_UNITS = {
    "exports_volume_t": "tonnes",
    "exports_value_usd": "USD",
    "exports_value_aud_sitc": "AUD",
    "rainfall_mm": "mm",
    "tmax_c": "degC",
    "tmin_c": "degC",
    "forecast_rainfall_7d_mm": "mm",
    "storage_pct": "percent",
    "storage_ml": "ML",
    "allocation_pct": "percent",
}


def utc_now() -> pd.Timestamp:
    """Return the current UTC time as a timezone-aware pandas timestamp."""
    return pd.Timestamp.now(tz="UTC")


def marketing_year(value: Any) -> int:
    """Return the starting year of the August-to-July marketing year."""
    date = pd.Timestamp(value)
    return int(date.year if date.month >= 8 else date.year - 1)


def marketing_month(value: Any) -> int:
    """Return August=1 through July=12 for a date in the marketing year."""
    date = pd.Timestamp(value)
    return int((date.month - 8) % 12 + 1)


def validate_observations(frame: pd.DataFrame) -> None:
    """Raise ValueError if observations violate the shared long schema."""
    if frame.empty:
        raise ValueError("Observation data is empty.")
    missing = sorted(set(OBSERVATION_COLUMNS) - set(frame.columns))
    if missing:
        raise ValueError(f"Observation schema is missing columns: {', '.join(missing)}")
    data = frame[OBSERVATION_COLUMNS]
    required_columns = [column for column in OBSERVATION_COLUMNS if column != "published_at"]
    if data[required_columns].isna().any().any():
        raise ValueError("Observation data contains null required fields.")
    if data[OBSERVATION_KEY].duplicated().any():
        raise ValueError("Observation data contains duplicate keys.")
    if not pd.api.types.is_numeric_dtype(data["value"]):
        raise ValueError("Observation values must be numeric.")
    if not data["value"].map(lambda value: pd.notna(value) and math.isfinite(float(value))).all():
        raise ValueError("Observation values must be finite.")
    rainfall = data[data["series"] == "rainfall_mm"]
    if not rainfall.empty and (pd.to_numeric(rainfall["value"], errors="coerce") < 0).any():
        raise ValueError("Rainfall observations must be non-negative.")
    temperatures = data[data["series"].isin(["tmax_c", "tmin_c"])]
    if not temperatures.empty:
        numeric_temperatures = pd.to_numeric(temperatures["value"], errors="coerce")
        if ((numeric_temperatures < -90) | (numeric_temperatures > 70)).any():
            raise ValueError("Temperature observations are outside the sane range.")
    for series, unit in EXPECTED_UNITS.items():
        rows = data[data["series"] == series]
        if not rows.empty and not rows["unit"].eq(unit).all():
            raise ValueError(f"Series {series} must use unit {unit}.")
    unknown = sorted(set(data["series"].astype(str)) - set(EXPECTED_UNITS))
    if unknown:
        raise ValueError(f"Unrecognized series: {', '.join(unknown)}")


def _normalize_observations(frame: pd.DataFrame) -> pd.DataFrame:
    data = frame[OBSERVATION_COLUMNS].copy()
    data["date"] = pd.to_datetime(data["date"], errors="coerce").dt.normalize()
    data["published_at"] = pd.to_datetime(data["published_at"], errors="coerce", utc=True)
    data["ingested_at"] = pd.to_datetime(data["ingested_at"], errors="coerce", utc=True)
    data["value"] = pd.to_numeric(data["value"], errors="coerce")
    for column in ("series", "region", "unit", "source"):
        data[column] = data[column].astype("string")
    return data


def load_observations(path: Path = EXPORTS_PATH) -> pd.DataFrame:
    """Load a stored observation parquet, or return an empty schema frame."""
    if not path.exists():
        return pd.DataFrame(columns=OBSERVATION_COLUMNS)
    return _normalize_observations(pd.read_parquet(path))


def save_observations(frame: pd.DataFrame, path: Path = EXPORTS_PATH) -> int:
    """Append observations and de-duplicate by the revision-aware key."""
    normalized = _normalize_observations(frame)
    validate_observations(normalized)
    existing = load_observations(path)
    combined = pd.concat([existing, normalized] if not existing.empty else [normalized], ignore_index=True)
    combined = combined.drop_duplicates(OBSERVATION_KEY, keep="last")
    combined = combined.sort_values(["date", "series", "region", "source", "published_at"])
    validate_observations(combined)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    combined.to_parquet(temporary, index=False)
    os.replace(temporary, path)
    return max(0, len(combined) - len(existing))


def _read_health(path: Path = SOURCE_HEALTH_PATH) -> dict[str, dict[str, Any]]:
    if not path.exists():
        return {}
    try:
        parsed = json.loads(path.read_text(encoding="utf-8"))
        return parsed if isinstance(parsed, dict) else {}
    except (OSError, json.JSONDecodeError):
        LOGGER.warning("Could not read Australia source-health file; starting fresh.")
        return {}


def load_source_health(path: Path = SOURCE_HEALTH_PATH) -> pd.DataFrame:
    """Load source health and derive stale status from each source's cadence."""
    health = _read_health(path)
    rows = []
    now = utc_now()
    for source, values in health.items():
        row = {"source": source, **values}
        success = pd.to_datetime(row.get("last_success_utc"), errors="coerce", utc=True)
        days = float(row.get("expected_update_frequency_days", 7))
        if pd.notna(success) and now - success > pd.Timedelta(days=days):
            row["status"] = "stale"
        rows.append(row)
    return pd.DataFrame(rows)


def record_source_health(
    source: str,
    *,
    status: str,
    rows_added: int,
    latest_data_date: Any = None,
    error_message: str | None = None,
    warning_message: str | None = None,
    expected_update_frequency_days: int = 7,
    path: Path = SOURCE_HEALTH_PATH,
) -> None:
    """Atomically record the latest outcome for one connector source."""
    if status not in {"ok", "stale", "failed"}:
        raise ValueError("Source status must be ok, stale, or failed.")
    current = _read_health(path)
    previous = current.get(source, {})
    now = utc_now().isoformat()
    latest = pd.to_datetime(latest_data_date, errors="coerce")
    current[source] = {
        "last_attempt_utc": now,
        "last_success_utc": now if status == "ok" else previous.get("last_success_utc"),
        "status": status,
        "rows_added": int(rows_added),
        "latest_data_date": latest.strftime("%Y-%m-%d") if pd.notna(latest) else previous.get("latest_data_date"),
        "error_message": error_message,
        "warning_message": warning_message,
        "expected_update_frequency": f"{int(expected_update_frequency_days)} days",
        "expected_update_frequency_days": int(expected_update_frequency_days),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(current, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def redact_secret(message: str, secret: str | None = None) -> str:
    """Remove credential material from messages before logging or persistence."""
    safe = str(message)
    if secret:
        safe = safe.replace(secret, "[REDACTED]")
    safe = re.sub(
        r"(?i)(ocp-apim-subscription-key|subscription-key)(\s*[:=]\s*)[^\s&,;]+",
        r"\1\2[REDACTED]",
        safe,
    )
    return safe[:500]


class BaseConnector(ABC):
    """Template for fetch/parse/validate/save connector runs."""

    source = "unknown"
    expected_update_frequency_days = 7

    @abstractmethod
    def fetch(self) -> Any:
        """Retrieve source data."""

    @abstractmethod
    def parse(self, raw: Any) -> pd.DataFrame:
        """Convert source data to the shared observation schema."""

    def validate(self, frame: pd.DataFrame) -> None:
        validate_observations(frame)

    @abstractmethod
    def save(self, frame: pd.DataFrame) -> int:
        """Persist validated observations and return newly added row count."""

    def quality_warnings(self, raw: Any, frame: pd.DataFrame) -> list[str]:
        """Return non-fatal source-specific data-quality warnings."""
        return []

    def run(self, dry_run: bool = False) -> dict[str, Any]:
        """Execute connector stages, report failures, and never raise to a job runner."""
        try:
            raw = self.fetch()
            frame = self.parse(raw)
            self.validate(frame)
            warnings = [redact_secret(message, getattr(self, "api_key", None)) for message in self.quality_warnings(raw, frame)]
            for warning in warnings:
                LOGGER.warning("%s: %s", self.source, warning)
            added = 0 if dry_run else self.save(frame)
            latest = frame["date"].max() if not frame.empty else None
            if not dry_run:
                record_source_health(
                    self.source,
                    status="ok",
                    rows_added=added,
                    latest_data_date=latest,
                    warning_message="; ".join(warnings) if warnings else None,
                    expected_update_frequency_days=self.expected_update_frequency_days,
                    path=getattr(self, "health_path", SOURCE_HEALTH_PATH),
                )
            LOGGER.info(
                "%s completed: %d validated observations, %d rows added%s.",
                self.source,
                len(frame),
                added,
                " (dry run; no files written)" if dry_run else "",
            )
            return {"status": "ok", "rows_fetched": len(frame), "rows_added": added, "latest_data_date": latest, "warnings": warnings, "dry_run": dry_run}
        except Exception as exc:  # noqa: BLE001 - individual source failures must not abort the scheduler.
            secret = getattr(self, "api_key", None)
            message = redact_secret(str(exc), secret)
            LOGGER.error("%s failed: %s", self.source, message)
            if not dry_run:
                try:
                    old_health = _read_health()
                    previous_success = pd.to_datetime(old_health.get(self.source, {}).get("last_success_utc"), errors="coerce", utc=True)
                    stale = pd.notna(previous_success) and utc_now() - previous_success > pd.Timedelta(days=self.expected_update_frequency_days)
                    record_source_health(
                        self.source,
                        status="stale" if stale else "failed",
                        rows_added=0,
                        error_message=message,
                        expected_update_frequency_days=self.expected_update_frequency_days,
                        path=getattr(self, "health_path", SOURCE_HEALTH_PATH),
                    )
                except Exception as health_exc:  # noqa: BLE001 - preserve non-raising connector contract.
                    LOGGER.error("Could not write Australia source health (%s).", type(health_exc).__name__)
            return {"status": "failed", "rows_fetched": 0, "rows_added": 0, "error": message, "dry_run": dry_run}
