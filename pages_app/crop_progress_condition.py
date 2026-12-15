from __future__ import annotations

import os
import re
import tomllib
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st

from cotton_ginnings_updater import (
    DATA_FILENAME,
    GINNING_RELEASE_PERIOD_ORDER,
    align_to_crop_year,
    fixture_ginnings,
    get_api_key,
    load_ginnings,
    refresh_ginnings,
    release_period_index,
)
from usda_crop_progress_condition_updater import fetch_crop_progress_condition_history


BASE_DIR = Path(__file__).resolve().parents[1]
DATA_PATH = BASE_DIR / "usda_crop_progress_condition.parquet"
SECRETS_PATH = BASE_DIR / ".streamlit" / "secrets.toml"
CROP_REPORT_TEXT_URL = "https://release.nass.usda.gov/reports/prog{week:02d}{year:02d}.txt"
CONDITION_ORDER = ["VERY POOR", "POOR", "FAIR", "GOOD", "EXCELLENT"]
CONDITION_COLORS = {
    "VERY POOR": "#7f1d1d",
    "POOR": "#dc2626",
    "FAIR": "#f59e0b",
    "GOOD": "#65a30d",
    "EXCELLENT": "#15803d",
}
PROGRESS_COLORS = {
    "PLANTED": "#b5655a",
    "EMERGED": "#64c86b",
    "SQUARING": "#8b3f6d",
    "SETTING BOLLS": "#e28df2",
    "BOLLS OPENING": "#8ad7df",
    "SILKING": "#c084fc",
    "DOUGH": "#f59e0b",
    "DENTED": "#f97316",
    "MATURE": "#6b7280",
    "HEADED": "#7c3aed",
    "BLOOMING": "#ec4899",
    "SETTING PODS": "#a855f7",
    "DROPPING LEAVES": "#64748b",
    "HARVESTED": "#6f79c8",
}
STATE_ABBREVIATIONS = {
    "Alabama": "AL",
    "Alaska": "AK",
    "Arizona": "AZ",
    "Arkansas": "AR",
    "California": "CA",
    "Colorado": "CO",
    "Connecticut": "CT",
    "Delaware": "DE",
    "Florida": "FL",
    "Georgia": "GA",
    "Hawaii": "HI",
    "Idaho": "ID",
    "Illinois": "IL",
    "Indiana": "IN",
    "Iowa": "IA",
    "Kansas": "KS",
    "Kentucky": "KY",
    "Louisiana": "LA",
    "Maine": "ME",
    "Maryland": "MD",
    "Massachusetts": "MA",
    "Michigan": "MI",
    "Minnesota": "MN",
    "Mississippi": "MS",
    "Missouri": "MO",
    "Montana": "MT",
    "Nebraska": "NE",
    "Nevada": "NV",
    "New Hampshire": "NH",
    "New Jersey": "NJ",
    "New Mexico": "NM",
    "New York": "NY",
    "North Carolina": "NC",
    "North Dakota": "ND",
    "Ohio": "OH",
    "Oklahoma": "OK",
    "Oregon": "OR",
    "Pennsylvania": "PA",
    "Rhode Island": "RI",
    "South Carolina": "SC",
    "South Dakota": "SD",
    "Tennessee": "TN",
    "Texas": "TX",
    "Utah": "UT",
    "Vermont": "VT",
    "Virginia": "VA",
    "Washington": "WA",
    "West Virginia": "WV",
    "Wisconsin": "WI",
    "Wyoming": "WY",
}


@st.cache_data
def load_crop_progress_condition_data(path_str: str, mtime_ns: int | None) -> pd.DataFrame:
    path = Path(path_str)
    if not path.exists():
        return pd.DataFrame()

    df = pd.read_parquet(path)
    if df.empty:
        return df

    df["report_date"] = pd.to_datetime(df["report_date"], errors="coerce")
    df["week_of_year"] = pd.to_numeric(df["week_of_year"], errors="coerce")
    df["year"] = pd.to_numeric(df["year"], errors="coerce")
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    if "agg_level_desc" not in df.columns:
        df["agg_level_desc"] = "NATIONAL"
    if "state_name" not in df.columns:
        df["state_name"] = ""
    if "location_label" not in df.columns:
        df["location_label"] = "National"
    df["agg_level_desc"] = df["agg_level_desc"].fillna("").astype(str).str.upper().str.strip()
    df.loc[df["agg_level_desc"] == "NATIONAL", "location_label"] = "National"
    df.loc[df["agg_level_desc"] == "NATIONAL", "state_name"] = ""
    return df.dropna(subset=["report_date"]).copy()


def get_usda_api_key() -> str | None:
    if hasattr(st, "secrets"):
        for key_name in ["USDA_QUICKSTATS_API_KEY", "QUICKSTATS_API_KEY", "NASS_API_KEY"]:
            value = st.secrets.get(key_name)
            if value:
                return value

    for key_name in ["USDA_QUICKSTATS_API_KEY", "QUICKSTATS_API_KEY", "NASS_API_KEY"]:
        value = os.getenv(key_name)
        if value:
            return value

    if SECRETS_PATH.exists():
        with SECRETS_PATH.open("rb") as fh:
            local_secrets = tomllib.load(fh)
        for key_name in ["USDA_QUICKSTATS_API_KEY", "QUICKSTATS_API_KEY", "NASS_API_KEY"]:
            value = local_secrets.get(key_name)
            if value:
                return value

    return None


@st.cache_data(show_spinner=False, ttl=21600)
def load_all_states_crop_progress_data(
    crop: str,
    api_key: str | None,
    year: int,
) -> pd.DataFrame:
    if not api_key:
        return pd.DataFrame()

    df = fetch_crop_progress_condition_history(
        api_key=api_key,
        crop=crop,
        agg_level_desc="STATE",
        state_name=None,
        start_year=year,
    )
    if df.empty:
        return df

    df["report_date"] = pd.to_datetime(df["report_date"], errors="coerce")
    df["week_of_year"] = pd.to_numeric(df["week_of_year"], errors="coerce")
    df["year"] = pd.to_numeric(df["year"], errors="coerce")
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    return df[df["year"] == year].dropna(subset=["report_date"]).copy()


def get_year_color_map(years: list[int]) -> dict[int, str]:
    palette = [
        "#1f77b4",
        "#d62728",
        "#2ca02c",
        "#ff7f0e",
        "#9467bd",
        "#8c564b",
        "#e377c2",
        "#7f7f7f",
        "#bcbd22",
        "#17becf",
    ]
    return {year: palette[idx % len(palette)] for idx, year in enumerate(sorted(years))}


def month_tick_config() -> dict:
    return dict(
        tickmode="array",
        tickvals=[1, 5, 9, 14, 18, 22, 27, 31, 36, 40, 44, 49],
        ticktext=["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
        range=[1, 53],
    )


def apply_report_layout(fig: go.Figure, height: int, y_title: str, y_range: list[int] | None = None) -> go.Figure:
    fig.update_layout(
        height=height,
        margin=dict(l=8, r=8, t=44, b=8),
        paper_bgcolor="#f4f2ed",
        plot_bgcolor="#f8f7f4",
        legend_title="",
        legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="left", x=0),
        xaxis=dict(
            title="",
            showgrid=True,
            gridcolor="#d9d9d9",
            zeroline=False,
            **month_tick_config(),
        ),
        yaxis=dict(
            title=y_title,
            range=y_range,
            showgrid=True,
            gridcolor="#d9d9d9",
            zeroline=False,
            tickformat=".0f",
        ),
    )
    return fig


def latest_year_dates(df: pd.DataFrame) -> tuple[int | None, list[pd.Timestamp]]:
    if df.empty:
        return None, []

    latest_year = int(df["year"].dropna().max())
    dates = sorted(df.loc[df["year"] == latest_year, "report_date"].dropna().unique())
    return latest_year, [pd.Timestamp(d) for d in dates]


def build_broken_line_arrays(
    series_df: pd.DataFrame,
    x_col: str = "week_of_year",
    y_col: str = "value",
    date_col: str | None = "report_date",
    gap_days: int = 35,
    gap_weeks: int = 4,
) -> tuple[list, list, list]:
    if series_df.empty:
        return [], [], []

    sort_cols = [date_col] if date_col else [x_col]
    ordered = series_df.sort_values(sort_cols).copy()
    x_vals: list = []
    y_vals: list = []
    custom_vals: list = []
    prev_date = None
    prev_x = None

    for _, row in ordered.iterrows():
        current_x = row[x_col]
        current_date = pd.Timestamp(row[date_col]) if date_col else None

        should_break = False
        if current_date is not None and prev_date is not None and (current_date - prev_date).days > gap_days:
            should_break = True
        if prev_x is not None and pd.notna(current_x) and (current_x - prev_x) > gap_weeks:
            should_break = True

        if should_break:
            x_vals.append(None)
            y_vals.append(None)
            custom_vals.append(None)

        x_vals.append(current_x)
        y_vals.append(row[y_col])
        custom_vals.append(current_date.strftime("%Y-%m-%d") if current_date is not None else None)
        prev_date = current_date
        prev_x = current_x

    return x_vals, y_vals, custom_vals


def infer_current_season_start(progress_df: pd.DataFrame, selected_date: pd.Timestamp) -> pd.Timestamp | None:
    selected_year = int(selected_date.year)
    year_df = progress_df[
        (progress_df["year"] == selected_year)
        & (progress_df["report_date"] <= selected_date)
    ].copy()
    if year_df.empty:
        return None

    active_progress = year_df[~year_df["stage"].isin(["HARVESTED"])]
    if not active_progress.empty:
        return active_progress["report_date"].min()

    return year_df["report_date"].min()


def derive_progress_stage(df: pd.DataFrame) -> pd.Series:
    stage = df["unit_desc"].fillna("").str.upper().str.strip()
    stage = stage.str.replace(r"^PCT\s+", "", regex=True)
    stage = stage.mask(stage.eq(""), df["short_desc"].str.upper().str.extract(r"PCT\s+(.+)$", expand=False))
    return stage.fillna("").str.replace(r"\s+", " ", regex=True).str.strip()


def progress_subset(df: pd.DataFrame, crop: str) -> pd.DataFrame:
    out = df[
        (df["crop"] == crop)
        & (df["statisticcat_desc"] == "PROGRESS")
    ].copy()
    out["stage"] = derive_progress_stage(out)
    out = out[~out["stage"].isin(["", "TOTAL"])]
    return out


def build_state_planting_table(df: pd.DataFrame, selected_date: pd.Timestamp) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()

    progress_df = progress_subset(df, crop=df["crop"].iloc[0])
    planted_df = progress_df[
        (progress_df["stage"] == "PLANTED")
        & (progress_df["report_date"] == selected_date)
    ].copy()
    if planted_df.empty:
        return pd.DataFrame()

    planted_df["state_display"] = planted_df["state_name"].fillna("").str.title()
    planted_df = planted_df[planted_df["state_display"].ne("")]
    planted_df["state_code"] = planted_df["state_display"].map(STATE_ABBREVIATIONS).fillna(planted_df["state_display"])
    table_df = (
        planted_df[["state_display", "state_code", "value"]]
        .rename(columns={"state_display": "State", "state_code": "State Code", "value": "Planted (%)"})
        .sort_values(["Planted (%)", "State"], ascending=[False, True])
        .reset_index(drop=True)
    )
    return table_df


def build_state_planting_bar_chart(df: pd.DataFrame, selected_date: pd.Timestamp) -> go.Figure:
    table_df = build_state_planting_table(df, selected_date)
    if table_df.empty:
        return go.Figure()

    fig = go.Figure(
        go.Bar(
            x=table_df["State Code"],
            y=table_df["Planted (%)"],
            marker_color="#b5655a",
            customdata=table_df["State"],
            hovertemplate="%{customdata} (%{x})<br>%{y:.0f}% planted<extra></extra>",
        )
    )
    fig.update_layout(
        title=f"Planting Progress by State ({selected_date.date()})",
        height=420,
        margin=dict(l=8, r=8, t=52, b=80),
        paper_bgcolor="#f4f2ed",
        plot_bgcolor="#f8f7f4",
        xaxis=dict(
            type="category",
            title="",
            tickmode="array",
            tickvals=table_df["State Code"].tolist(),
            ticktext=table_df["State Code"].tolist(),
            tickangle=-45,
            showgrid=False,
            zeroline=False,
            categoryorder="array",
            categoryarray=table_df["State Code"].tolist(),
        ),
        yaxis=dict(
            title="% Planted",
            range=[0, 100],
            showgrid=True,
            gridcolor="#d9d9d9",
            zeroline=False,
            tickformat=".0f",
        ),
        bargap=0.15,
        showlegend=False,
    )
    return fig


def condition_subset(df: pd.DataFrame, crop: str) -> pd.DataFrame:
    out = df[
        (df["crop"] == crop)
        & (df["statisticcat_desc"] == "CONDITION")
    ].copy()
    out["condition"] = (
        out["unit_desc"]
        .fillna("")
        .str.upper()
        .str.strip()
        .str.replace(r"^PCT\s+", "", regex=True)
    )
    out = out[out["condition"].isin(CONDITION_ORDER)]
    return out


@st.cache_data(show_spinner=False, ttl=21600)
def load_crop_progress_report_text(report_date: str) -> str:
    date = pd.Timestamp(report_date)
    url = CROP_REPORT_TEXT_URL.format(week=int(date.isocalendar().week), year=int(date.year) % 100)
    try:
        with requests.Session() as session:
            session.trust_env = False
            response = session.get(url, timeout=30)
            response.raise_for_status()
    except requests.RequestException:
        return ""
    return response.text


def extract_published_five_year_average(report_text: str, crop: str, stage: str) -> float | None:
    table_heading = f"{crop} {stage.title()} - Selected States".lower()
    in_table = False
    for line in report_text.splitlines():
        if table_heading in line.lower():
            in_table = True
            continue
        if not in_table:
            continue
        if " - Selected States" in line:
            return None
        if re.search(r"^\s*\d+\s+States\s+\.+:", line):
            values = re.findall(r"\d+|\(NA\)|-", line.rsplit(":", maxsplit=1)[-1])
            return float(values[-1]) if values and values[-1].isdigit() else None
    return None


def load_published_five_year_average(selected_date: pd.Timestamp, crop: str, stage: str) -> pd.DataFrame:
    report_text = load_crop_progress_report_text(selected_date.strftime("%Y-%m-%d"))
    value = extract_published_five_year_average(report_text, crop, stage)
    if value is None:
        return pd.DataFrame(columns=["week_of_year", "value"])
    return pd.DataFrame([{"week_of_year": int(selected_date.isocalendar().week), "value": value}])


def build_five_year_average(
    stage_df: pd.DataFrame,
    selected_date: pd.Timestamp,
    anchor_df: pd.DataFrame,
) -> pd.DataFrame:
    current_year = int(selected_date.year)
    prior_five_years = set(range(current_year - 5, current_year))
    historical = stage_df[stage_df["year"].isin(prior_five_years)].copy()
    anchors = anchor_df[anchor_df["year"].isin(prior_five_years)].copy()
    if historical.empty or anchors.empty:
        return pd.DataFrame(columns=["week_of_year", "value"])

    selected_week = int(selected_date.isocalendar().week)
    aligned_frames: list[pd.DataFrame] = []
    for year, year_df in historical.groupby("year"):
        year_anchors = anchors[anchors["year"] == year]["report_date"].drop_duplicates()
        if year_anchors.empty:
            continue
        comparable_dates = year_anchors + pd.DateOffset(years=current_year - int(year))
        anchor_index = (comparable_dates - selected_date).abs().idxmin()
        anchor_date = year_anchors.loc[anchor_index]
        aligned = year_df.copy()
        aligned["week_of_year"] = selected_week + (
            (aligned["report_date"] - anchor_date).dt.days / 7
        ).round().astype(int)
        aligned_frames.append(aligned)

    if not aligned_frames:
        return pd.DataFrame(columns=["week_of_year", "value"])
    return (
        pd.concat(aligned_frames, ignore_index=True)
        .groupby("week_of_year", as_index=False)["value"]
        .mean()
        .sort_values("week_of_year")
    )


def build_progress_lines(df: pd.DataFrame, selected_date: pd.Timestamp) -> go.Figure:
    current_year = int(selected_date.year)
    season_start = infer_current_season_start(df, selected_date)
    plot_df = df[(df["year"] == current_year) & (df["report_date"] <= selected_date)].copy()
    if season_start is not None:
        plot_df = plot_df[plot_df["report_date"] >= season_start]
    plot_df = plot_df.dropna(subset=["value", "week_of_year"])
    hist_df = df[df["year"] < current_year].dropna(subset=["value", "week_of_year"]).copy()

    fig = go.Figure()
    current_stages = set(plot_df["stage"].dropna().unique().tolist())
    hist_stages = set(hist_df["stage"].dropna().unique().tolist())
    stages = sorted(current_stages | hist_stages)
    crop = str(df["crop"].iloc[0]) if not df.empty else ""
    for stage in stages:
        stage_color = PROGRESS_COLORS.get(stage, "#4b5563")
        stage_df = plot_df[plot_df["stage"] == stage].sort_values("report_date")

        hist_avg = build_five_year_average(hist_df[hist_df["stage"] == stage], selected_date, hist_df)
        if not stage_df.empty:
            published_avg = load_published_five_year_average(selected_date, crop, stage)
            if not published_avg.empty:
                hist_avg = pd.concat(
                    [hist_avg[~hist_avg["week_of_year"].isin(published_avg["week_of_year"])], published_avg],
                    ignore_index=True,
                ).sort_values("week_of_year")
        if not hist_avg.empty:
            hist_x, hist_y, _ = build_broken_line_arrays(hist_avg, date_col=None)
            fig.add_trace(
                go.Scatter(
                    x=hist_x,
                    y=hist_y,
                    mode="lines",
                    name=f"{stage.title()} 5Y Avg",
                    line=dict(width=1.5, dash="dot", color=stage_color),
                    opacity=0.55,
                    connectgaps=False,
                    hovertemplate=f"{stage.title()} 5Y avg<br>Week %{{x}}<br>%{{y:.0f}}%<extra></extra>",
                    showlegend=False,
                )
            )
        if stage_df.empty:
            continue
        x_vals, y_vals, custom_vals = build_broken_line_arrays(stage_df)
        fig.add_trace(
            go.Scatter(
                x=x_vals,
                y=y_vals,
                mode="lines",
                name=stage.title(),
                line=dict(width=3, color=stage_color),
                customdata=custom_vals,
                connectgaps=False,
                hovertemplate="%{fullData.name}<br>Week %{x}<br>%{y:.0f}%<br>%{customdata}<extra></extra>",
            )
        )
        last_row = stage_df.iloc[-1]
        fig.add_annotation(
            x=float(last_row["week_of_year"]),
            y=float(last_row["value"]),
            text=stage.title(),
            showarrow=False,
            xanchor="left",
            yanchor="middle",
            xshift=8,
            font=dict(color=stage_color, size=12),
        )

    fig.add_vline(x=int(selected_date.isocalendar().week), line_dash="dash", line_color="black")
    fig.update_layout(title="", height=360)
    apply_report_layout(fig, height=360, y_title="% Progress", y_range=[0, 100])
    fig.update_layout(showlegend=False)
    return fig


def build_planting_and_harvest_chart(df: pd.DataFrame, selected_date: pd.Timestamp) -> go.Figure:
    stage_df = df[df["stage"].str.upper().isin(["PLANTED", "HARVESTED"])].copy()
    stage_df = stage_df.dropna(subset=["value", "week_of_year", "year"])
    if stage_df.empty:
        return go.Figure()

    selected_year = int(selected_date.year)
    all_years = sorted(int(y) for y in stage_df["year"].dropna().unique())
    prior_years = [y for y in all_years if y < selected_year]
    chosen_years = (prior_years[-5:] + [selected_year]) if selected_year in all_years else prior_years[-6:]
    color_map = get_year_color_map(chosen_years)
    dash_map = {"PLANTED": "solid", "HARVESTED": "dash"}

    fig = go.Figure()
    for year in chosen_years:
        year_df = stage_df[stage_df["year"] == year].copy()
        if year == selected_year:
            year_df = year_df[year_df["report_date"] <= selected_date]

        if year_df.empty:
            continue

        for stage_name in ["PLANTED", "HARVESTED"]:
            stage_year_df = year_df[year_df["stage"].str.upper() == stage_name].sort_values("report_date")
            if stage_year_df.empty:
                continue
            x_vals, y_vals, custom_vals = build_broken_line_arrays(stage_year_df)

            fig.add_trace(
                go.Scatter(
                    x=x_vals,
                    y=y_vals,
                    mode="lines",
                    name=f"{year} {stage_name.title()}",
                    line=dict(
                        width=3 if year == selected_year else 2,
                        color=color_map[year],
                        dash=dash_map[stage_name],
                    ),
                    customdata=custom_vals,
                    connectgaps=False,
                    hovertemplate="%{fullData.name}<br>Week %{x}<br>%{y:.0f}%<br>%{customdata}<extra></extra>",
                )
            )

    fig.add_vline(x=int(selected_date.isocalendar().week), line_dash="dash", line_color="black")
    fig.update_layout(title="", height=340)
    apply_report_layout(fig, height=340, y_title="% of Crop", y_range=[0, 100])
    fig.update_layout(showlegend=False)
    return fig


def build_condition_stacked_bar(
    df: pd.DataFrame,
    selected_date: pd.Timestamp,
    season_start: pd.Timestamp | None = None,
) -> go.Figure:
    current_year = int(selected_date.year)
    plot_df = df[(df["year"] == current_year) & (df["report_date"] <= selected_date)].copy()
    if season_start is not None:
        plot_df = plot_df[plot_df["report_date"] >= season_start]
    plot_df = plot_df.dropna(subset=["value", "week_of_year"])

    weekly = plot_df.pivot(index="week_of_year", columns="condition", values="value").reindex(
        columns=CONDITION_ORDER
    ).sort_index()

    fig = go.Figure()
    for condition in CONDITION_ORDER:
        values = weekly[condition].dropna()
        fig.add_trace(
            go.Bar(
                x=values.index.tolist(),
                y=values.tolist(),
                name=condition.title(),
                marker_color=CONDITION_COLORS[condition],
                hovertemplate=f"{condition.title()}<br>Week %{{x}}<br>%{{y:.0f}}%<extra></extra>",
            )
        )

    fig.update_layout(
        title=f"Condition Breakdown ({current_year})",
        barmode="stack",
        bargap=0.12,
    )
    apply_report_layout(fig, height=300, y_title="% Condition", y_range=[0, 100])
    fig.update_layout(
        margin=dict(l=8, r=8, t=56, b=8),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=0.98,
            xanchor="left",
            x=0,
        ),
    )
    return fig


def build_good_excellent_chart(df: pd.DataFrame, selected_date: pd.Timestamp) -> go.Figure:
    plot_df = df[df["condition"].isin(["GOOD", "EXCELLENT"])].copy()
    plot_df = plot_df.dropna(subset=["value", "week_of_year", "year"])
    if plot_df.empty:
        return go.Figure()

    plot_df = (
        plot_df.groupby(["year", "week_of_year", "report_date"], as_index=False)["value"]
        .sum()
        .sort_values(["year", "report_date"])
    )

    selected_year = int(selected_date.year)
    all_years = sorted(int(y) for y in plot_df["year"].dropna().unique())
    prior_years = [y for y in all_years if y < selected_year]
    chosen_years = (prior_years[-5:] + [selected_year]) if selected_year in all_years else prior_years[-6:]
    color_map = get_year_color_map(chosen_years)

    fig = go.Figure()
    for year in chosen_years:
        year_df = plot_df[plot_df["year"] == year].sort_values("report_date")
        if year == selected_year:
            year_df = year_df[year_df["report_date"] <= selected_date]

        if year_df.empty:
            continue

        x_vals, y_vals, custom_vals = build_broken_line_arrays(year_df)

        fig.add_trace(
            go.Scatter(
                x=x_vals,
                y=y_vals,
                mode="lines",
                name=str(year),
                line=dict(width=3 if year == selected_year else 2, color=color_map[year]),
                customdata=custom_vals,
                connectgaps=False,
                hovertemplate="%{fullData.name}<br>Week %{x}<br>%{y:.0f}%<br>%{customdata}<extra></extra>",
            )
        )
        if year == selected_year:
            last_row = year_df.iloc[-1]
            fig.add_annotation(
                x=float(last_row["week_of_year"]),
                y=float(last_row["value"]),
                text=str(year),
                showarrow=False,
                xanchor="left",
                yanchor="middle",
                xshift=8,
                font=dict(color=color_map[year], size=13),
            )

    fig.add_vline(x=int(selected_date.isocalendar().week), line_dash="dash", line_color="black")
    fig.update_layout(title="", height=280)
    apply_report_layout(fig, height=280, y_title="% Good + Excellent", y_range=[0, 100])
    return fig


def build_ginnings_chart(df: pd.DataFrame, series_name: str, selected_release: pd.Timestamp) -> go.Figure:
    series = df[
        (df["series_name"] == series_name)
        & (df["agg_level_desc"] == "NATIONAL")
    ].dropna(subset=["value", "release_date"]).copy()
    if series.empty:
        return go.Figure()

    current_crop_year = int(selected_release.year if selected_release.month >= 8 else selected_release.year - 1)
    historical_years = list(range(current_crop_year - 20, current_crop_year))
    series = align_to_crop_year(series)
    series["release_period_index"] = series["reference_period_desc"].map(release_period_index)

    fig = go.Figure()
    for crop_year in historical_years:
        year_df = (
            series[series["crop_year"] == crop_year]
            .dropna(subset=["value", "release_period_index"])
            .sort_values(["release_period_index", "release_date"])
            .drop_duplicates(subset=["reference_period_desc"], keep="last")
            .copy()
        )
        if year_df.empty:
            continue
        fig.add_trace(go.Scatter(
            x=year_df["release_period_index"],
            y=year_df["value"],
            mode="lines",
            name=str(crop_year),
            line=dict(width=1.5, color="#9ca3af"),
            opacity=0.65,
            customdata=[
                [row["reference_period_desc"], pd.Timestamp(row["release_date"]).strftime("%Y-%m-%d")]
                for _, row in year_df.iterrows()
            ],
            hovertemplate=(
                "%{fullData.name}<br>%{customdata[0]}<br>"
                "%{y:,.0f} running bales<br>%{customdata[1]}<extra></extra>"
            ),
        ))

    current = (
        series[
            (series["crop_year"] == current_crop_year)
            & (series["release_date"] <= selected_release)
        ]
        .dropna(subset=["value", "release_period_index"])
        .sort_values(["release_period_index", "release_date"])
        .drop_duplicates(subset=["reference_period_desc"], keep="last")
        .copy()
    )
    if not current.empty:
        fig.add_trace(go.Scatter(
            x=current["release_period_index"],
            y=current["value"],
            mode="lines+markers",
            name=f"{current_crop_year} current",
            line=dict(width=3.5, color="#15803d"),
            customdata=[
                [row["reference_period_desc"], pd.Timestamp(row["release_date"]).strftime("%Y-%m-%d")]
                for _, row in current.iterrows()
            ],
            hovertemplate=(
                "%{fullData.name}<br>%{customdata[0]}<br>"
                "%{y:,.0f} running bales<br>%{customdata[1]}<extra></extra>"
            ),
        ))

    fig.update_layout(
        title="", height=430,
        hovermode="closest", legend=dict(orientation="h", yanchor="bottom", y=1.02),
        paper_bgcolor="#f4f2ed", plot_bgcolor="#f8f7f4", margin=dict(l=8, r=8, t=64, b=8),
        xaxis=dict(
            title="NASS release period",
            tickmode="array",
            tickvals=list(range(1, len(GINNING_RELEASE_PERIOD_ORDER) + 1)),
            ticktext=["Aug 1", "Aug mid", "Sep 1", "Sep mid", "Oct 1", "Oct mid", "Nov 1", "Nov mid", "Dec 1", "Dec mid", "Jan 1", "Jan mid", "Feb 1", "Mar 1", "May 1", "May"],
            range=[1, len(GINNING_RELEASE_PERIOD_ORDER)],
            showgrid=True,
            gridcolor="#d9d9d9",
        ),
        yaxis=dict(title="Running bales ginned", showgrid=True, gridcolor="#d9d9d9", tickformat=",.0f"),
    )
    return fig


def build_ginnings_state_table(df: pd.DataFrame, series_name: str, selected_release: pd.Timestamp) -> pd.DataFrame:
    selected_year = int(selected_release.year if selected_release.month >= 8 else selected_release.year - 1)
    prior_year = selected_year - 1

    national = df[
        (df["series_name"] == series_name)
        & (df["agg_level_desc"] == "NATIONAL")
    ].copy()
    if national.empty:
        national_current = pd.DataFrame()
    else:
        exact_national = national[national["release_date"] == selected_release]
        if not exact_national.empty:
            national_current = exact_national.iloc[-1:].copy()
        else:
            available_national = national[national["release_date"] <= selected_release].sort_values("release_date")
            national_current = available_national.iloc[-1:].copy() if not available_national.empty else pd.DataFrame()

    selected_day = None if national_current.empty else int(national_current.iloc[-1]["crop_year_day"])
    prior_national = national[national["crop_year"] == prior_year].copy()
    if not prior_national.empty and not national_current.empty:
        selected_period = national_current.iloc[-1]["reference_period_desc"]
        exact_prior = prior_national[
            prior_national["reference_period_desc"] == selected_period
        ].sort_values("release_date")
        if not exact_prior.empty:
            prior_national_row = exact_prior.iloc[-1]
        elif selected_day is not None:
            prior_national_row = prior_national.iloc[
                (prior_national["crop_year_day"] - selected_day).abs().argmin()
            ]
    else:
        prior_national_row = None

    if national_current.empty:
        national_total = None
        national_selected_value = None
        national_status = None
    else:
        national_record = national_current.iloc[-1]
        national_total = national_record["value"]
        national_selected_value = national_record["Value"]
        national_status = national_record["value_status"]

    national_prior_value = None if prior_national_row is None else prior_national_row["value"]
    national_change = (
        None if national_total is None or pd.isna(national_prior_value)
        else national_total - national_prior_value
    )

    rows = [{
        "State": "National",
        "Selected release": national_status if national_status in {"(D)", "(Z)", "(NA)"} else national_selected_value,
        "Prior-year comparable release": national_prior_value,
        "Change": national_change,
        "National share": 100.0 if national_total is not None else None,
    }]

    states = df[
        (df["series_name"] == series_name)
        & (df["agg_level_desc"] == "STATE")
    ].copy()

    for state_name, state_df in states.groupby("state_name"):
        exact = state_df[state_df["release_date"] == selected_release]
        if not exact.empty:
            selected_row = exact.iloc[-1]
        else:
            nearby = state_df[state_df["release_date"] <= selected_release].sort_values("release_date")
            if nearby.empty:
                continue
            selected_row = nearby.iloc[-1]

        prior_history = state_df[state_df["crop_year"] == prior_year].copy()
        prior_value = None
        if not prior_history.empty:
            selected_period = selected_row["reference_period_desc"]
            exact_prior = prior_history[
                prior_history["reference_period_desc"] == selected_period
            ].sort_values("release_date")
            if not exact_prior.empty:
                prior_value = exact_prior.iloc[-1]["value"]
            else:
                selected_state_day = int(selected_row["crop_year_day"])
                prior_row = prior_history.iloc[
                    (prior_history["crop_year_day"] - selected_state_day).abs().argmin()
                ]
                prior_value = prior_row["value"]

        selected_value = selected_row["Value"]
        if selected_row["value_status"] in {"(D)", "(Z)", "(NA)"}:
            selected_value = selected_row["value_status"]

        change = (
            None if pd.isna(selected_row["value"] ) or pd.isna(prior_value)
            else selected_row["value"] - prior_value
        )
        share = (
            None if pd.isna(selected_row["value"]) or national_total is None or pd.isna(national_total)
            else 100.0 * selected_row["value"] / national_total
        )
        rows.append({
            "State": state_name,
            "Selected release": selected_value,
            "Prior-year comparable release": prior_value,
            "Change": change,
            "National share": share,
        })

    result = pd.DataFrame(rows)
    return pd.concat(
        [result[result["State"] == "National"], result[result["State"] != "National"].sort_values("State")],
        ignore_index=True,
    )


@st.cache_data(show_spinner=False, ttl=21600)
def load_ginnings_cache(api_key: str | None, force_token: int = 0) -> tuple[pd.DataFrame, list[str], str | None]:
    if not api_key:
        return pd.DataFrame(), [], "missing_api_key"

    result = refresh_ginnings(
        data_dir=BASE_DIR,
        api_key=api_key,
        force=force_token > 0,
    )
    if result["skipped"]:
        return pd.DataFrame(), [], result["reason"]
    if result["reason"]:
        return pd.DataFrame(), result.get("warnings", []), result.get("error") or result["reason"]

    df = load_ginnings(BASE_DIR / DATA_FILENAME)
    if df.empty:
        return pd.DataFrame(), result.get("warnings", []), "empty_response"
    return df, result.get("warnings", []), None


def render_crop_progress_condition():
    st.header("Crop Progress & Condition")
    st.write(
        """
        Weekly crop progress and crop condition data come from USDA NASS Quick Stats and are cached locally.
        The Progress and Condition Breakdown charts plot USDA-reported values. Five-year progress comparisons
        are aligned to comparable report dates; the selected week's published average is used when available.
        """
    )

    file_mtime_ns = DATA_PATH.stat().st_mtime_ns if DATA_PATH.exists() else None
    df = load_crop_progress_condition_data(str(DATA_PATH), file_mtime_ns)
    if df.empty:
        st.warning(
            "No USDA crop progress/condition data is available locally yet. "
            "Set `USDA_QUICKSTATS_API_KEY` in the Streamlit environment and reload the app."
        )
        return

    available_crops = sorted(df["crop"].dropna().unique().tolist())
    crop_index = 0
    if "crop_progress_condition_crop" in st.session_state:
        existing_crop = st.session_state["crop_progress_condition_crop"]
        if existing_crop in available_crops:
            crop_index = available_crops.index(existing_crop)
    controls = st.columns(3)
    with controls[0]:
        crop = st.selectbox("Crop", available_crops, index=crop_index, key="crop_progress_condition_crop")

    active_df = df[df["location_label"] == "National"].copy()

    progress_df = progress_subset(active_df, crop)
    condition_df = condition_subset(active_df, crop)
    progress_year, progress_dates = latest_year_dates(progress_df)
    condition_year, condition_dates = latest_year_dates(condition_df)
    with controls[1]:
        progress_date = None
        if progress_dates:
            progress_date = st.selectbox(
                "Progress report date",
                progress_dates,
                index=len(progress_dates) - 1,
                format_func=lambda d: pd.Timestamp(d).strftime("%Y-%m-%d"),
                key="crop_progress_report_date",
            )
    with controls[2]:
        condition_date = None
        if condition_dates:
            condition_date = st.selectbox(
                "Condition report date",
                condition_dates,
                index=len(condition_dates) - 1,
                format_func=lambda d: pd.Timestamp(d).strftime("%Y-%m-%d"),
                key="crop_condition_report_date",
            )

    if not progress_dates:
        st.info("No progress series found for this crop.")
    if not condition_dates:
        st.info("No condition series found for this crop.")
    if not progress_dates or not condition_dates:
        return

    progress_date = pd.Timestamp(progress_date)
    condition_date = pd.Timestamp(condition_date)
    condition_season_start = infer_current_season_start(progress_df, condition_date)
    usda_api_key = get_usda_api_key()

    st.plotly_chart(build_good_excellent_chart(condition_df, condition_date), use_container_width=True)
    st.plotly_chart(
        build_condition_stacked_bar(condition_df, condition_date, season_start=condition_season_start),
        use_container_width=True,
    )
    st.plotly_chart(build_progress_lines(progress_df, progress_date), use_container_width=True)
    render_cotton_ginnings_monitor()

    with st.spinner("Loading planting progress by state..."):
        state_bar_source = load_all_states_crop_progress_data(
            crop=crop,
            api_key=usda_api_key,
            year=int(progress_date.year),
        )
    state_planting_fig = build_state_planting_bar_chart(state_bar_source, progress_date)
    if len(state_planting_fig.data) > 0:
        st.plotly_chart(state_planting_fig, use_container_width=True)

    st.caption(
        f"Using national {crop} progress data through {progress_date.date()} and "
        f"condition data through {condition_date.date()}."
    )


def render_cotton_ginnings_monitor():
    st.subheader("Cotton ginnings monitor")
    controls = st.columns([1, 1, 2])
    with controls[0]:
        series_name = st.segmented_control("Cotton type", ["All cotton", "Upland", "Pima"], default="All cotton")
    with controls[1]:
        dry_run = st.toggle("Dry-run fixture", value=False, key="cotton_ginnings_fixture")
    with controls[2]:
        refresh = st.button("Refresh NASS data", icon=":material/refresh:")

    api_key = get_api_key()
    if dry_run:
        ginnings_df = fixture_ginnings()
        warnings = []
        error = None
    else:
        ginnings_df, warnings, error = load_ginnings_cache(api_key, int(refresh))

    if error == "missing_api_key":
        st.warning("Set `USDA_QUICKSTATS_API_KEY` in Streamlit secrets or the environment to load NASS ginnings data.")
        ginnings_df = pd.DataFrame()
    elif error:
        st.error(f"USDA NASS data could not be loaded: {error}")
        ginnings_df = pd.DataFrame()

    if ginnings_df.empty:
        st.info("No cotton ginnings data is available. Enable dry-run fixture mode to test the monitor.")
        return

    selected_series = ginnings_df[
        (ginnings_df["series_name"] == series_name)
        & (ginnings_df["agg_level_desc"] == "NATIONAL")
    ].copy()
    release_dates = sorted(selected_series["release_date"].dropna().unique())
    if not release_dates:
        st.info("No releases are available for the selected cotton type.")
        return

    release_index = len(release_dates) - 1
    selected_release = st.selectbox(
        "Release date",
        [pd.Timestamp(d) for d in release_dates],
        index=release_index,
        format_func=lambda d: pd.Timestamp(d).strftime("%Y-%m-%d"),
        key="cotton_ginnings_release",
    )

    chart_col, table_col = st.columns([2, 1], vertical_alignment="top")

    with chart_col:
        st.markdown(f"**Cumulative Cotton Ginnings - {series_name}**")
        st.plotly_chart(build_ginnings_chart(ginnings_df, series_name, pd.Timestamp(selected_release)))

    with table_col:
        state_table = build_ginnings_state_table(ginnings_df, series_name, pd.Timestamp(selected_release))
        st.markdown("**Ginnings by state**")
        if state_table.empty:
            st.info("No state-level ginnings data is available for this release.")
        else:
            st.dataframe(
                state_table,
                hide_index=True,
                column_config={
                    "State": st.column_config.TextColumn("State", width="small"),
                    "Selected release": st.column_config.TextColumn("Selected", width="small"),
                    "Prior-year comparable release": st.column_config.NumberColumn("Prior year", width="small", format="%,.0f"),
                    "Change": st.column_config.NumberColumn("Change", width="small", format="%,.0f"),
                    "National share": st.column_config.NumberColumn("National %", width="small", format="%.2f%%"),
                },
            )
            st.caption(
                f"Prior-year comparison uses the nearest NASS release to the same crop-year position as "
                f"{pd.Timestamp(selected_release).date()}, not the immediately preceding report 15 days earlier."
            )

    latest_release = pd.Timestamp(release_dates[-1])
    st.caption(
        f"Source: USDA NASS Quick Stats | Units: running bales | Latest release: {latest_release.date()} | "
        "NASS revises estimates in the annual report published in May. State values may not sum to the national total because of withheld data."
    )
    if warnings:
        with st.expander("Data quality notes", expanded=False):
            for warning in warnings[:25]:
                st.write(warning)
            if len(warnings) > 25:
                st.caption(f"Additional data quality warnings: {len(warnings) - 25}")
