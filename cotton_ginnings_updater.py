from __future__ import annotations

import os
import tomllib
import time
from pathlib import Path
from typing import Iterable

import pandas as pd
import requests

BASE_DIR = Path(__file__).resolve().parent
SECRETS_PATH = BASE_DIR / ".streamlit" / "secrets.toml"
DATA_FILENAME = "usda_cotton_ginnings.parquet"
API_URL = "https://quickstats.nass.usda.gov/api/api_GET/"
PARAM_VALUES_URL = "https://quickstats.nass.usda.gov/api/get_param_values"

UNIT = "RUNNING BALES"
SERIES = {
    "All cotton": "COTTON - GINNED BALES, MEASURED IN RUNNING BALES",
    "Upland": "COTTON, UPLAND - GINNED BALES, MEASURED IN RUNNING BALES",
    "Pima": "COTTON, PIMA - GINNED BALES, MEASURED IN RUNNING BALES",
}

GINNING_RELEASE_PERIOD_ORDER = (
    "FIRST OF AUG", "MID AUG", "FIRST OF SEP", "MID SEP", "FIRST OF OCT", "MID OCT",
    "FIRST OF NOV", "MID NOV", "FIRST OF DEC", "MID DEC", "FIRST OF JAN",
    "MID JAN", "FIRST OF FEB", "FIRST OF MAR", "FIRST OF MAY", "MAY",
)


def get_api_key(api_key: str | None = None) -> str | None:
    if api_key:
        return api_key
    for name in ("USDA_QUICKSTATS_API_KEY", "QUICKSTATS_API_KEY", "NASS_API_KEY"):
        value = os.getenv(name)
        if value:
            return value
    if SECRETS_PATH.exists():
        with SECRETS_PATH.open("rb") as handle:
            secrets = tomllib.load(handle)
        for name in ("USDA_QUICKSTATS_API_KEY", "QUICKSTATS_API_KEY", "NASS_API_KEY"):
            if secrets.get(name):
                return secrets[name]
    return None


def crop_year_for_date(date: pd.Timestamp) -> int:
    date = pd.Timestamp(date)
    return int(date.year if date.month >= 8 else date.year - 1)


def crop_year_day(date: pd.Timestamp) -> int:
    date = pd.Timestamp(date)
    season_start = pd.Timestamp(crop_year_for_date(date), 8, 1)
    return int((date - season_start).days)


def align_to_crop_year(df: pd.DataFrame) -> pd.DataFrame:
    result = df.copy()
    result["release_date"] = pd.to_datetime(result["release_date"], errors="coerce")
    result = result.dropna(subset=["release_date"])
    result["crop_year"] = result["release_date"].map(crop_year_for_date)
    result["crop_year_day"] = result["release_date"].map(crop_year_day)
    sort_columns = ["crop_year", "crop_year_day"]
    if "state_name" in result.columns:
        sort_columns.append("state_name")
    return result.sort_values(sort_columns)


def period_to_month_day(reference_period: str) -> tuple[int, int] | None:
    months = {
        "JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5,
        "JUN": 6, "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10,
        "NOV": 11, "DEC": 12,
    }
    text = str(reference_period).upper()
    for name, month in months.items():
        if name in text:
            day = 1 if text.startswith("FIRST") else 15
            return month, day
    return None


def infer_release_date(year: int, reference_period: str, load_time: object | None = None) -> pd.Timestamp:
    month_day = period_to_month_day(reference_period)
    if month_day is None:
        return pd.NaT

    month, approximate_day = month_day
    calendar_year = year + 1 if month < 8 else year

    if load_time:
        loaded = pd.to_datetime(load_time, errors="coerce")
        if (
            pd.notna(loaded)
            and int(loaded.year) == calendar_year
            and int(loaded.month) == month
        ):
            return loaded.normalize()

    return pd.Timestamp(calendar_year, month, approximate_day)


def clean_numeric_value(raw: object) -> float | None:
    if raw is None:
        return None
    text = str(raw).strip()
    if text in {"", "(D)", "(Z)", "NA", "N/A", "--", "NULL"}:
        return None
    try:
        return float(text.replace(",", "").replace("(D)", ""))
    except ValueError:
        return None


def validate_ginnings(df: pd.DataFrame) -> list[str]:
    warnings: list[str] = []
    if df.empty:
        return ["No rows returned"]
    if "unit_desc" in df.columns:
        mismatches = sorted(set(df["unit_desc"].dropna().astype(str).str.upper()) - {UNIT})
        if mismatches:
            warnings.append("Unit mismatch: " + ", ".join(mismatches))

    for (series_name, agg_level, state_name), group in df.groupby(
        ["series_name", "agg_level_desc", "state_name"], dropna=False
    ):
        dated = group.dropna(subset=["release_date", "value"]).sort_values("release_date")
        duplicate_count = int(dated["release_date"].duplicated().sum())
        if duplicate_count:
            warnings.append(f"Duplicate release dates: {series_name} / {state_name or agg_level}")
        values = dated["value"].tolist()
        if any(b < a for a, b in zip(values, values[1:])):
            warnings.append(f"Non-monotonic cumulative values: {series_name} / {state_name or agg_level}")
    return warnings


def parse_quickstats_rows(rows: Iterable[dict], series_name: str) -> pd.DataFrame:
    parsed = pd.DataFrame(rows)
    if parsed.empty:
        return parsed

    required = {"year", "reference_period_desc", "Value", "unit_desc", "agg_level_desc", "state_name", "state_alpha"}
    missing = sorted(required - set(parsed.columns))
    if missing:
        raise ValueError("Unexpected Quick Stats response; missing columns: " + ", ".join(missing))

    result = parsed.copy()
    result["series_name"] = series_name
    result["release_date"] = [
        infer_release_date(
            int(row["year"]),
            row["reference_period_desc"],
            row.get("load_time"),
        )
        for row in parsed.to_dict("records")
    ]
    result["value"] = result["Value"].map(clean_numeric_value)
    result["value_status"] = result["Value"].astype(str).str.strip()
    result["year"] = pd.to_numeric(result["year"], errors="coerce").astype("Int64")
    result["state_name"] = result["state_name"].fillna("").astype(str).str.strip()
    result["state_alpha"] = result["state_alpha"].fillna("").astype(str).str.strip()
    keep = [
        "series_name", "year", "reference_period_desc", "release_date", "agg_level_desc",
        "state_name", "state_alpha", "unit_desc", "value", "value_status", "Value", "load_time",
    ]
    return result[keep].dropna(subset=["release_date"]).sort_values(["series_name", "year", "release_date", "state_name"])


def _fetch_with_retries(api_key: str, params: dict, retries: int = 3, timeout: int = 120) -> list[dict]:
    for attempt in range(retries):
        try:
            response = requests.get(API_URL, params={**params, "key": api_key, "format": "JSON"}, timeout=timeout)
            if response.status_code == 429:
                time.sleep(2 ** attempt)
                continue
            response.raise_for_status()
            payload = response.json()
            if "error" in payload:
                raise RuntimeError("; ".join(payload["error"] if isinstance(payload["error"], list) else [str(payload["error"])]))
            return payload.get("data", [])
        except requests.RequestException:
            if attempt == retries - 1:
                raise
            time.sleep(2 ** attempt)
    raise RuntimeError("USDA Quick Stats request failed after retries")


def fetch_ginnings(api_key: str | None = None, start_year: int = 2005) -> tuple[pd.DataFrame, list[str]]:
    resolved_key = get_api_key(api_key)
    if not resolved_key:
        raise RuntimeError("missing_api_key")

    frames: list[pd.DataFrame] = []
    for series_name, short_desc in SERIES.items():
        for agg_level_desc in ("NATIONAL", "STATE"):
            rows = _fetch_with_retries(resolved_key, {
                "source_desc": "SURVEY",
                "sector_desc": "CROPS",
                "group_desc": "FIELD CROPS",
                "commodity_desc": "COTTON",
                "short_desc": short_desc,
                "agg_level_desc": agg_level_desc,
                "year__GE": start_year,
            })
            if rows:
                frames.append(parse_quickstats_rows(rows, series_name))

    if not frames:
        return pd.DataFrame(), ["No ginnings records returned"]
    result = pd.concat(frames, ignore_index=True)
    mismatched = result[result["unit_desc"].fillna("").str.upper().ne(UNIT)]
    if not mismatched.empty:
        raise RuntimeError("Unit mismatch in USDA ginnings response: " + ", ".join(sorted(set(mismatched["unit_desc"]))))
    result = align_to_crop_year(result)
    result["is_withheld"] = result["Value"].astype(str).str.strip().isin({"(D)", "(Z)", "(NA)"})
    return result, validate_ginnings(result)


def refresh_ginnings(data_dir: str | Path = BASE_DIR, api_key: str | None = None, force: bool = False) -> dict:
    data_dir = Path(data_dir)
    path = data_dir / DATA_FILENAME
    resolved_key = get_api_key(api_key)
    if not resolved_key:
        return {"did_update": False, "skipped": True, "reason": "missing_api_key", "path": str(path), "warnings": []}
    try:
        df, warnings = fetch_ginnings(resolved_key)
        if df.empty:
            return {"did_update": False, "skipped": False, "reason": "empty_response", "path": str(path), "warnings": warnings}
        df.to_parquet(path, index=False)
        return {"did_update": True, "skipped": False, "reason": None, "path": str(path), "warnings": warnings, "rows": len(df)}
    except requests.RequestException as exc:
        return {"did_update": False, "skipped": False, "reason": "api_error", "error": str(exc), "path": str(path), "warnings": []}
    except (RuntimeError, ValueError) as exc:
        return {"did_update": False, "skipped": False, "reason": "api_error", "error": str(exc), "path": str(path), "warnings": []}


def load_ginnings(path: str | Path) -> pd.DataFrame:
    path = Path(path)
    if not path.exists():
        return pd.DataFrame()
    df = pd.read_parquet(path)
    for column in ("release_date",):
        df[column] = pd.to_datetime(df[column], errors="coerce")
    return align_to_crop_year(df)


def fixture_ginnings() -> pd.DataFrame:
    """Small deterministic dataset for dry-run mode and tests."""
    rows = []
    for series_name in ("All cotton", "Upland", "Pima"):
        base = {"All cotton": 15500000, "Upland": 14500000, "Pima": 1000000}[series_name]
        for crop_year in range(2018, 2026):
            for month, day, fraction in (
                (8, 1, 0.02), (9, 15, 0.08), (10, 1, 0.25), (10, 15, 0.38),
                (11, 1, 0.55), (11, 15, 0.68), (12, 1, 0.78), (12, 15, 0.84),
                (1, 1, 0.88), (1, 15, 0.91), (2, 1, 0.94), (3, 1, 0.98), (5, 15, 1.00),
            ):
                calendar_year = crop_year if month >= 8 else crop_year + 1
                rows.append({
                    "series_name": series_name,
                    "year": crop_year,
                    "reference_period_desc": f"{month:02d}-{day:02d}",
                    "release_date": pd.Timestamp(calendar_year, month, day),
                    "agg_level_desc": "NATIONAL",
                    "state_name": "US TOTAL",
                    "state_alpha": "US",
                    "unit_desc": UNIT,
                    "value": round(base * fraction),
                    "value_status": str(round(base * fraction)),
                    "Value": str(round(base * fraction)),
                    "load_time": "fixture",
                    "is_withheld": False,
                })
    for state, share in (("Texas", 0.46), ("Georgia", 0.12), ("Mississippi", 0.09), ("Arkansas", 0.08)):
        for crop_year in (2024, 2025):
            month, day = (8, 1) if crop_year == 2024 else (11, 15)
            calendar_year = crop_year if month >= 8 else crop_year + 1
            rows.append({
                "series_name": "All cotton", "year": crop_year,
                "reference_period_desc": f"{month:02d}-{day:02d}",
                "release_date": pd.Timestamp(calendar_year, month, day),
                "agg_level_desc": "STATE", "state_name": state,
                "state_alpha": {"Texas": "TX", "Georgia": "GA", "Mississippi": "MS", "Arkansas": "AR"}[state],
                "unit_desc": UNIT, "value": 1000000 * share,
                "value_status": str(round(1000000 * share)), "Value": str(round(1000000 * share)),
                "load_time": "fixture", "is_withheld": False,
            })
    return align_to_crop_year(pd.DataFrame(rows))


def release_period_index(reference_period: str) -> int:
    period = str(reference_period).upper().strip()
    try:
        return GINNING_RELEASE_PERIOD_ORDER.index(period) + 1
    except ValueError:
        return 100
