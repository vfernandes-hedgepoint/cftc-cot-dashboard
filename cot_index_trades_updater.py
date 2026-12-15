from __future__ import annotations

from pathlib import Path
import re
import csv
import io

import pandas as pd
import requests
from bs4 import BeautifulSoup


HTML_URL = "https://www.cftc.gov/dea/options/deaviewcit.htm"
DATA_FILENAME = "cot_index_trades.parquet"
MARKET_NAMES = {
    "Corn": "CORN - CHICAGO BOARD OF TRADE",
    "Cotton": "COTTON NO. 2 - ICE FUTURES U.S.",
    "Soybeans": "SOYBEANS - CHICAGO BOARD OF TRADE",
    "SBM": "SOYBEAN MEAL - CHICAGO BOARD OF TRADE",
    "SBO": "SOYBEAN OIL - CHICAGO BOARD OF TRADE",
}
CSV_URL = "https://www.cftc.gov/dea/newcot/deacit.txt"

CFTC_CODE_BY_COMMODITY = {
    "Corn": "002602",
    "Cotton": "033661",
    "Soybeans": "005602",
    "SBM": "026603",
    "SBO": "007601",
}


def _clean_int(value: object) -> int | None:
    if value is None:
        return None
    text = str(value).replace(",", "").strip()
    if text in {"", "-", "--", "(D)", "(Z)", "NA", "N/A"}:
        return None
    try:
        return int(text)
    except ValueError:
        return None


def _numbers_from_line(line: str) -> list[int]:
    numbers: list[int] = []
    for token in re.findall(r"-?[0-9][0-9,]*", line):
        cleaned = _clean_int(token)
        if cleaned is not None:
            numbers.append(cleaned)
    return numbers


def parse_index_trades_html(html: str, market_name: str = MARKET_NAMES["Cotton"]) -> pd.DataFrame:
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text("\n", strip=True)

    market_index = text.find(market_name)
    if market_index < 0:
        raise ValueError(f"Market section not found: {market_name}")

    report_match = re.search(
        r"Positions as of ([A-Z][a-z]+) (\d{1,2},? \d{4}|\d{1,2}, \d{4})",
        text[max(0, market_index - 2500):market_index + 500],
    )
    if report_match:
        report_text = f"{report_match.group(1)} {report_match.group(2).replace(', ', ' ')}"
    else:
        report_match = re.search(
            r"Positions as of ([A-Z][a-z]+) (\d{1,2}, \d{4})",
            text,
        )
        report_text = f"{report_match.group(1)} {report_match.group(2)}" if report_match else ""

    report_date = pd.to_datetime(report_text, format="%B %d %Y", errors="coerce") if report_text else pd.NaT
    if pd.isna(report_date):
        report_match = re.search(r"Positions as of ([A-Za-z]+)\s+(\d{1,2}),\s+(\d{4})", text[market_index:market_index + 2000])
        if report_match:
            report_date = pd.to_datetime(
                f"{report_match.group(1)} {report_match.group(2)} {report_match.group(3)}",
                format="%B %d %Y",
                errors="coerce",
            )

    section = text[market_index:market_index + 6000]
    open_interest_match = re.search(r"Open Interest is\s+([0-9][0-9,]*)", section)
    open_interest = _clean_int(open_interest_match.group(1)) if open_interest_match else None

    position_match = re.search(r"Positions\s*:?\s*:?\s*([:\-\s0-9,]+)", section)
    position_values: list[int] = []
    if position_match:
        position_values = _numbers_from_line(position_match.group(1))

    if len(position_values) < 11:
        lines = section.splitlines()
        positions_index = next((i for i, line in enumerate(lines) if "Positions" in line and "Open Interest" not in line), None)
        if positions_index is not None:
            for line in lines[positions_index + 1:positions_index + 8]:
                values = _numbers_from_line(line)
                if len(values) >= 11:
                    position_values = values[:11]
                    break

    if len(position_values) < 11:
        raise ValueError(f"Could not parse Index Traders positions for {market_name}; found {len(position_values)} numeric values")

    index_long = position_values[5]
    index_short = position_values[6]

    changes_match = re.search(r"Changes from:\s*([A-Z][a-z]+)\s+(\d{1,2},? \d{4})[^\n]*", section)
    changes_values: list[int] = []
    changes_index = section.find("Changes from:")
    if changes_index >= 0:
        for line in section[changes_index:changes_index + 1500].splitlines():
            values = _numbers_from_line(line)
            if len(values) >= 11:
                changes_values = values[:11]
                break

    index_long_change = changes_values[5] if len(changes_values) >= 11 else None
    index_short_change = changes_values[6] if len(changes_values) >= 11 else None

    percent_values: list[float] = []
    percent_index = section.find("Percent of Open Interest")
    if percent_index >= 0:
        for line in section[percent_index:percent_index + 1500].splitlines():
            values = re.findall(r"\d+(?:\.\d+)?", line)
            if len(values) >= 11:
                percent_values = [float(value) for value in values[:11]]
                break

    index_long_pct = percent_values[5] if len(percent_values) >= 11 else None
    index_short_pct = percent_values[6] if len(percent_values) >= 11 else None

    return pd.DataFrame([{
        "commodity": "Cotton",
        "market_name": market_name,
        "report_date": report_date,
        "open_interest": open_interest,
        "index_long": index_long,
        "index_short": index_short,
        "index_net": index_long - index_short,
        "index_long_change": index_long_change,
        "index_short_change": index_short_change,
        "index_long_pct_oi": index_long_pct,
        "index_short_pct_oi": index_short_pct,
    }])


def fetch_index_trades_html(timeout: int = 60) -> str:
    response = requests.get(HTML_URL, timeout=timeout)
    response.raise_for_status()
    return response.text


def fetch_index_trades_csv(timeout: int = 60) -> str:
    response = requests.get(CSV_URL, timeout=timeout)
    response.raise_for_status()
    return response.text


def parse_index_trades_csv(csv_text: str, commodity: str | None = None) -> pd.DataFrame:
    target_codes = (
        {CFTC_CODE_BY_COMMODITY[commodity]}
        if commodity is not None
        else set(CFTC_CODE_BY_COMMODITY.values())
    )

    snapshots = []
    for row in csv.reader(io.StringIO(csv_text)):
        if len(row) < 43:
            continue

        cftc_code = str(row[3]).strip()
        if cftc_code not in target_codes:
            continue

        matched_commodity = next(
            (name for name, code in CFTC_CODE_BY_COMMODITY.items() if code == cftc_code),
            None,
        )
        if matched_commodity is None:
            continue

        report_date = pd.to_datetime(str(row[2]).strip(), format="%Y-%m-%d", errors="coerce")
        open_interest = _clean_int(row[7])
        index_long = _clean_int(row[17])
        index_short = _clean_int(row[18])
        index_long_change = _clean_int(row[29])
        index_short_change = _clean_int(row[30])
        index_long_pct = pd.to_numeric(str(row[41]).strip(), errors="coerce")
        index_short_pct = pd.to_numeric(str(row[42]).strip(), errors="coerce")

        if pd.isna(report_date) or index_long is None or index_short is None:
            raise ValueError(f"Incomplete Index Traders CSV row for {matched_commodity}")

        snapshots.append({
            "commodity": matched_commodity,
            "market_name": str(row[0]).strip(),
            "report_date": report_date,
            "open_interest": open_interest,
            "index_long": index_long,
            "index_short": index_short,
            "index_net": index_long - index_short,
            "index_long_change": index_long_change,
            "index_short_change": index_short_change,
            "index_long_pct_oi": None if pd.isna(index_long_pct) else float(index_long_pct),
            "index_short_pct_oi": None if pd.isna(index_short_pct) else float(index_short_pct),
        })

    if not snapshots:
        target = commodity if commodity is not None else "supported commodities"
        raise ValueError(f"No Index Traders CSV rows found for {target}")

    return pd.DataFrame(snapshots)


def load_index_trades(path: str | Path) -> pd.DataFrame:
    path = Path(path)
    if not path.exists():
        return pd.DataFrame()
    df = pd.read_parquet(path)
    df["report_date"] = pd.to_datetime(df["report_date"], errors="coerce")
    return df.sort_values("report_date")


def refresh_index_trades(data_dir: str | Path = ".", force: bool = False) -> dict:
    del force
    data_dir = Path(data_dir)
    path = data_dir / DATA_FILENAME

    snapshots = []
    errors = []
    source = "csv"

    try:
        csv_text = fetch_index_trades_csv()
        csv_snapshot = parse_index_trades_csv(csv_text)
        csv_by_commodity = {
            commodity: df.reset_index(drop=True)
            for commodity, df in csv_snapshot.groupby("commodity", sort=False)
        }
    except Exception as exc:
        csv_by_commodity = {}
        errors.append(f"CSV: {exc}")

    for commodity, market_name in MARKET_NAMES.items():
        snapshot = csv_by_commodity.get(commodity)
        if snapshot is not None:
            snapshots.append(snapshot)
            continue

        try:
            html = fetch_index_trades_html()
            snapshot = parse_index_trades_html(html, market_name)
            snapshot["commodity"] = commodity
            snapshots.append(snapshot)
        except Exception as exc:
            errors.append(f"{commodity}: {exc}")

    if snapshots:
        parsed_commodities = {
            str(row["commodity"])
            for frame in snapshots
            for _, row in frame.iterrows()
        }
        source = "csv+html_fallback" if len(parsed_commodities) < len(MARKET_NAMES) or errors else "csv"

    snapshot = pd.concat(snapshots, ignore_index=True) if snapshots else pd.DataFrame()
    if snapshot.empty:
        return {
            "did_update": False,
            "reason": "empty_response",
            "path": str(path),
            "errors": errors,
        }

    existing = load_index_trades(path)
    combined = pd.concat([existing, snapshot], ignore_index=True)
    combined["report_date"] = pd.to_datetime(combined["report_date"], errors="coerce")
    combined = combined.dropna(subset=["report_date"])
    combined = combined.drop_duplicates(subset=["commodity", "report_date"], keep="last")
    combined = combined.sort_values(["commodity", "report_date"])

    before = existing.sort_values(["commodity", "report_date"])
    changed = before.empty or not combined.equals(before)
    if changed:
        combined.to_parquet(path, index=False)

    return {
        "did_update": changed,
        "reason": None,
        "path": str(path),
        "latest_report_date": combined["report_date"].max() if not combined.empty else None,
        "rows": len(combined),
        "source": source,
        "errors": errors,
    }
