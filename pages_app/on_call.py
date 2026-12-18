from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from pages_app.theme_colors import current_year_line_color


ON_CALL_PARQUET = Path("Cotton_OnCall.parquet")


@st.cache_data
def _load_on_call_df_cached(
    path_str: str,
    modified_time_ns: int,
    file_size: int,
) -> pd.DataFrame:
    del modified_time_ns, file_size
    parquet_path = Path(path_str)
    df = pd.read_parquet(parquet_path)
    for col in ["report_date", "release_date", "futures_contract_date"]:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors="coerce")
    return df


def load_on_call_df(path: str | Path = ON_CALL_PARQUET) -> pd.DataFrame:
    parquet_path = Path(path)
    if not parquet_path.exists():
        return pd.DataFrame()

    stat = parquet_path.stat()
    return _load_on_call_df_cached(
        str(parquet_path),
        stat.st_mtime_ns,
        stat.st_size,
    )


def _prepare_on_call_total_series(
    df: pd.DataFrame,
    source_col: str,
    output_col: str,
) -> pd.DataFrame:
    out = df.copy()
    out["report_date"] = pd.to_datetime(out["report_date"], errors="coerce")
    out = out.dropna(subset=["report_date"]).copy()

    if "is_total" in out.columns and out["is_total"].any():
        out = out[out["is_total"]].copy()
        out[output_col] = pd.to_numeric(out[source_col], errors="coerce")
    else:
        out[source_col] = pd.to_numeric(out[source_col], errors="coerce")
        out = (
            out.groupby("report_date", as_index=False)[source_col]
            .sum(min_count=1)
            .rename(columns={source_col: output_col})
        )

    out["year"] = out["report_date"].dt.year
    out["week_of_year"] = ((out["report_date"].dt.dayofyear - 1) // 7) + 1

    return out[["report_date", "year", "week_of_year", output_col]].sort_values("report_date")


def _prepare_unfixed_call_sales_df(df: pd.DataFrame) -> pd.DataFrame:
    return _prepare_on_call_total_series(
        df=df,
        source_col="unfixed_call_sales",
        output_col="unfixed_call_sales_total",
    )


def _prepare_unfixed_call_purchases_df(df: pd.DataFrame) -> pd.DataFrame:
    return _prepare_on_call_total_series(
        df=df,
        source_col="unfixed_call_purchases",
        output_col="unfixed_call_purchases_total",
    )


def _prepare_latest_contract_month_table(df: pd.DataFrame) -> tuple[pd.Timestamp | None, pd.DataFrame]:
    out = df.copy()
    out["report_date"] = pd.to_datetime(out["report_date"], errors="coerce")
    out["futures_contract_date"] = pd.to_datetime(out["futures_contract_date"], errors="coerce")
    out = out.dropna(subset=["report_date"]).copy()

    if "is_total" in out.columns:
        out = out[~out["is_total"]].copy()

    latest_report_date = out["report_date"].max() if not out.empty else None
    if pd.isna(latest_report_date):
        return None, pd.DataFrame()

    latest = out[out["report_date"] == latest_report_date].copy()
    latest["unfixed_call_sales"] = pd.to_numeric(latest["unfixed_call_sales"], errors="coerce")
    latest["sales_change_from_previous_week"] = pd.to_numeric(
        latest["sales_change_from_previous_week"], errors="coerce"
    )
    latest["unfixed_call_purchases"] = pd.to_numeric(
        latest["unfixed_call_purchases"], errors="coerce"
    )
    latest["purchases_change_from_previous_week"] = pd.to_numeric(
        latest["purchases_change_from_previous_week"], errors="coerce"
    )

    latest = latest.sort_values(["futures_contract_date", "contract_month"], na_position="last")

    display_df = latest[
        [
            "contract_month",
            "unfixed_call_sales",
            "sales_change_from_previous_week",
            "unfixed_call_purchases",
            "purchases_change_from_previous_week",
        ]
    ].rename(
        columns={
            "contract_month": "Contract Month",
            "unfixed_call_sales": "Sales",
            "sales_change_from_previous_week": "WoW Change Sales",
            "unfixed_call_purchases": "Purchases",
            "purchases_change_from_previous_week": "WoW Change Purchases",
        }
    )

    return latest_report_date, display_df


def _get_year_color_map(selected_years: list[int], palette: list[str]) -> dict[int, str]:
    return {year: palette[idx % len(palette)] for idx, year in enumerate(sorted(selected_years, reverse=True))}


def _build_on_call_seasonal_chart(
    df_plot: pd.DataFrame,
    selected_years: list[int],
    value_col: str,
    title: str,
    hover_label: str,
    palette: list[str],
) -> go.Figure:
    fig = go.Figure()
    color_map = _get_year_color_map(selected_years, palette)
    current_year = max(selected_years) if selected_years else None

    for year in sorted(selected_years, reverse=True):
        tmp = df_plot[df_plot["year"] == year].dropna(subset=[value_col]).copy()
        if tmp.empty:
            continue

        is_current_year = year == current_year

        fig.add_trace(
            go.Scatter(
                x=tmp["week_of_year"],
                y=tmp[value_col],
                mode="lines",
                name=str(year),
                line=dict(
                    color=current_year_line_color() if is_current_year else color_map[year],
                    width=3.4 if is_current_year else 2,
                ),
                opacity=1.0 if is_current_year else 0.62,
                hovertemplate=(
                    f"{year}<br>"
                    "Week %{x}<br>"
                    f"{hover_label}: "
                    "%{y:,.0f}<extra></extra>"
                ),
            )
        )

    fig.update_layout(
        title=title,
        height=520,
        margin=dict(l=10, r=10, t=50, b=10),
        template="plotly_white",
        hovermode="x unified",
        legend=dict(
            title="",
            orientation="v",
            yanchor="top",
            y=0.98,
            xanchor="left",
            x=0.01,
            bgcolor="rgba(255,255,255,0.65)",
        ),
        xaxis=dict(
            title="",
            tickmode="array",
            tickvals=[1, 5, 9, 14, 18, 22, 27, 31, 36, 40, 44, 49],
            ticktext=["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
            range=[1, 53],
            gridcolor="rgba(148, 163, 184, 0.16)",
        ),
        yaxis=dict(
            title="Contracts",
            tickformat=",d",
            gridcolor="rgba(148, 163, 184, 0.16)",
        ),
    )

    return fig


def cotton_contract_crop_year(contract_date: pd.Timestamp) -> int | None:
    """Return the cotton crop-year starting year for a futures contract month."""
    contract_date = pd.Timestamp(contract_date)
    if pd.isna(contract_date):
        return None

    contract_month = int(contract_date.month)
    contract_year = int(contract_date.year)

    # December and October contracts belong to the crop year starting in that year.
    # March, May, and July contracts belong to the preceding crop-year start.
    if contract_month in (10, 12):
        return contract_year
    if contract_month in (3, 5, 7):
        return contract_year - 1
    return None


def crop_year_label(start_year: int) -> str:
    return f"{start_year % 100:02d}/{(start_year + 1) % 100:02d}"


def report_month_in_crop_year(report_date: pd.Timestamp) -> int:
    report_date = pd.Timestamp(report_date)
    if pd.isna(report_date):
        return 0
    return ((int(report_date.month) - 8) % 12) + 1


def prepare_crop_year_on_call_values(df: pd.DataFrame, value_col: str, output_col: str) -> pd.DataFrame:
    """Aggregate a contract-level on-call value by futures-contract crop year."""
    out = df.copy()
    out["report_date"] = pd.to_datetime(out["report_date"], errors="coerce")
    out["futures_contract_date"] = pd.to_datetime(out["futures_contract_date"], errors="coerce")

    if "is_total" in out.columns:
        out = out[~out["is_total"]].copy()

    out[value_col] = pd.to_numeric(out[value_col], errors="coerce")
    out = out.dropna(subset=["report_date", "futures_contract_date"]).copy()

    latest_report_year = int(out["report_date"].max().year)
    out["crop_year_start"] = out["futures_contract_date"].map(cotton_contract_crop_year)
    out = out.dropna(subset=["crop_year_start"]).copy()
    out["crop_year_start"] = out["crop_year_start"].astype(int)

    out = out[
        (out["crop_year_start"] >= 2003)
        & (out["crop_year_start"] <= latest_report_year + 2)
    ].copy()

    out["crop_year"] = out["crop_year_start"].map(crop_year_label)
    out["crop_year_month"] = out["report_date"].map(report_month_in_crop_year)

    grouped = (
        out.groupby(["crop_year_start", "crop_year", "report_date", "crop_year_month"], as_index=False)[value_col]
        .sum(min_count=1)
        .rename(columns={value_col: output_col})
        .sort_values(["crop_year_start", "report_date"])
    )

    lifecycle_starts = grouped.groupby("crop_year_start", as_index=False)["report_date"].min()
    lifecycle_starts = lifecycle_starts.rename(columns={"report_date": "lifecycle_start"})
    grouped = grouped.merge(lifecycle_starts, on="crop_year_start", how="left")
    grouped["weeks_since_lifecycle_start"] = (
        (grouped["report_date"] - grouped["lifecycle_start"]).dt.days // 7
    ).astype(int)
    return grouped


def prepare_crop_year_on_call_sales(df: pd.DataFrame) -> pd.DataFrame:
    return prepare_crop_year_on_call_values(
        df,
        value_col="unfixed_call_sales",
        output_col="unfixed_call_sales_contracts",
    )


def prepare_crop_year_on_call_purchases(df: pd.DataFrame) -> pd.DataFrame:
    return prepare_crop_year_on_call_values(
        df,
        value_col="unfixed_call_purchases",
        output_col="unfixed_call_purchases_contracts",
    )


def prepare_crop_year_on_call_balance(sales_df: pd.DataFrame, purchases_df: pd.DataFrame) -> pd.DataFrame:
    """Calculate Sales minus Purchases for matching crop years and report dates."""
    sales = sales_df[["crop_year_start", "crop_year", "report_date", "unfixed_call_sales_contracts"]].copy()
    purchases = purchases_df[["crop_year_start", "report_date", "unfixed_call_purchases_contracts"]].copy()

    balance = sales.merge(purchases, on=["crop_year_start", "report_date"], how="outer")
    balance["unfixed_call_sales_contracts"] = balance["unfixed_call_sales_contracts"].fillna(0)
    balance["unfixed_call_purchases_contracts"] = balance["unfixed_call_purchases_contracts"].fillna(0)
    balance["sales_minus_purchases"] = (
        balance["unfixed_call_sales_contracts"]
        - balance["unfixed_call_purchases_contracts"]
    )
    return balance.dropna(subset=["report_date"]).sort_values(["crop_year_start", "report_date"])


def build_crop_year_sales_chart(
    df: pd.DataFrame,
    selected_crop_year_starts: list[int],
    value_col: str = "unfixed_call_sales_contracts",
    hover_label: str = "Unfixed call sales",
    title: str = "Seasonal On-Call Sales by Cotton Crop Year",
) -> go.Figure:
    fig = go.Figure()

    for year_start in sorted(selected_crop_year_starts):
        tmp = (
            df[df["crop_year_start"] == year_start]
            .dropna(subset=[value_col, "report_date"])
            .sort_values("report_date")
            .drop_duplicates(subset=["report_date"], keep="last")
            .copy()
        )
        if tmp.empty:
            continue

        fig.add_trace(
            go.Scatter(
                x=tmp["report_date"],
                y=tmp[value_col],
                mode="lines+markers",
                name=str(year_start),
                line=dict(width=2),
                customdata=[[pd.Timestamp(d).strftime("%Y-%m-%d")] for d in tmp["report_date"]],
                hovertemplate=(
                    f"Crop Year: {tmp['crop_year'].iloc[0]}<br>"
                    "Report date: %{customdata}<br>"
                    f"{hover_label}: "
                    "%{y:,.0f}<extra></extra>"
                ),
            )
        )

    fig.update_layout(
        title=title,
        height=520,
        margin=dict(l=10, r=10, t=50, b=10),
        template="plotly_white",
        xaxis=dict(
            title="",
            gridcolor="rgba(148, 163, 184, 0.16)",
        ),
        yaxis=dict(
            title="Contracts",
            tickformat=",d",
            gridcolor="rgba(148, 163, 184, 0.16)",
        ),
        legend=dict(
            title="",
            orientation="v",
            yanchor="top",
            y=0.98,
            xanchor="left",
            x=0.01,
            bgcolor="rgba(255,255,255,0.65)",
        ),
    )

    return fig


def build_crop_year_balance_chart(balance_df: pd.DataFrame, selected_crop_year_starts: list[int]) -> go.Figure:
    fig = go.Figure()
    if balance_df.empty or not selected_crop_year_starts:
        return fig

    palette = [
        "#7F2704", "#A63603", "#D94801", "#F16913", "#FD8D3C",
        "#FDAE6B", "#FDD0A2", "#BDBDBD", "#969696", "#737373",
    ]

    for idx, start_year in enumerate(sorted(selected_crop_year_starts, reverse=True)):
        tmp = (
            balance_df[balance_df["crop_year_start"] == start_year]
            .dropna(subset=["sales_minus_purchases", "report_date"])
            .sort_values("report_date")
            .drop_duplicates(subset=["report_date"], keep="last")
            .copy()
        )
        if tmp.empty:
            continue

        is_current = start_year == max(selected_crop_year_starts)
        fig.add_trace(go.Scatter(
            x=tmp["report_date"],
            y=tmp["sales_minus_purchases"],
            mode="lines+markers",
            name=crop_year_label(start_year),
            line=dict(
                color=current_year_line_color() if is_current else palette[idx % len(palette)],
                width=3.2 if is_current else 2,
            ),
            customdata=tmp[["unfixed_call_sales_contracts", "unfixed_call_purchases_contracts", "report_date"]].values,
            hovertemplate=(
                f"Crop Year: {crop_year_label(start_year)}<br>"
                "Report date: %{customdata[2]|%Y-%m-%d}<br>"
                "Sales: %{customdata[0]:,.0f}<br>"
                "Purchases: %{customdata[1]:,.0f}<br>"
                "Sales minus purchases: %{y:+,.0f}<extra></extra>"
            ),
        ))

    fig.add_hline(y=0, line_width=1.5, line_dash="dot", line_color="#111111")
    fig.update_layout(
        title="Crop-Year On-Call Sales minus Purchases",
        height=520,
        margin=dict(l=10, r=10, t=50, b=10),
        template="plotly_white",
        hovermode="closest",
        legend=dict(
            title="",
            orientation="v",
            yanchor="top",
            y=0.98,
            xanchor="left",
            x=0.01,
            bgcolor="rgba(255,255,255,0.65)",
        ),
        xaxis=dict(title="Report date", type="date", gridcolor="rgba(148, 163, 184, 0.16)"),
        yaxis=dict(title="Contracts: Sales minus Purchases", tickformat="+.0f", gridcolor="rgba(148, 163, 184, 0.16)"),
    )
    return fig


def render_on_call():
    st.title("On-Call")

    df = load_on_call_df()
    if df.empty:
        st.warning(
            "No local cotton on-call parquet was found yet. Build `Cotton_OnCall.parquet` first, then we can layer charts on top."
        )
        return

    detail_df = df[~df["is_total"]].copy() if "is_total" in df.columns else df.copy()
    latest_report_date = detail_df["report_date"].max() if "report_date" in detail_df.columns else pd.NaT
    latest_release_date = detail_df["release_date"].max() if "release_date" in detail_df.columns else pd.NaT

    st.write(
        """
        The Cotton On-Call report is a CFTC report **specific to cotton**. It tracks unfixed on-call sales and purchases (from a trading house's point of view) in the physical cotton market that are priced against ICE New York cotton futures.

        It is released on Thursdays and reflects positions as of the prior Friday close. In practice, it shows how much cotton remains to be priced later "on call" against specific futures months.
        """
    )

    metric_1, metric_2, _ = st.columns([1, 1, 3])
    metric_1.metric(
        "Latest As Of",
        latest_report_date.strftime("%Y-%m-%d") if pd.notna(latest_report_date) else "N/A",
    )
    metric_2.metric(
        "Released",
        latest_release_date.strftime("%Y-%m-%d") if pd.notna(latest_release_date) else "N/A",
    )

    if pd.notna(latest_release_date) and pd.notna(latest_report_date):
        st.caption(
            "CFTC publishes this report on Thursdays, but the positions are reported as of the prior Friday. "
            f"The current dataset was released on {latest_release_date:%Y-%m-%d} and is as of {latest_report_date:%Y-%m-%d}."
        )

    sales_df = _prepare_unfixed_call_sales_df(df)
    purchases_df = _prepare_unfixed_call_purchases_df(df)
    available_years = sorted(sales_df["year"].dropna().unique().tolist())

    if not available_years:
        st.warning("No unfixed call sales history is available yet.")
        return

    default_years = available_years[-6:] if len(available_years) >= 6 else available_years

    selected_years = st.multiselect(
        "Years",
        options=available_years,
        default=default_years,
        key="on_call_sales_years",
    )

    if not selected_years:
        st.info("Select at least one year to draw the seasonal chart.")
        return

    plot_df = sales_df[sales_df["year"].isin(selected_years)].copy()
    sales_chart = _build_on_call_seasonal_chart(
        df_plot=plot_df,
        selected_years=selected_years,
        value_col="unfixed_call_sales_total",
        title="Weekly Unfixed Call Position Sales",
        hover_label="Unfixed Call Sales",
        palette=[
            "#7F2704",
            "#A63603",
            "#D94801",
            "#F16913",
            "#FD8D3C",
            "#FDAE6B",
            "#FDD0A2",
            "#FFE6CC",
        ],
    )
    st.plotly_chart(sales_chart, use_container_width=True)

    purchases_plot_df = purchases_df[purchases_df["year"].isin(selected_years)].copy()
    purchases_chart = _build_on_call_seasonal_chart(
        df_plot=purchases_plot_df,
        selected_years=selected_years,
        value_col="unfixed_call_purchases_total",
        title="Weekly Unfixed Call Position Purchases",
        hover_label="Unfixed Call Purchases",
        palette=[
            "#0B3C5D",
            "#145DA0",
            "#1D70A2",
            "#2E86AB",
            "#5FA8D3",
            "#8ECAE6",
            "#BDE0FE",
            "#DCEEF8",
        ],
    )
    st.plotly_chart(purchases_chart, use_container_width=True)

    latest_snapshot_date, latest_snapshot_df = _prepare_latest_contract_month_table(df)
    if not latest_snapshot_df.empty:
        st.subheader("Latest Contract-Month Snapshot")
        st.caption(
            f"Latest snapshot as of {latest_snapshot_date:%Y-%m-%d}: unfixed sales and purchases by contract month, plus week-over-week change."
        )

        formatted_df = latest_snapshot_df.copy()
        for col in [
            "Sales",
            "WoW Change Sales",
            "Purchases",
            "WoW Change Purchases",
        ]:
            formatted_df[col] = formatted_df[col].map(
                lambda x: f"{x:+,.0f}" if "WoW Change" in col and pd.notna(x) else (f"{x:,.0f}" if pd.notna(x) else "")
            )

        left, center, right = st.columns([1, 2.2, 1])
        with center:
            st.dataframe(formatted_df, use_container_width=True, hide_index=True)

    crop_year_sales_col, crop_year_purchases_col = st.columns(2)

    with crop_year_sales_col:
        crop_year_sales_df = prepare_crop_year_on_call_sales(df)
        if crop_year_sales_df.empty:
            st.info("No crop-year on-call sales data is available.")
        else:
            st.subheader("Crop-Year Unfixed Call Sales")
            st.caption("Sales summed across contract months assigned to each cotton crop year.")

            crop_years_available = sorted(crop_year_sales_df["crop_year_start"].dropna().unique().tolist())
            default_crop_years = crop_years_available[-3:] if len(crop_years_available) >= 3 else crop_years_available

            selected_crop_years = st.multiselect(
                "Sales crop years",
                options=crop_years_available,
                default=default_crop_years,
                key="on_call_crop_years_sales_side_by_side",
            )

            if not selected_crop_years:
                st.info("Select at least one crop year.")
            else:
                plot_df = crop_year_sales_df[crop_year_sales_df["crop_year_start"].isin(selected_crop_years)].copy()
                chart = build_crop_year_sales_chart(
                    plot_df,
                    selected_crop_years,
                    value_col="unfixed_call_sales_contracts",
                    hover_label="Unfixed call sales",
                    title="Seasonal Sales by Cotton Crop Year",
                )
                st.plotly_chart(chart, use_container_width=True)

    with crop_year_purchases_col:
        crop_year_purchases_df = prepare_crop_year_on_call_purchases(df)
        if crop_year_purchases_df.empty:
            st.info("No crop-year on-call purchases data is available.")
        else:
            st.subheader("Crop-Year Unfixed Call Purchases")
            st.caption("Purchases summed across contract months assigned to each cotton crop year.")

            crop_years_available = sorted(crop_year_purchases_df["crop_year_start"].dropna().unique().tolist())
            default_crop_years = crop_years_available[-3:] if len(crop_years_available) >= 3 else crop_years_available

            selected_crop_years = st.multiselect(
                "Purchases crop years",
                options=crop_years_available,
                default=default_crop_years,
                key="on_call_crop_years_purchases_side_by_side",
            )

            if not selected_crop_years:
                st.info("Select at least one crop year.")
            else:
                plot_df = crop_year_purchases_df[crop_year_purchases_df["crop_year_start"].isin(selected_crop_years)].copy()
                chart = build_crop_year_sales_chart(
                    plot_df,
                    selected_crop_years,
                    value_col="unfixed_call_purchases_contracts",
                    hover_label="Unfixed call purchases",
                    title="Seasonal Purchases by Cotton Crop Year",
                )
                st.plotly_chart(chart, use_container_width=True)

    crop_year_sales_df = prepare_crop_year_on_call_sales(df)
    crop_year_purchases_df = prepare_crop_year_on_call_purchases(df)
    balance_df = prepare_crop_year_on_call_balance(crop_year_sales_df, crop_year_purchases_df)

    if not balance_df.empty:
        st.subheader("Crop-Year On-Call Sales minus Purchases")
        st.caption("Positive values indicate net unfixed Sales; negative values indicate net unfixed Purchases.")

        balance_years = sorted(balance_df["crop_year_start"].dropna().unique().tolist())
        default_balance_years = balance_years[-3:] if len(balance_years) >= 3 else balance_years

        selected_balance_years = st.multiselect(
            "Balance crop years",
            options=balance_years,
            default=default_balance_years,
            key="on_call_crop_year_balance",
        )

        if selected_balance_years:
            balance_chart = build_crop_year_balance_chart(balance_df, selected_balance_years)
            st.plotly_chart(balance_chart, use_container_width=True)

    with st.expander("See underlying data for this page", expanded=False):
        st.dataframe(df, use_container_width=True)
