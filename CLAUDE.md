# Australia monitor

The **Australia** section is the home for the Australian cotton monitor. Keep its future calendar, map, weather/crop, production, and exports features in separate modules under `australia/`; `pages_app/australia.py` only composes sections and reads saved data.

## Layout and data contract

- `australia/common.py`: shared schema, parquet/health helpers, validation, and August–July marketing-year functions.
- `australia/exports_comtrade.py`: the only active connector; `australia/exports_abs.py` is intentionally not implemented (see source decision below).
- `data/processed/australia_cotton_exports.parquet`, `australia_cotton_exports_metadata.json`, and `australia_source_health.json`: persisted observations, metadata, and per-source health. Raw connector responses are under the ignored `data/raw/australia/`.
- `pages_app/australia.py`: stored-data-only UI. Never add network calls to this page.
- Tests and the recorded API fixture: `tests/test_australia_*.py` and `tests/fixtures/australia/`.

The parquet is long format: `date`, `series`, `region`, `value`, `unit`, `source`, `published_at`, `ingested_at`. `published_at` is the Comtrade dataset's latest release time when known; `ingested_at` is UTC. Keep revisions as separate observations keyed by `date + series + region + source + published_at`; repeat runs with the same key are idempotent. Current series are `exports_volume_t` (tonnes; source net weight kg divided by 1,000) and `exports_value_usd` (USD). Comtrade may omit partner descriptions; known cotton destinations are labeled, and other partners retain their UN partner code in the region label.

Source health is updated on each non-dry connector run. `status` is `ok`, `failed`, or `stale`; cadence is recorded in days and staleness is derived from the last successful run. Failed source runs are recorded and returned rather than raised through the multi-source job; the CLI exits non-zero so automation still fails visibly. `--dry-run` fetches and validates but writes neither parquet, raw files, metadata, nor health.

## Source decision and observed limits

The active source is the **UN Comtrade monthly goods API**, Australia reporter `36`, exports `X`, HS search classification, commodity `5201` (cotton, not carded or combed). The keyed endpoint is `https://comtradeapi.un.org/data/v1/get/C/M/HS`; availability is checked through the public `getDA` endpoint. A live public preview verified HS 5201 destination rows and net weight/value at monthly frequency (January 2024 sample fixture). The connector uses the registered free/basic API, sends `Ocp-Apim-Subscription-Key`, requests up to 100,000 records, and paginates with `offset` if a response fills a page. Requests are throttled to about one per second. UN Comtrade documents 500 data API calls/day and up to 100,000 records/call for free individual access; the anonymous public preview is limited to 500 records and one product/period per call. Free access/key details: [API documentation](https://comtrade.un.org/en/api-docs) and [subscription limits](https://uncomtrade.org/docs/subscriptions/).

Request and parse only all-mode (`motCode=0`), all-customs (`customsCode=C00`), no-secondary-partner (`partner2Code=0`) rows; keep the World row only for reconciliation, never as a destination. Other mode breakdowns can duplicate the all-mode total. Per month, compare destination net weight and value to World within 1% (minimum absolute tolerance 0.01); missing values or mismatches are logged and recorded as non-fatal `warning_message` in source health. Trade confidentiality or suppressed destination data can cause differences.

Release timing is not guaranteed by UN Comtrade. At the 2026-12-16 check, Australia's latest available HS monthly period was October 2026. First-release delays for available January–October 2026 periods were 32–63 days (median 41.5 days, about 1–2 months). This is an observed sample, not a promise; the connector checks the live availability endpoint. Initial backfill starts at January 2010 to keep a first run within free daily request limits; later runs fetch missing periods plus the latest three available months for revisions.

ABS publishes a free `MERCH_EXP` Data Explorer dataset at monthly frequency by SITC commodity and country, but values only. Its automatic API could not be reached from the development environment during implementation, and the ABS SITC code list for raw cotton was not confirmed. Therefore the optional ABS connector was skipped rather than assuming code 263 or adding an unverified feed. No ABS custom/paid data or substitute source is used.

## Credentials and commands

Set `COMTRADE_API_KEY` in the environment. If absent, the connector reads only that key from the local `.streamlit/secrets.toml` via `tomllib`. GitHub Actions uses the repository secret with the same name. The API key must never be logged, placed in data/metadata, or committed. Example only: `COMTRADE_API_KEY = "FAKE_COMTRADE_KEY"` (not a working key).

From the repository root:

- Refresh: `python -m australia.exports_comtrade`
- Fetch and validate without writes: `python -m australia.exports_comtrade --dry-run`
- Tests: `python -m unittest discover -s tests -v`
- App: `streamlit run CoT_streamlit.py`

`.github/workflows/update-australia.yml` runs weekly and on manual dispatch. It dry-runs first, validates non-empty/schema/units/duplicate/revision-retention guards, then commits only the three Australia processed-data files. GitHub Actions needs the `COMTRADE_API_KEY` repository secret and permission for `GITHUB_TOKEN` to push to the default branch.
