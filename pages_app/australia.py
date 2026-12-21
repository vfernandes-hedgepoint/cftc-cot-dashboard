"""Australian cotton monitor page, designed to host future sections."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from australia.common import (
    EXPORTS_PATH,
    OBSERVATION_COLUMNS,
    SOURCE_HEALTH_PATH,
    marketing_month,
    marketing_year,
)

ROOT_DIR = Path(__file__).resolve().parents[1]
PARTNER_REFERENCE_PATH = ROOT_DIR / "data" / "reference" / "australia_comtrade_partner_areas.json"
WEATHER_PATH = ROOT_DIR / "data" / "processed" / "australia_weather_observed.parquet"
FORECAST_PATH = ROOT_DIR / "data" / "processed" / "australia_rainfall_forecast.parquet"
FOOTPRINT_PATH = ROOT_DIR / "data" / "processed" / "australia_cotton_footprint.geojson"
OBSERVED_7_PATH = ROOT_DIR / "data" / "processed" / "australia_rainfall_observed_7d_preview.parquet"
OBSERVED_15_PATH = ROOT_DIR / "data" / "processed" / "australia_rainfall_observed_15d_preview.parquet"
FORECAST_PREVIEW_PATH = ROOT_DIR / "data" / "processed" / "australia_rainfall_forecast_preview.parquet"
FORECAST_DATA_PATH = ROOT_DIR / "data" / "processed" / "australia_rainfall_forecast.parquet"
MAP_METADATA_PATH = ROOT_DIR / "data" / "processed" / "australia_map_previews_metadata.json"
WATER_PATH = ROOT_DIR / "data" / "processed" / "australia_water_storage.parquet"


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


@st.cache_data(show_spinner=False)
def _load_partner_reference_cached(path_str: str, modified_time_ns: int | None, file_size: int | None) -> dict[str, str]:
    del modified_time_ns, file_size
    path = Path(path_str)
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        return {str(code): str(name) for code, name in payload.get("partner_areas", {}).items()}
    except (OSError, json.JSONDecodeError, AttributeError):
        return {}


def _load_partner_reference() -> dict[str, str]:
    stat = PARTNER_REFERENCE_PATH.stat() if PARTNER_REFERENCE_PATH.exists() else None
    return _load_partner_reference_cached(
        str(PARTNER_REFERENCE_PATH),
        stat.st_mtime_ns if stat else None,
        stat.st_size if stat else None,
    )


def _destination_label(region: object, reference: dict[str, str]) -> str:
    label = str(region)
    match = re.fullmatch(r"UN partner (\d+)", label)
    if match:
        return reference.get(match.group(1), label)
    # Normalize old parquet labels to the spellings in the verified Comtrade list.
    aliases = {
        "South Korea": "Rep. of Korea",
        "Vietnam": "Viet Nam",
        "T\ufffd\u0072kiye": "Türkiye",
    }
    return aliases.get(label, label)


def _first_complete_calendar_year(monthly: pd.DataFrame) -> int | None:
    """Return the earliest year with a source observation in all 12 months."""
    if monthly.empty:
        return None
    dates = pd.to_datetime(monthly["date"], errors="coerce").dropna()
    observed_months = set(dates.dt.to_period("M"))
    for year in sorted(dates.dt.year.unique()):
        required = {pd.Period(f"{int(year)}-{month:02d}", freq="M") for month in range(1, 13)}
        if required.issubset(observed_months):
            return int(year)
    return None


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
    monthly["date"] = pd.to_datetime(monthly["date"], errors="coerce")
    source_start_date = monthly["date"].min()
    first_complete_year = _first_complete_calendar_year(monthly)
    if first_complete_year is not None:
        monthly = monthly[monthly["date"] >= pd.Timestamp(int(first_complete_year), 1, 1)]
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
    if first_complete_year is None:
        st.caption("No complete January–December source year is available yet; the chart shows all recorded months.")
    elif source_start_date < pd.Timestamp(int(first_complete_year), 1, 1):
        st.caption(f"Chart starts at the first complete calendar year ({first_complete_year}); earlier source coverage is partial.")
    else:
        st.caption(
            f"Monthly source observations cover every month from {first_complete_year}; the chart starts at that first complete year. "
            "All 2010 months are present; near-zero early bars are recorded values, not missing months (some 2010 months show 8–27 tonnes alongside USD values in the tens of millions). "
            "These source values are shown as reported, not treated as missing."
        )
    st.caption("The most recent months may be revised upward as Comtrade updates its reported data.")


def _marketing_year_comparison(monthly: pd.DataFrame) -> dict[str, object] | None:
    """Compare current cumulative marketing-year volume at the latest observed point."""
    if monthly.empty:
        return None
    data = monthly.copy()
    data["date"] = pd.to_datetime(data["date"], errors="coerce")
    data = data.dropna(subset=["date", "value"])
    if data.empty:
        return None
    data["marketing_year"] = data["date"].map(marketing_year)
    data["marketing_month"] = data["date"].map(marketing_month)
    latest = data["date"].max()
    current_year = marketing_year(latest)
    through_month = marketing_month(latest)
    totals = data[data["marketing_month"] <= through_month].groupby("marketing_year")["value"].sum()
    current_total = float(totals.get(current_year, 0.0))
    previous_total = totals.get(current_year - 1)
    five_year_totals = [totals.get(year) for year in range(current_year - 5, current_year)]
    complete_five_years = [float(value) for value in five_year_totals if value is not None and pd.notna(value)]
    average = sum(complete_five_years) / len(complete_five_years) if complete_five_years else None

    def percent_change(baseline: object) -> float | None:
        if baseline is None or pd.isna(baseline) or float(baseline) == 0:
            return None
        return (current_total / float(baseline) - 1) * 100

    return {
        "marketing_year": current_year,
        "through_month": through_month,
        "current_tonnes": current_total,
        "prior_tonnes": float(previous_total) if previous_total is not None and pd.notna(previous_total) else None,
        "prior_change_pct": percent_change(previous_total),
        "five_year_count": len(complete_five_years),
        "five_year_average_tonnes": average,
        "five_year_change_pct": percent_change(average),
    }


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
    latest_year_monthly = (
        exports[exports["series"] == "exports_volume_t"]
        .groupby("date", as_index=False)["value"]
        .sum()
    )
    comparison = _marketing_year_comparison(latest_year_monthly)
    if comparison is not None:
        month_name = labels[int(comparison["through_month"])]
        prior_change = comparison["prior_change_pct"]
        average_change = comparison["five_year_change_pct"]
        prior_text = (
            f"{float(comparison['prior_tonnes']):,.0f} tonnes ({prior_change:+.1f}%)"
            if prior_change is not None
            else "unavailable"
        )
        avg_text = (
            f"{float(comparison['five_year_average_tonnes']):,.0f} tonnes ({average_change:+.1f}%)"
            if average_change is not None
            else "unavailable"
        )
        avg_count = int(comparison["five_year_count"])
        st.caption(
            f"Marketing year {comparison['marketing_year']}/{str(int(comparison['marketing_year']) + 1)[-2:]} through {month_name}: "
            f"{comparison['current_tonnes']:,.0f} tonnes vs {prior_text} at the same point last year, and "
            f"{avg_text} vs the {avg_count}-year average."
        )


def _render_top_destinations(exports: pd.DataFrame) -> None:
    st.subheader("Top destinations")
    latest_date = exports.loc[exports["series"] == "exports_volume_t", "date"].max()
    if pd.isna(latest_date):
        st.info("No destination-level export observations are available yet.")
        return
    latest = exports[exports["date"] == latest_date].copy()
    reference = _load_partner_reference()
    latest["region"] = latest["region"].map(lambda value: _destination_label(value, reference))
    table = _build_destination_table(latest)
    if table.empty:
        st.info("No destination-level export observations are available for the latest month.")
        return
    st.caption(f"Latest available month: {latest_date:%B %Y}")
    st.dataframe(
        table.style.format(
            {
                "Volume (tonnes)": "{:,.0f}",
                "Value (USD)": "{:,.0f}",
                "Share of total": "{:.1%}",
            }
        ),
        hide_index=True,
    )
    st.caption("Destination names use Comtrade's partner-area reference; “Other Asia, nes” is Comtrade's name for partner code 490.")


def _build_destination_table(latest: pd.DataFrame) -> pd.DataFrame:
    """Build latest-month destination metrics; share denominator includes all destinations."""
    volume = latest[latest["series"] == "exports_volume_t"].groupby("region")["value"].sum()
    value = latest[latest["series"] == "exports_value_usd"].groupby("region")["value"].sum()
    table = pd.concat([volume.rename("Volume (tonnes)"), value.rename("Value (USD)")], axis=1).fillna(0)
    if table.empty:
        return pd.DataFrame(columns=["Destination", "Volume (tonnes)", "Value (USD)", "Share of total"])
    total_volume = float(volume.sum())
    table["Share of total"] = table["Volume (tonnes)"].div(total_volume) if total_volume else 0.0
    return table.sort_values("Volume (tonnes)", ascending=False).head(10).reset_index(names="Destination")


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


@st.cache_data(show_spinner=False)
def _load_weather_cached(path_str: str, modified_time_ns: int | None, file_size: int | None) -> pd.DataFrame:
    del modified_time_ns, file_size
    path = Path(path_str)
    return pd.read_parquet(path) if path.exists() else pd.DataFrame(columns=OBSERVATION_COLUMNS)


def _load_weather() -> pd.DataFrame:
    stat = WEATHER_PATH.stat() if WEATHER_PATH.exists() else None
    return _load_weather_cached(str(WEATHER_PATH), stat.st_mtime_ns if stat else None, stat.st_size if stat else None)


@st.cache_data(show_spinner=False)
def _load_preview_cached(path_str: str, modified_time_ns: int | None, file_size: int | None) -> pd.DataFrame:
    del modified_time_ns, file_size
    path = Path(path_str)
    return pd.read_parquet(path) if path.exists() else pd.DataFrame()


def _load_preview(path: Path) -> pd.DataFrame:
    stat = path.stat() if path.exists() else None
    return _load_preview_cached(str(path), stat.st_mtime_ns if stat else None, stat.st_size if stat else None)


def _footprint_rings(feature: dict) -> list[list[list[float]]]:
    geometry = feature.get("geometry") or {}
    geometry_type = geometry.get("type")
    coordinates = geometry.get("coordinates") or []
    if geometry_type == "Polygon":
        return [polygon for polygon in coordinates if polygon]
    if geometry_type == "MultiPolygon":
        rings = []
        for polygon in coordinates:
            if polygon:
                rings.append(polygon[0])
        return rings
    return []


def _render_map_section() -> None:
    st.subheader("Map")
    footprint = _load_footprint()
    features = footprint.get("features", []) if isinstance(footprint, dict) else []
    real_features = [
        feature for feature in features
        if (feature.get("properties") or {}).get("status") == "real_abares_clum"
    ]
    if not real_features:
        st.info("No real Australian cotton footprint polygons are available. Rebuild the footprint before viewing this map.")
        return

    mode = st.segmented_control(
        "Rainfall layer",
        ["Off", "Last 7 days", "Last 15 days", "Next 7 days forecast"],
        default="Off",
        key="australia_map_rainfall_layer",
    )
    preview = pd.DataFrame()
    date_label = "No data date"
    map_metadata = _load_map_metadata()
    if mode == "Last 7 days":
        preview = _load_preview(OBSERVED_7_PATH)
        end_date = map_metadata.get("end_date")
        date_label = f"Observed through {end_date}" if end_date else "Observed 7-day window"
    elif mode == "Last 15 days":
        preview = _load_preview(OBSERVED_15_PATH)
        end_date = map_metadata.get("end_date")
        date_label = f"Observed through {end_date}" if end_date else "Observed 15-day window"
    elif mode == "Next 7 days forecast":
        preview = _load_preview(FORECAST_PREVIEW_PATH)
        forecast = _load_preview(FORECAST_DATA_PATH)
        if not forecast.empty and "date" in forecast:
            forecast_date = pd.to_datetime(forecast["date"], errors="coerce").max()
            date_label = f"Forecast valid through {forecast_date.strftime('%Y-%m-%d')}" if pd.notna(forecast_date) else "ECMWF 7-day forecast"
        else:
            date_label = "ECMWF 7-day forecast"

    fig = go.Figure()
    shown_in_legend = set()
    for feature in real_features:
        properties = feature.get("properties") or {}
        name = str(properties.get("valley", "Cotton region"))
        area_ha = float(properties.get("area_ha", 0.0) or 0.0)
        polygon_count = int(properties.get("polygons", 0) or 0)
        hover = f"{name}<br>{area_ha:,.0f} ha<br>{polygon_count:,} polygons"
        for ring in _footprint_rings(feature):
            lon = [float(point[0]) for point in ring]
            lat = [float(point[1]) for point in ring]
            fig.add_trace(go.Scattergeo(
                lon=lon,
                lat=lat,
                mode="lines",
                fill="toself",
                fillcolor="rgba(217,119,6,0.12)",
                line=dict(color="#7a3e1d", width=1.0),
                name=name,
                showlegend=name not in shown_in_legend,
                text=hover,
                hovertemplate="%{text}<extra></extra>",
            ))
            shown_in_legend.add(name)

    if not preview.empty:
        value_column = "rainfall_mm"
        if value_column not in preview:
            value_column = "value" if "value" in preview else None
        if value_column:
            custom = preview.get("valley", preview.get("region", pd.Series(preview.index.astype(str), index=preview.index))).tolist()
            fig.add_trace(go.Scattergeo(
                lon=preview["longitude"].tolist(),
                lat=preview["latitude"].tolist(),
                text=[f"{label}: {float(value):.1f} mm" for label, value in zip(custom, preview[value_column].tolist())],
                mode="markers",
                marker=dict(size=9, color=preview[value_column].tolist(), colorscale="Blues", cmin=0, colorbar=dict(title="mm")),
                name="Rainfall",
                hovertemplate="%{text}<extra></extra>",
            ))

    fig.update_layout(
        height=520,
        paper_bgcolor="#f4f2ed",
        plot_bgcolor="#f8f7f4",
        margin=dict(l=8, r=8, t=36, b=8),
        geo=dict(scope="world", center=dict(lat=-28, lon=148), projection_scale=6.5, showcountries=True, showland=True, landcolor="#f8f7f4", bgcolor="#f4f2ed", lataxis=dict(range=[-45, -10]), lonaxis=dict(range=[112, 155])),
    )
    st.plotly_chart(fig, alt="Real Australian cotton footprint by valley, with optional rainfall overlay")
    st.caption(f"{date_label}. Whole-belt weighting uses footprint hectares per valley; this is a cotton land-use reference, not current planted acreage.")


def _crop_year_series(weather: pd.DataFrame, series: str, region: str) -> pd.DataFrame:
    frame = weather[(weather["series"] == series) & (weather["region"] == region)].copy()
    if frame.empty:
        return pd.DataFrame()
    frame["date"] = pd.to_datetime(frame["date"], errors="coerce")
    frame["marketing_year"] = frame["date"].map(marketing_year)
    frame["marketing_month"] = frame["date"].map(marketing_month)
    frame["value"] = pd.to_numeric(frame["value"], errors="coerce")
    return frame.dropna(subset=["date", "value"])


def _render_weather_chart(weather: pd.DataFrame, series: str, title: str, ylabel: str) -> None:
    regions = sorted(weather["region"].dropna().astype(str).unique()) if not weather.empty else []
    default = "Australia cotton belt" if "Australia cotton belt" in regions else (regions[0] if regions else None)
    region = st.selectbox("Weather valley", regions, index=regions.index(default) if default in regions else 0, key=f"australia_weather_{series}") if regions else None
    if region is None:
        st.info("No stored Australia weather observations are available yet.")
        return
    frame = _crop_year_series(weather, series, region)
    if frame.empty:
        st.info(f"No {series} observations are available for {region}.")
        return
    latest_year = int(frame["marketing_year"].max())
    available = frame[frame["marketing_year"] >= latest_year - 10]
    if series == "rainfall_mm":
        monthly = available.groupby(["marketing_year", "marketing_month"], as_index=False)["value"].sum()
        monthly["metric"] = monthly.groupby("marketing_year")["value"].cumsum()
    else:
        monthly = available.groupby(["marketing_year", "marketing_month"], as_index=False)["value"].mean()
        monthly["metric"] = monthly["value"]
    month_labels = ["Aug", "Sep", "Oct", "Nov", "Dec", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul"]
    monthly["month"] = monthly["marketing_month"].map(dict(enumerate(month_labels, start=1)))

    years = sorted(monthly["marketing_year"].dropna().unique())
    comparison_years = [year for year in years if year < latest_year][-10:]
    range_df = monthly[monthly["marketing_year"].isin(comparison_years)].groupby("month", as_index=False)["metric"].agg(["min", "max", "mean"]).reset_index()
    range_df["month_order"] = range_df["month"].map({name: index for index, name in enumerate(month_labels, start=1)})
    range_df = range_df.sort_values("month_order")

    fig = px.line(monthly[monthly["marketing_year"] == latest_year], x="month", y="metric", title=title, category_orders={"month": month_labels}, labels={"month": "", "metric": ylabel})
    fig.update_traces(line=dict(color="#d97706", width=3), name="Current season")
    fig.add_traces([
        go.Scatter(x=range_df["month"], y=range_df["max"], mode="lines", line=dict(width=0), showlegend=False),
        go.Scatter(x=range_df["month"], y=range_df["min"], mode="lines", line=dict(width=0), fill="tonexty", fillcolor="rgba(37,99,235,0.12)", name="10-year range"),
        go.Scatter(x=range_df["month"], y=range_df["mean"], mode="lines", line=dict(color="#2563eb", width=2, dash="dot"), name="10-year average"),
    ])
    prior = monthly[monthly["marketing_year"] == latest_year - 1]
    if not prior.empty:
        fig.add_trace(go.Scatter(x=prior["month"], y=prior["metric"], mode="lines", line=dict(color="#9ca3af", width=1.5, dash="dot"), name="Prior season"))
    fig.update_layout(height=420, paper_bgcolor="#f4f2ed", plot_bgcolor="#f8f7f4", margin=dict(l=8, r=8, t=56, b=8), legend_title="")
    st.plotly_chart(fig)

    current = monthly[monthly["marketing_year"] == latest_year]
    average = range_df["mean"]
    if not current.empty:
        current_value = float(current["metric"].iloc[-1])
        avg_value = float(average.iloc[min(len(average)-1, len(current)-1)]) if len(average) else None
        if avg_value:
            if series == "rainfall_mm":
                summary = f"Current season is {(current_value / avg_value - 1) * 100:+.1f}% vs the 10-year average through the same month."
            else:
                summary = f"Current latest reading is {current_value - avg_value:+.1f} °C vs the 10-year average through the same month."
            st.caption(summary)


def _render_weather_section() -> None:
    st.header("Weather")
    weather = _load_weather()
    if weather.empty:
        st.info("No stored Australia observed-weather data is available yet. Run the weather workflow or connector.")
        return
    weather = weather.copy()
    weather["date"] = pd.to_datetime(weather["date"], errors="coerce")
    weather["value"] = pd.to_numeric(weather["value"], errors="coerce")
    st.subheader("Rainfall")
    _render_weather_chart(weather, "rainfall_mm", "Australian Cotton Belt Cumulative Rainfall", "Cumulative mm")
    st.subheader("Temperature")
    weather_temp = weather[weather["series"].isin(["tmax_c", "tmin_c"])].copy()
    if weather_temp.empty:
        st.info("No stored temperature observations are available.")
    else:
        temp = weather_temp.copy()
        temp["series"] = temp["series"].map({"tmax_c": "tmax_c", "tmin_c": "tmin_c"})
        regions = sorted(temp["region"].dropna().astype(str).unique())
        default = "Australia cotton belt" if "Australia cotton belt" in regions else (regions[0] if regions else None)
        region = st.selectbox("Temperature valley", regions, index=regions.index(default) if default in regions else 0, key="australia_weather_temp_valley") if regions else None
        if region:
            temp = temp[temp["region"] == region].copy()
            temp["date"] = pd.to_datetime(temp["date"], errors="coerce")
            temp["marketing_year"] = temp["date"].map(marketing_year)
            temp["marketing_month"] = temp["date"].map(marketing_month)
            latest_year = int(temp["marketing_year"].max())
            temp = temp[temp["marketing_year"] >= latest_year - 10]
            monthly = temp.groupby(["marketing_year", "marketing_month", "series"], as_index=False)["value"].mean()
            month_labels = ["Aug", "Sep", "Oct", "Nov", "Dec", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul"]
            monthly["month"] = monthly["marketing_month"].map(dict(enumerate(month_labels, start=1)))
            fig = px.line(monthly[monthly["marketing_year"] == latest_year], x="month", y="value", color="series", title="Current-season daily temperature mean", category_orders={"month": month_labels}, labels={"month": "", "value": "°C", "series": "Series"})
            fig.update_layout(height=420, paper_bgcolor="#f4f2ed", plot_bgcolor="#f8f7f4", margin=dict(l=8, r=8, t=56, b=8))
            st.plotly_chart(fig)


def _load_geojson_cached(path_str: str, modified_time_ns: int | None, file_size: int | None) -> dict:
    del modified_time_ns, file_size
    path = Path(path_str)
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        return payload if isinstance(payload, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _load_footprint() -> dict:
    stat = FOOTPRINT_PATH.stat() if FOOTPRINT_PATH.exists() else None
    return _load_geojson_cached(
        str(FOOTPRINT_PATH),
        stat.st_mtime_ns if stat else None,
        stat.st_size if stat else None,
    )


@st.cache_data(show_spinner=False)
def _load_map_metadata_cached(path_str: str, modified_time_ns: int | None, file_size: int | None) -> dict:
    del modified_time_ns, file_size
    path = Path(path_str)
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        return payload if isinstance(payload, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _load_map_metadata() -> dict:
    stat = MAP_METADATA_PATH.stat() if MAP_METADATA_PATH.exists() else None
    return _load_map_metadata_cached(
        str(MAP_METADATA_PATH),
        stat.st_mtime_ns if stat else None,
        stat.st_size if stat else None,
    )


@st.cache_data(show_spinner=False)
def _load_water_cached(path_str: str, modified_time_ns: int | None, file_size: int | None) -> pd.DataFrame:
    del modified_time_ns, file_size
    path = Path(path_str)
    if not path.exists():
        return pd.DataFrame()
    try:
        frame = pd.read_parquet(path)
        frame["date"] = pd.to_datetime(frame["date"], errors="coerce")
        frame["value"] = pd.to_numeric(frame["value"], errors="coerce")
        return frame.dropna(subset=["date", "value"])
    except Exception:
        return pd.DataFrame()


def _load_water() -> pd.DataFrame:
    stat = WATER_PATH.stat() if WATER_PATH.exists() else None
    return _load_water_cached(str(WATER_PATH), stat.st_mtime_ns if stat else None, stat.st_size if stat else None)


def _render_water_section() -> None:
    st.header("Water")
    water = _load_water()
    if water.empty:
        st.info("No stored Australia water-storage observations are available yet.")
        st.caption("Allocation percentages are not shown until a licensed, machine-readable source is available.")
        return

    pct = water[water["series"] == "storage_pct"].copy()
    valleys = sorted(pct["region"].dropna().astype(str).unique())
    if not valleys:
        st.info("No valley storage observations are available.")
        return

    valley = st.selectbox("Water valley", valleys, key="australia_water_valley")
    valley_pct = pct[pct["region"] == valley].copy()
    valley_pct["marketing_year"] = valley_pct["date"].map(marketing_year)
    valley_pct["marketing_month"] = valley_pct["date"].map(marketing_month)

    if not valley_pct.empty:
        latest_year = int(valley_pct["marketing_year"].max())
        available = valley_pct[valley_pct["marketing_year"] >= latest_year - 10]
        monthly = available.groupby(["marketing_year", "marketing_month"], as_index=False)["value"].mean()
        month_labels = ["Aug", "Sep", "Oct", "Nov", "Dec", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul"]
        monthly["month"] = monthly["marketing_month"].map(dict(enumerate(month_labels, start=1)))

        fig = go.Figure()
        current = monthly[monthly["marketing_year"] == latest_year]
        fig.add_trace(go.Scatter(x=current["month"], y=current["value"], mode="lines", name="Current season", line=dict(color="#d97706", width=3)))

        comparison = monthly[monthly["marketing_year"] < latest_year]
        comparison_years = sorted(comparison["marketing_year"].unique())[-10:]
        range_df = comparison[comparison["marketing_year"].isin(comparison_years)].groupby("month", as_index=False)["value"].agg(["min", "max", "mean"]).reset_index()
        range_df["month_order"] = range_df["month"].map({name: index for index, name in enumerate(month_labels, start=1)})
        range_df = range_df.sort_values("month_order")
        fig.add_trace(go.Scatter(x=range_df["month"], y=range_df["max"], mode="lines", line=dict(width=0), showlegend=False))
        fig.add_trace(go.Scatter(x=range_df["month"], y=range_df["min"], mode="lines", line=dict(width=0), fill="tonexty", fillcolor="rgba(37,99,235,0.12)", name="10-year range"))
        fig.add_trace(go.Scatter(x=range_df["month"], y=range_df["mean"], mode="lines", line=dict(color="#2563eb", width=2, dash="dot"), name="10-year average"))
        fig.update_layout(height=420, yaxis=dict(title="Storage %", range=[0, 100]), xaxis=dict(categoryorder="array", categoryarray=month_labels), paper_bgcolor="#f4f2ed", plot_bgcolor="#f8f7f4", margin=dict(l=8, r=8, t=56, b=8))
        st.plotly_chart(fig, alt=f"Seasonal storage percentage for {valley} compared with the 10-year range")

    latest_storage = []
    for valley_name in valleys:
        series = pct[pct["region"] == valley_name].sort_values("date")
        latest = series.iloc[-1] if not series.empty else None
        latest_storage.append({"Valley": valley_name, "Latest storage": f"{latest['value']:.1f}%" if latest is not None else "No data", "Storage date": latest["date"].strftime("%Y-%m-%d") if latest is not None else "—", "Latest allocation": "N/A", "Allocation date": "—"})
    st.dataframe(pd.DataFrame(latest_storage), hide_index=True, width="stretch", alt="Latest storage and allocation status by cotton valley")
    st.caption("Storage is capacity-weighted across the listed representative dams. Allocation percentages are not shown until a licensed, machine-readable source is available.")


def render_australia() -> None:
    """Render Australia's monitor; future sections can be added independently."""
    st.header("Australia")
    _render_exports_section()
    _render_map_section()
    _render_weather_section()
    _render_water_section()
