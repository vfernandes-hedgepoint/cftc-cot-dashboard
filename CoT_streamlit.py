import os
import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
import plotly.express as px

st.markdown(
    """
    <style>
        .block-container {
            max-width: 1000px;
            padding-left: 2rem;
            padding-right: 2rem;
        }
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------
# Page setup
# ---------------------------------------------------------------------
st.set_page_config(layout="wide")
st.title("Cotton Trading Dashboard")


from comexstat_cotton_exports_updater import refresh_brazil_cotton_exports
from usda_crop_progress_condition_updater import refresh_crop_progress_condition_data
from pages_app.open_interest import render_open_interest
from pages_app.on_call import render_on_call
from pages_app.n_traders import render_n_traders
from pages_app.CoT_position import render_position
from pages_app.concentration import render_concentration
from pages_app.conab_cotton_progress import render_conab_cotton_progress
from pages_app.crop_progress_condition import render_crop_progress_condition
from pages_app.mato_grosso import render_mato_grosso
from pages_app.stocks_use import render_stocks_use
from pages_app.ndvi_index import render_ndvi_index
from pages_app.international_trade import render_international_trade
from pages_app.australia import render_australia
from pages_app.china_imports import render_china_imports
from pages_app.xinjiang import render_xinjiang
from pages_app.china_reserve import render_china_reserve
from pages_app.cotton_news import render_cotton_news


def render_home():
    st.header("Home")
    st.write(
        """
        The Commitment of Traders (CoT) report is a weekly CFTC publication that shows how different types of market participants are positioned in futures and options markets.

        Traders are grouped into categories such as producers, swap dealers, managed money, other reportables, and non-reportables. Looking at those groups over time helps us understand positioning, participation, hedging pressure, and market structure.
        """
    )

    st.markdown(
        """
        **Sections**

        - **Australia**: Tracks Australian raw cotton exports by destination, with more monitor sections to be added over time.
        - **China imports**: Monthly Chinese raw cotton imports from China customs (GACC), with UN Comtrade where GACC did not publish, and the season-to-date total.
        - **China reserve**: China state cotton reserve sale programmes, session by session (CNCE), against the CZCE futures price, with the estimated reserve stock.
        - **Concentration**: Shows how concentrated long and short positions are among the largest reportable traders.
        - **CONAB**: Tracks Brazilian cotton planting and harvest progress using CONAB releases.
        - **Cotton news**: Headlines, dates and links from monitored cotton news sites (titles only), filtered by keywords.
        - **Crop Progress & Condition**: Displays USDA planting, development, crop-condition, and ginnings data.
        - **International Trade**: Explores Brazilian cotton exports, including monthly shipments and marketing-year trends.
        - **Mato Grosso**: Presents IMEA cotton planting, harvest, and farmer-selling indicators for Mato Grosso.
        - **NDVI index**: Compares vegetation health over time across selected cotton-producing regions.
        - **Number of Traders**: Tracks the number of reportable traders holding long, short, and spread positions.
        - **On-Call**: Visualizes cotton on-call sales and purchases, including unfixed contract activity.
        - **Open Interest**: Displays total futures and options open interest and its seasonal changes.
        - **Position**: Shows long, short, spread, and net positions for Disaggregated and Commodity Index Supplement reports.
        - **Stocks & Use**: Reviews cotton supply, demand, stocks, exports, and use estimates.
        - **Weather**: Tracks precipitation, temperature, drought, soil moisture, and cotton-growing weather conditions.
        - **Xinjiang**: Xinjiang cotton monitor (separate from the NDVI index page): map, temperature, heat and frost, growing degree days, NDVI, headwater snow and the China cotton inspection volume.
        """
    )

    st.caption("Use the sidebar to navigate between sections.")

# ------------------------------------------------
# Run USDA crop progress / condition updater once per session
# ------------------------------------------------
USDA_UPDATE_CHECK_INTERVAL = timedelta(hours=6)
last_usda_check = st.session_state.get("usda_crop_progress_last_checked_at")
should_run_usda_update = (
    last_usda_check is None
    or datetime.utcnow() - last_usda_check >= USDA_UPDATE_CHECK_INTERVAL
)

if should_run_usda_update:
    st.session_state["usda_crop_progress_last_checked_at"] = datetime.utcnow()

    with st.spinner("Checking for USDA crop progress and condition updates..."):
        try:
            usda_api_key = (
                st.secrets.get("USDA_QUICKSTATS_API_KEY")
                if hasattr(st, "secrets")
                else None
            ) or os.getenv("USDA_QUICKSTATS_API_KEY") or os.getenv("QUICKSTATS_API_KEY")

            crop_result = refresh_crop_progress_condition_data(
                data_dir=".",
                api_key=usda_api_key,
                force=False,
            )

            if crop_result.get("skipped") and crop_result.get("reason") == "missing_api_key":
                st.info(
                    "USDA crop progress auto-update skipped because `USDA_QUICKSTATS_API_KEY` is not configured."
                )
            elif crop_result.get("did_update"):
                remote_latest = crop_result.get("remote_latest")
                remote_label = remote_latest.date() if remote_latest is not None else "N/A"
                st.session_state.pop("crop_progress_report_date", None)
                st.session_state.pop("crop_condition_report_date", None)
                st.success(f"USDA crop progress data updated through {remote_label}.")
                for msg in crop_result["messages"]:
                    st.caption(msg)
            else:
                local_latest = crop_result.get("local_latest")
                local_label = local_latest.date() if local_latest is not None else "N/A"
                st.info(f"USDA crop progress data already up to date (latest {local_label}).")
        except Exception as e:
            st.warning(f"USDA crop progress update check failed: {e}")

# ------------------------------------------------
# Run ComexStat Brazil cotton export updater periodically
# ------------------------------------------------
COMEXSTAT_UPDATE_CHECK_INTERVAL = timedelta(hours=6)
last_comexstat_check = st.session_state.get("brazil_cotton_exports_last_checked_at")
should_run_comexstat_update = (
    last_comexstat_check is None
    or datetime.utcnow() - last_comexstat_check >= COMEXSTAT_UPDATE_CHECK_INTERVAL
)

if should_run_comexstat_update:
    st.session_state["brazil_cotton_exports_last_checked_at"] = datetime.utcnow()

    with st.spinner("Checking ComexStat Brazilian cotton export updates..."):
        try:
            trade_result = refresh_brazil_cotton_exports(data_dir=".", force=False)
            if trade_result["did_update"]:
                try:
                    from pages_app.international_trade import _load_brazil_exports_cached

                    _load_brazil_exports_cached.clear()
                except Exception:
                    pass
                st.success(
                    "Brazilian cotton export data updated "
                    f"through {trade_result['remote_latest'] or 'N/A'}."
                )
            else:
                st.info(
                    "Brazilian cotton export data already up to date "
                    f"(latest {trade_result['remote_latest'] or 'N/A'})."
                )
        except Exception as e:
            st.warning(f"ComexStat Brazilian cotton export update check failed: {e}")

# ------------------------------------------------
# ---- Sidebar navigation ----
# ------------------------------------------------
page = st.sidebar.radio(
    "Select section",
    [
        "Home",
        "Australia",
        "China imports",
        "China reserve",
        "Concentration",
        "CONAB",
        "Cotton news",
        "Crop Progress & Condition",
        "International Trade",
        "Mato Grosso",
        "NDVI index",
        "Number of Traders",
        "On-Call",
        "Open Interest",
        "Position",
        "Stocks & Use",
        "Weather",
        "Xinjiang",
    ],
)

# ------------------------------------------------
# ---- Route to sub-app ----
# ------------------------------------------------
if page == "Home":
    render_home()
elif page == "Cotton news":
    render_cotton_news()
elif page == "China reserve":
    render_china_reserve()
elif page == "Xinjiang":
    render_xinjiang()
elif page == "China imports":
    render_china_imports()
elif page == "Australia":
    render_australia()
elif page == "Position":
    render_position()
elif page == "Open Interest":
    render_open_interest()
elif page == "On-Call":
    render_on_call()
elif page == "Number of Traders":
    render_n_traders()
elif page == "Concentration":
    render_concentration()
elif page == "CONAB":
    render_conab_cotton_progress()
elif page == "Crop Progress & Condition":
    render_crop_progress_condition()
elif page == "International Trade":
    render_international_trade()
elif page == "Mato Grosso":
    render_mato_grosso()
elif page == "NDVI index":
    render_ndvi_index()
elif page == "Stocks & Use":
    render_stocks_use()
elif page == "Weather":
    try:
        from pages_app.weather import render_weather
    except ModuleNotFoundError as exc:
        missing_module = getattr(exc, "name", None) or "a weather dependency"
        st.error(
            f"Weather page dependency missing: `{missing_module}`. Install the weather dependencies, then restart the app."
        )
    else:
        render_weather()

