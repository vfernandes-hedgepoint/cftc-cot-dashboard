# Fundamentals & CoT Dashboard

## 🚀 Live Demo
👉 **https://cftc-cot-dashboard.streamlit.app**


## Weekly Brazil export updates

`.github/workflows/update-brazil-exports.yml` checks ComexStat every Friday at
14:23 UTC (09:23 Chicago daylight time / 08:23 standard time). It refreshes the
monthly cotton export history and commits changed `brazil_cotton_exports.parquet`
and `brazil_cotton_exports_metadata.json` files to the default branch, so saved
data survives Streamlit rebuilds. This is a weekly check of monthly data.

The workflow must be pushed to the default branch to activate the schedule.
GitHub Actions must be enabled and branch rules must allow the workflow's
`GITHUB_TOKEN` to push commits. No ComexStat API secret is required.
For an immediate check, select **Actions > Update Brazil cotton exports >
Run workflow**. The run summary reports the latest saved month.

API failures (including exhausted rate-limit retries), empty data, invalid or
duplicate rows, and downloads missing previously saved month/code pairs fail the
job before committing. Existing repository data is retained; inspect the failed
run's logs and retry manually if needed. Historical revisions are included on
successful refreshes. The app's existing runtime refresh remains available.

## Cotton ginnings monitor

The **Cotton ginnings monitor** appears below the crop progress chart on **Crop Progress & Condition**. It uses USDA NASS Quick Stats data for cumulative cotton ginnings, with All cotton, Upland, and Pima selectors.

### Setup

The app reuses `USDA_QUICKSTATS_API_KEY` from Streamlit secrets, then checks `QUICKSTATS_API_KEY` and `NASS_API_KEY`, environment variables, and the local `.streamlit/secrets.toml` file.

For a local environment:

```powershell
$env:USDA_QUICKSTATS_API_KEY = "YOUR_NASS_API_KEY"
pip install -r requirements.txt
streamlit run .\CoT_streamlit.py
```

For Streamlit Community Cloud, set `USDA_QUICKSTATS_API_KEY` in the app's Secrets settings. Do not commit the key or `.streamlit/secrets.toml`.

The monitor caches API results in Streamlit for six hours and saves successful live responses to `usda_cotton_ginnings.parquet`. Use **Refresh NASS data** to force a new cached load. Enable **Dry-run fixture** for a key-free test dataset.

### Tests

```powershell
python -m unittest discover -s tests -v
```

The tests cover cotton crop-year alignment (August 1 starts the season), release-period date mapping, parsing of NASS `(D)` values, duplicate releases, and non-monotonic cumulative values.

### Data assumptions

- Source: USDA NASS Quick Stats Survey data.
- Unit: running bales.
- National and state rows use `COTTON - GINNED BALES, MEASURED IN RUNNING BALES`, with equivalent Upland and Pima short descriptions.
- `reference_period_desc` values are mapped to approximate release dates: mid-month periods use the 15th and first-of-month periods use the 1st. The exact NASS release date may differ and should be confirmed against the release calendar before relying on it for publication.
- API ginnings history discovered through the parameter endpoints starts in 2014 for All cotton, Upland, and Pima; older seasons may not be available in the running-bales series.
- May annual revisions are reported by NASS and should be treated as revised estimates rather than as original release values.

## CFTC report updates

CFTC-derived datasets are refreshed by GitHub Actions rather than by the Streamlit app at startup:

- `update-cot-reports.yml`: Disaggregated Futures Only and Futures + Options workbooks, plus the Supplemental workbook.
- `update-cot-on-call.yml`: Cotton On-Call parquet.
- `update-cot-index-trades.yml`: Supplemental HTML Index Trades parquet.

The app loads the saved workbook/parquet files and does not run CFTC network update checks when a session starts. Manual workflow runs are available from the repository's Actions tab.

## Australia monitor

The **Australia** section currently charts Australian monthly raw cotton exports (HS 5201) by destination using UN Comtrade. Its page reads only locally stored parquet; a weekly GitHub Actions workflow refreshes data. The package is organized to add future Australian calendar, map, weather/crop, and production sections without adding network calls to the page.

Set `COMTRADE_API_KEY` in the environment or local `.streamlit/secrets.toml` (GitHub Actions uses a repository secret with that name). The connector preserves published revisions and is safe to rerun:

```powershell
python -m australia.exports_comtrade --dry-run
python -m australia.exports_comtrade
python -m unittest discover -s tests -v
streamlit run CoT_streamlit.py
```

Exports and source health are stored under `data/processed/`; raw API responses are ignored under `data/raw/australia/`. ABS's optional SITC-value connector was not added because its code mapping and automatic API access could not be verified. See [CLAUDE.md](CLAUDE.md) for schema, source limits/lag, credentials, and workflow details.

## Australia weather and map

The Australia section also includes Map and Weather sections. They read compact stored parquet/GeoJSON only; no page session starts a network call. Step 2A uses NASA POWER for observed daily rainfall and temperature, ECMWF Open Data for the 7-day rainfall forecast, and ABARES CLUM as the licensed footprint source. BoM Geofabric is the intended catchment boundary source.

The current footprint release is an explicit provisional reference until the 44.5 MB ABARES commodity ZIP has been verified and exact cotton classes/areas are loaded. It does not claim that the displayed polygons are current planted cotton fields.

```powershell
& "C:\Users\vfernandes\Anaconda3\envs\CoT-dashboard\python.exe" -m australia.footprint
& "C:\Users\vfernandes\Anaconda3\envs\CoT-dashboard\python.exe" -m australia.weather_observed
& "C:\Users\vfernandes\Anaconda3\envs\CoT-dashboard\python.exe" -m australia.forecast
& "C:\Users\vfernandes\Anaconda3\envs\CoT-dashboard\python.exe" -m australia.map_previews
& "C:\Users\vfernandes\Anaconda3\envs\CoT-dashboard\python.exe" -m unittest discover -s tests -v
streamlit run CoT_streamlit.py
```

## Australia water storage

The Australia page includes a stored-data Water section for representative major dams. It uses Bureau of Meteorology Water Data Online / KiWIS JSON for storage volume and derived capacity percentage. The dam reference is in `data/reference/australia_water_dams.json`. Allocation percentages are not published until a licensed, machine-readable source is verified. SunWater terms prohibit commercial reuse/republication of downloaded or scraped content, so it was not used. NSW and Queensland allocation statements are HTML/PDF and are too fragile for a commercial automated workflow.

```powershell
& "C:\Users\vfernandes\Anaconda3\envs\CoT-dashboard\python.exe" -m australia.water_storage --dry-run
& "C:\Users\vfernandes\Anaconda3\envs\CoT-dashboard\python.exe" -m australia.water_storage
& "C:\Users\vfernandes\Anaconda3\envs\CoT-dashboard\python.exe" -m unittest discover -s tests -v
```
