import json
import logging
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from australia.common import BaseConnector, SOURCE_HEALTH_PATH, load_observations, marketing_month, marketing_year, save_observations
from australia.exports_comtrade import ComtradeExportsConnector, get_api_key
from pages_app.australia import (
    _build_destination_table,
    _destination_label,
    _first_complete_calendar_year,
    _marketing_year_comparison,
)


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "australia" / "comtrade_hs5201_202401.json"
DUPLICATE_FIXTURE = ROOT / "tests" / "fixtures" / "australia" / "comtrade_202610_duplicate_modes.json"


class AustraliaComtradeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = json.loads(FIXTURE.read_text(encoding="utf-8"))
        cls.connector = ComtradeExportsConnector(api_key="FAKE-TEST-KEY")
        cls.parsed = cls.connector.parse(cls.raw)

    def test_parse_real_fixture_and_shared_schema(self):
        self.assertEqual(len(self.parsed), 4)
        self.assertEqual(set(self.parsed["series"]), {"exports_volume_t", "exports_value_usd"})
        china_volume = self.parsed[
            (self.parsed["region"] == "China") & (self.parsed["series"] == "exports_volume_t")
        ].iloc[0]
        self.assertEqual(china_volume["date"], pd.Timestamp("2024-01-01"))
        self.assertAlmostEqual(china_volume["value"], 10016.322)
        self.assertEqual(china_volume["unit"], "tonnes")
        self.assertEqual(china_volume["published_at"], pd.Timestamp("2025-09-23T10:29:17.62Z"))
        self.connector.validate(self.parsed)

    def test_validate_rejects_bad_units_and_duplicates(self):
        bad_unit = self.parsed.copy()
        bad_unit.loc[bad_unit.index[0], "unit"] = "kg"
        with self.assertRaisesRegex(ValueError, "unit"):
            self.connector.validate(bad_unit)
        duplicate = pd.concat([self.parsed, self.parsed.iloc[[0]]], ignore_index=True)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.connector.validate(duplicate)
        with self.assertRaisesRegex(ValueError, "empty"):
            self.connector.validate(self.parsed.iloc[0:0])

    def test_real_duplicate_transport_modes_are_not_summed(self):
        raw = json.loads(DUPLICATE_FIXTURE.read_text(encoding="utf-8"))
        frame = self.connector.parse(raw)
        self.connector.validate(frame)
        self.assertEqual(len(frame), 4)
        self.assertEqual(set(frame["region"]), {"Bangladesh", "China"})
        china = frame[(frame["region"] == "China") & (frame["series"] == "exports_volume_t")]
        self.assertAlmostEqual(china.iloc[0]["value"], 25523.39182)
        self.assertFalse(frame["region"].eq("World").any())
        self.assertEqual(len(self.connector.quality_warnings(raw, frame)), 2)

    def test_request_asks_for_aggregate_breakdowns(self):
        with patch.object(self.connector, "_request_json", return_value={"data": []}) as request:
            self.connector._fetch_period("202610")
        params = request.call_args.args[1]
        self.assertEqual(params["motCode"], 0)
        self.assertEqual(params["customsCode"], "C00")
        self.assertEqual(params["partner2Code"], 0)

    def test_quota_exhausted_is_not_mislabeled_as_bad_key(self):
        response = Mock(status_code=403, headers={"Retry-After": "100"})
        response.json.return_value = {"message": "Out of call volume quota."}
        session = Mock()
        session.get.return_value = response
        connector = ComtradeExportsConnector(session=session, api_key="FAKE-TEST-KEY")
        with self.assertRaisesRegex(RuntimeError, r"quota exhausted \(HTTP 403\).*100 seconds") as error:
            connector._request_json("/data/v1/get/C/M/HS", {}, authenticated=True)
        self.assertNotIn(connector.api_key, str(error.exception))

    def test_batch_fetch_assigns_each_period_release(self):
        raw = json.loads(DUPLICATE_FIXTURE.read_text(encoding="utf-8"))
        september = dict(raw["data"][2], period="202609")
        october = dict(raw["data"][4], period="202610")
        available = {
            "202609": {"lastReleased": "2026-11-25T00:00:00"},
            "202610": {"lastReleased": "2026-12-03T00:00:00"},
        }
        with tempfile.TemporaryDirectory() as directory:
            connector = ComtradeExportsConnector(api_key="FAKE-TEST-KEY", data_path=Path(directory) / "absent.parquet")
            with patch.object(connector, "_fetch_availability", return_value=available), patch.object(
                connector, "_fetch_period", return_value=[september, october]
            ) as request:
                result = connector.fetch()
            request.assert_called_once_with("202609,202610")
            self.assertEqual(result["data"][0]["_australia_published_at"], available["202609"]["lastReleased"])
            self.assertEqual(result["data"][1]["_australia_published_at"], available["202610"]["lastReleased"])

    def test_world_comparison_accepts_small_rounding_differences(self):
        raw = json.loads(DUPLICATE_FIXTURE.read_text(encoding="utf-8"))
        world = next(row for row in raw["data"] if row["partnerCode"] == 0 and row["motCode"] == 0)
        world["netWgt"] = 18218027.74 + 25523391.82
        world["primaryValue"] = 36452102.085 + 51094450.591 + 0.001
        frame = self.connector.parse(raw)
        self.assertEqual(self.connector.quality_warnings(raw, frame), [])

    def test_world_mismatch_is_saved_as_nonfatal_health_warning(self):
        raw = json.loads(DUPLICATE_FIXTURE.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            connector = ComtradeExportsConnector(
                api_key="FAKE-TEST-KEY", data_path=root / "exports.parquet",
                health_path=root / "health.json", metadata_path=root / "metadata.json", raw_dir=root / "raw",
            )
            with patch.object(connector, "fetch", return_value=raw):
                result = connector.run()
            self.assertEqual(result["status"], "ok")
            self.assertEqual(len(result["warnings"]), 2)
            health = json.loads((root / "health.json").read_text(encoding="utf-8"))
            self.assertEqual(health[connector.source]["status"], "ok")
            self.assertIn("differs from World", health[connector.source]["warning_message"])

    def test_unexpected_duplicate_aggregate_still_fails_validation(self):
        raw = json.loads(DUPLICATE_FIXTURE.read_text(encoding="utf-8"))
        raw["data"].append(dict(raw["data"][2]))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.connector.validate(self.connector.parse(raw))

    def test_save_is_idempotent_and_preserves_revisions(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "exports.parquet"
            first = self.parsed.iloc[[0]].copy()
            self.assertEqual(save_observations(first, path), 1)
            self.assertEqual(save_observations(first, path), 0)

            revision = first.copy()
            revision["value"] = revision["value"] + 2
            revision["published_at"] = pd.Timestamp("2025-10-01", tz="UTC")
            self.assertEqual(save_observations(revision, path), 1)
            stored = load_observations(path)
            self.assertEqual(len(stored), 2)
            self.assertEqual(sorted(stored["value"].tolist()), sorted([first.iloc[0]["value"], revision.iloc[0]["value"]]))

    def test_marketing_year_starts_august_first(self):
        self.assertEqual(marketing_year("2025-08-01"), 2025)
        self.assertEqual(marketing_month("2025-08-01"), 1)
        self.assertEqual(marketing_year("2026-07-31"), 2025)
        self.assertEqual(marketing_month("2026-07-31"), 12)

    def test_comtrade_partner_reference_labels_699_and_490(self):
        reference_file = ROOT / "data" / "reference" / "australia_comtrade_partner_areas.json"
        reference = json.loads(reference_file.read_text(encoding="utf-8"))["partner_areas"]
        self.assertEqual(reference["699"], "India")
        self.assertEqual(reference["490"], "Other Asia, nes")
        self.assertEqual(_destination_label("UN partner 699", reference), "India")
        self.assertEqual(_destination_label("UN partner 490", reference), "Other Asia, nes")
        self.assertEqual(_destination_label("South Korea", reference), "Rep. of Korea")
        self.assertEqual(_destination_label("Vietnam", reference), "Viet Nam")

    def test_first_complete_year_detects_missing_source_months(self):
        dates = pd.date_range("2009-11-01", "2011-12-01", freq="MS").difference(
            [pd.Timestamp("2010-03-01")]
        )
        monthly = pd.DataFrame({"date": dates, "value": 10.0})
        self.assertEqual(_first_complete_calendar_year(monthly), 2011)

    def test_destination_table_includes_share_of_all_exports(self):
        latest = pd.DataFrame({
            "region": ["India", "China", "Other Asia, nes"],
            "series": ["exports_volume_t", "exports_volume_t", "exports_volume_t"],
            "value": [50.0, 30.0, 20.0],
        })
        table = _build_destination_table(latest)
        self.assertEqual(table.iloc[0]["Destination"], "India")
        self.assertAlmostEqual(table.loc[table["Destination"] == "India", "Share of total"].iloc[0], 0.5)
        self.assertAlmostEqual(table["Share of total"].sum(), 1.0)

    def test_marketing_year_comparison_uses_same_august_to_month_point(self):
        records = []
        for year in range(2021, 2027):
            for month, value in ((8, 10.0), (9, 20.0), (10, 30.0)):
                records.append({"date": pd.Timestamp(year, month, 1), "value": value})
        summary = _marketing_year_comparison(pd.DataFrame(records))
        self.assertIsNotNone(summary)
        self.assertEqual(summary["marketing_year"], 2026)
        self.assertEqual(summary["through_month"], 3)
        self.assertEqual(summary["current_tonnes"], 60.0)
        self.assertAlmostEqual(summary["prior_change_pct"], 0.0)
        self.assertEqual(summary["five_year_count"], 5)

    def test_api_key_lookup_prefers_environment_then_toml(self):
        with tempfile.TemporaryDirectory() as directory:
            secret_file = Path(directory) / "secrets.toml"
            secret_file.write_text('COMTRADE_API_KEY = "FAKE-TOML-KEY"\nOTHER = "unused"\n', encoding="utf-8")
            with patch.dict(os.environ, {"COMTRADE_API_KEY": "FAKE-ENV-KEY"}):
                self.assertEqual(get_api_key(secret_file), "FAKE-ENV-KEY")
            with patch.dict(os.environ, {}, clear=True):
                self.assertEqual(get_api_key(secret_file), "FAKE-TOML-KEY")

    def test_failure_is_recorded_without_secret_in_logs_or_health(self):
        class FailingConnector(BaseConnector):
            source = "test source"
            api_key = "FAKE-DO-NOT-LOG"

            def __init__(self, health_path):
                self.health_path = health_path

            def fetch(self):
                raise RuntimeError(f"transport echoed {self.api_key}")

            def parse(self, raw):
                return pd.DataFrame()

            def save(self, frame):
                return 0

        with tempfile.TemporaryDirectory() as directory:
            health_path = Path(directory) / "health.json"
            connector = FailingConnector(health_path)
            with self.assertLogs("australia.common", level=logging.ERROR) as captured:
                result = connector.run()
            self.assertEqual(result["status"], "failed")
            self.assertNotIn(connector.api_key, result["error"])
            self.assertNotIn(connector.api_key, "\n".join(captured.output))
            health = json.loads(health_path.read_text(encoding="utf-8"))
            self.assertEqual(health["test source"]["status"], "failed")
            self.assertNotIn(connector.api_key, health["test source"]["error_message"])

    def test_dry_run_does_not_write_health(self):
        class SuccessfulConnector(BaseConnector):
            source = "dry-run source"

            def __init__(self, health_path):
                self.health_path = health_path

            def fetch(self):
                return self.parsed

            def parse(self, raw):
                return raw

            def save(self, frame):
                raise AssertionError("dry run must not save")

        with tempfile.TemporaryDirectory() as directory:
            health_path = Path(directory) / "health.json"
            connector = SuccessfulConnector(health_path)
            connector.parsed = self.parsed
            result = connector.run(dry_run=True)
            self.assertEqual(result["status"], "ok")
            self.assertFalse(health_path.exists())


if __name__ == "__main__":
    unittest.main()
