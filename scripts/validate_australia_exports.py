"""Refresh and validate the Australia exports dataset before workflow commit."""

from __future__ import annotations

import argparse
import math
import os
import sys
from pathlib import Path
from typing import Any

import pandas as pd

# Support `python scripts/validate_australia_exports.py` from the repository root.
ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from australia.common import (  # noqa: E402
    EXPORTS_PATH,
    OBSERVATION_COLUMNS,
    OBSERVATION_KEY,
    SOURCE_HEALTH_PATH,
    validate_observations,
)
from australia.exports_comtrade import refresh_australia_cotton_exports  # noqa: E402


def validate_export_frames(
    current: pd.DataFrame,
    previous: pd.DataFrame | None = None,
    *,
    require_previous_rows: bool = True,
) -> None:
    """Raise ValueError when current exports are empty, invalid, duplicated, or truncated."""
    if current.empty:
        raise ValueError("Refusing to commit an empty Australia export dataset.")

    missing_columns = sorted(set(OBSERVATION_COLUMNS) - set(current.columns))
    if missing_columns:
        raise ValueError(
            "Refusing to commit invalid export rows; missing columns: "
            + ", ".join(missing_columns)
        )

    required_non_null = [column for column in OBSERVATION_COLUMNS if column != "published_at"]
    if current[required_non_null].isna().any().any():
        raise ValueError("Refusing to commit invalid export rows with null required fields.")

    values = pd.to_numeric(current["value"], errors="coerce")
    if values.isna().any() or not values.map(lambda value: math.isfinite(float(value))).all():
        raise ValueError("Refusing to commit invalid non-numeric or non-finite export values.")
    if (values < 0).any():
        raise ValueError("Refusing to commit negative Australia export values.")

    dates = pd.to_datetime(current["date"], errors="coerce")
    if dates.isna().any():
        raise ValueError("Refusing to commit invalid export dates.")

    if current[OBSERVATION_KEY].duplicated().any():
        raise ValueError("Refusing to commit duplicate Australia export keys.")
    validate_observations(current)

    if previous is not None and not previous.empty and require_previous_rows:
        previous_missing_columns = sorted(set(OBSERVATION_KEY) - set(previous.columns))
        if previous_missing_columns:
            raise ValueError("Previously saved exports are missing key columns.")
        old_keys = pd.MultiIndex.from_frame(previous[OBSERVATION_KEY])
        new_keys = pd.MultiIndex.from_frame(current[OBSERVATION_KEY])
        if not old_keys.isin(new_keys).all():
            raise ValueError("Refusing to commit export data missing previously saved observations.")


def validate_current_files(
    *,
    exports_path: Path = EXPORTS_PATH,
    health_path: Path = SOURCE_HEALTH_PATH,
    previous: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Load persisted exports, validate them, and require corresponding source health."""
    exports_path = Path(exports_path)
    health_path = Path(health_path)
    if not exports_path.exists():
        raise ValueError("Refusing to commit: Australia export parquet is missing.")
    current = pd.read_parquet(exports_path)
    validate_export_frames(current, previous)
    if not health_path.exists():
        raise ValueError("Refusing to commit without Australia source-health status.")
    return current


def validate_and_refresh(
    *,
    exports_path: Path = EXPORTS_PATH,
    health_path: Path = SOURCE_HEALTH_PATH,
    summary_path: str | None = None,
) -> dict[str, Any]:
    """Run connector, enforce workflow guards, and append a concise step summary."""
    exports_path = Path(exports_path)
    previous = pd.read_parquet(exports_path) if exports_path.exists() else pd.DataFrame()
    result = refresh_australia_cotton_exports()
    if result.get("status") != "ok":
        raise RuntimeError("Australia export connector failed; refusing to commit.")

    current = validate_current_files(
        exports_path=exports_path,
        health_path=health_path,
        previous=previous,
    )
    latest = pd.to_datetime(current["date"]).max()
    message = (
        f"Australia exports validated: {len(current)} observations through "
        f"{latest:%Y-%m-%d}; refresh status {result['status']}."
    )
    print(message)
    step_summary = summary_path or os.environ.get("GITHUB_STEP_SUMMARY")
    if step_summary:
        with open(step_summary, "a", encoding="utf-8") as summary:
            summary.write(message + "\n")
    return {"result": result, "current": current, "message": message}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exports-path", type=Path, default=EXPORTS_PATH)
    parser.add_argument("--health-path", type=Path, default=SOURCE_HEALTH_PATH)
    parser.add_argument("--summary-path", type=str, default=None)
    parser.add_argument(
        "--validate-only",
        action="store_true",
        help="Validate already stored parquet and health files without making network requests.",
    )
    args = parser.parse_args(argv)
    if args.validate_only:
        current = validate_current_files(exports_path=args.exports_path, health_path=args.health_path)
        latest = pd.to_datetime(current["date"]).max()
        print(f"Australia exports validated offline: {len(current)} observations through {latest:%Y-%m-%d}.")
        return 0
    validate_and_refresh(
        exports_path=args.exports_path,
        health_path=args.health_path,
        summary_path=args.summary_path,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
