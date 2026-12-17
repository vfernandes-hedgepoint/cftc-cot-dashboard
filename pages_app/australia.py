"""Australian cotton monitor page, designed to host future sections."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from australia.common import (
    EXPORTS_PATH,
    OBSERVATION_COLUMNS,
    SOURCE_HEALTH_PATH,
    marketing_month,
    marketing_year,
)

ROOT_DIR = Path(__file__).resolve().parents[1]


@st.cache_data(show_spinner=False)
def _load_exports_cached(path_str: str, modified_time_ns: int | None, file_size: int | None) -> pd.DataFrame:
    del modified_time_ns, file_size
    path = Path(path_str)
    if not path.exists():
        return pd.DataFrame(columns=OBSERVATION_COLUMNS)
    frame = pd.read_parquet(path)
    frame["date"] = pd.to_datetime(frame["date"], errors="coerce")
    frame["published_at"] = pd.to_datetime(frame["published_at"], errors="coerce", utc=True)
    frame["ingested_at"] = pd.to_datetime(frame["ingested_at"], errors="coerce", utc=True)
    frame["value"] = pd.to_numeric(frame["value"], errors="coerce")
    if not frame.empty:
        frame = frame.sort_values(["published_at", "ingested_at"])
        frame = frame.drop_duplicates(["date", "series", "region", "source"], keep="last")
    return frame


def _load_exports() -> pd.DataFrame:
    stat = EXPORTS_PATH.stat() if EXPORTS_PATH.exists() else None
    return _load_exports_cached(
        str(EXPORTS_PATH),
        stat.st_mtime_ns if stat else None,
        stat.st_size if stat else None,
    )


@st.cache_data(show_spinner=False)
def _load_source_health_cached(path_str: str, modified_time_ns: int | None, file_size: int | None) -> pd.DataFrame:
    del modified_time_ns, file_size
    path = Path(path_str)
    if not path.exists():
        return pd.DataFrame()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return pd.DataFrame()
    return pd.DataFrame([{"source": source, **details} for source, details in data.items()])


def _load_source_health() -> pd.DataFrame:
    stat = SOURCE_HEALTH_PATH.stat() if SOURCE_HEALTH_PATH.exists() else None
    return _load_source_health_cached(
        str(SOURCE_HEALTH_PATH),
        stat.st_mtime_ns if stat else None,
        stat.st_size if stat else None,
    )


def _render_monthly_exports(exports: pd.DataFrame) -> None:
    st.subheader("Monthly raw cotton exports")
    monthly = (
        exports[exports["series"] == "exports_volume_t"]
        .groupby("date", as_index=False)["value"]
        .sum()
        .sort_values("date")
    )
    if monthly.empty:
        st.info("No monthly export volume observations are available yet.")
        return
    figure = px.bar(
        monthly,
        x="date",
        y="value",
        title="Australian raw cotton exports (HS 5201)",
        labels={"date": "", "value": "Tonnes"},
    )
    figure.update_traces(marker_color="#d97706", hovertemplate="%{x|%b %Y}<br>%{y:,.0f} tonnes<extra></extra>")
    figure.update_layout(
        height=420,
        paper_bgcolor="#f4f2ed",
        plot_bgcolor="#f8f7f4",
        margin=dict(l=8, r=8, t=56, b=8),
        xaxis=dict(showgrid=False),
        yaxis=dict(tickformat=",", gridcolor="#d9d9d9"),
    )
    st.plotly_chart(figure)


def _render_marketing_year_exports(exports: pd.DataFrame) -> None:
    st.subheader("Cumulative exports by marketing year")
    monthly = exports[exports["series"] == "exports_volume_t"].copy()
    if monthly.empty:
        st.info("No monthly export volume observations are available yet.")
        return
    monthly["marketing_year"] = monthly["date"].map(marketing_year)
    monthly["marketing_month"] = monthly["date"].map(marketing_month)
    monthly = (
        monthly.groupby(["marketing_year", "marketing_month"], as_index=False)["value"]
        .sum()
        .sort_values(["marketing_year", "marketing_month"])
    )
    monthly["cumulative_tonnes"] = monthly.groupby("marketing_year")["value"].cumsum()
    latest_year = int(monthly["marketing_year"].max())
    monthly = monthly[monthly["marketing_year"] >= latest_year - 4].copy()
    labels = {index: label for index, label in enumerate(
        ["Aug", "Sep", "Oct", "Nov", "Dec", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul"],
        start=1,
    )}
    monthly["month"] = monthly["marketing_month"].map(labels)
    monthly["marketing_year_label"] = monthly["marketing_year"].map(
        lambda year: f"{year}/{str(year + 1)[-2:]}"
    )
    figure = px.line(
        monthly,
        x="month",
        y="cumulative_tonnes",
        color="marketing_year_label",
        markers=True,
        title="Australian cotton exports by marketing year (Aug–Jul)",
        labels={"month": "", "cumulative_tonnes": "Cumulative tonnes", "marketing_year_label": "Marketing year"},
        category_orders={"month": list(labels.values())},
    )
    figure.update_layout(
        height=420,
        paper_bgcolor="#f4f2ed",
        plot_bgcolor="#f8f7f4",
        margin=dict(l=8, r=8, t=56, b=8),
        legend_title="",
        yaxis=dict(tickformat=",", gridcolor="#d9d9d9"),
        xaxis=dict(showgrid=False),
    )
    st.plotly_chart(figure)


def _render_top_destinations(exports: pd.DataFrame) -> None:
    st.subheader("Top destinations")
    latest_date = exports.loc[exports["series"] == "exports_volume_t", "date"].max()
    if pd.isna(latest_date):
        st.info("No destination-level export observations are available yet.")
        return
    latest = exports[exports["date"] == latest_date]
    volume = latest[latest["series"] == "exports_volume_t"].groupby("region")["value"].sum()
    value = latest[latest["series"] == "exports_value_usd"].groupby("region")["value"].sum()
    table = pd.concat([volume.rename("Volume (tonnes)"), value.rename("Value (USD)")], axis=1).fillna(0)
    table = table.sort_values("Volume (tonnes)", ascending=False).head(10).reset_index(names="Destination")
    st.caption(f"Latest available month: {latest_date:%B %Y}")
    st.dataframe(table, hide_index=True)


def _render_source_health() -> None:
    st.subheader("Source health")
    health = _load_source_health()
    if health.empty:
        st.info("No source-health records yet. Run the Australia export connector to initialize health tracking.")
        return
    now = pd.Timestamp.now(tz="UTC")
    if "expected_update_frequency_days" in health:
        last_success = pd.to_datetime(health.get("last_success_utc"), errors="coerce", utc=True)
        cadence = pd.to_numeric(health["expected_update_frequency_days"], errors="coerce").fillna(7)
        stale = last_success.notna() & ((now - last_success) > pd.to_timedelta(cadence, unit="D"))
        if stale.any():
            st.warning("One or more sources have not succeeded within their expected update frequency.")
        health.loc[stale, "status"] = "stale"
    display_columns = [
        column for column in ("source", "status", "last_success_utc", "latest_data_date", "rows_added")
        if column in health.columns
    ]
    st.dataframe(health[display_columns], hide_index=True)


def _render_exports_section() -> None:
    st.header("Exports")
    exports = _load_exports()
    if exports.empty:
        st.info("No local Australian cotton export data is available yet. The scheduled UN Comtrade connector will populate this section.")
        _render_source_health()
        return
    exports = exports.copy()
    exports = exports[exports["series"].isin(["exports_volume_t", "exports_value_usd"])]
    exports = exports.dropna(subset=["date", "value", "region"])
    _render_monthly_exports(exports)
    _render_marketing_year_exports(exports)
    _render_top_destinations(exports)
    _render_source_health()


def render_australia() -> None:
    """Render Australia's monitor; future sections can be added independently."""
    st.header("Australia")
    _render_exports_section()
