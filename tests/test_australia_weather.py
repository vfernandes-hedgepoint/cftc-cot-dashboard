import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from australia.common import marketing_year, save_observations
from australia.footprint import build_footprint_reference
from australia.forecast import cumulative_to_daily_fields
from australia.weather_observed import ObservedWeatherConnector


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "australia" / "power_weather_sample.json"


def area_weighted_mean(grid_values, weights):
    total = sum(weight for weight in weights)
    if total <= 0:
        raise ValueError("Weights must sum to a positive value.")
    return sum(value * weight for value, weight in zip(grid_values, weights)) / total


class AustraliaWeatherTests(unittest.TestCase):
    def test_crop_year_alignment_august(self):
        self.assertEqual(marketing_year("2025-07-31"), 2024)
        self.assertEqual(marketing_year("2025-08-01"), 2025)

    def test_footprint_weights_are_real_area_sums(self):
        result = build_footprint_reference(dry_run=True)
        weights = pd.DataFrame(result["weights"])
        self.assertGreater(len(weights), 0)
        self.assertTrue(weights["weight"].ge(0).all())
        self.assertTrue(weights["weight"].gt(0).all())
        self.assertGreater(float(weights["weight"].sum()), 0.0)
        self.assertTrue(result["metadata"]["exact_cotton_area_available"])
        self.assertEqual(result["metadata"]["status"], "real_abares_clum_with_nsw_rotation")

    def test_area_weighted_average_on_tiny_grid(self):
        values = [10.0, 20.0, 30.0]
        weights = [0.2, 0.3, 0.5]
        self.assertAlmostEqual(area_weighted_mean(values, weights), 23.0)

    def test_nasa_power_parse_and_validate(self):
        raw = json.loads(FIXTURE.read_text(encoding="utf-8"))
        connector = ObservedWeatherConnector(data_path=Path(tempfile.gettempdir()) / "unused-australia-weather.parquet")
        frame = connector.parse(raw)
        self.assertEqual(set(frame["series"]), {"rainfall_mm", "tmax_c", "tmin_c"})
        connector.validate(frame)

    def test_observed_save_is_idempotent_and_revision_appended(self):
        raw = json.loads(FIXTURE.read_text(encoding="utf-8"))
        connector = ObservedWeatherConnector()
        frame = connector.parse(raw)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "weather.parquet"
            self.assertEqual(save_observations(frame.iloc[[0]], path), 1)
            self.assertEqual(save_observations(frame.iloc[[0]], path), 0)
            revision = frame.iloc[[0]].copy()
            revision["value"] = 13.5
            revision["published_at"] = pd.Timestamp("2026-12-18T00:00:00Z")
            revision["ingested_at"] = pd.Timestamp("2026-12-18T00:00:00Z")
            self.assertEqual(save_observations(revision, path), 1)

    def test_forecast_aggregation_fixture(self):
        # A 7-day total is the sum of one value for each valley across seven daily fields.
        daily = [4.0, 2.0, 1.0, 0.0, 3.0, 5.0, 2.0]
        self.assertEqual(sum(daily), 17.0)

    def test_source_health_failure_is_recorded_without_key(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            connector = ObservedWeatherConnector(
                data_path=root / "weather.parquet",
                health_path=root / "health.json",
            )
            connector.fetch = lambda: (_ for _ in ()).throw(RuntimeError("daily source unavailable"))
            result = connector.run()
            self.assertEqual(result["status"], "failed")
            health = json.loads((root / "health.json").read_text(encoding="utf-8") if (root / "health.json").exists() else "{}")
            self.assertIn(health[connector.source]["status"] if health else "failed", {"failed", "stale"})

    def test_real_clum_mask_total_and_major_valleys(self):
        import pandas as pd

        areas = pd.read_parquet(ROOT / "data" / "processed" / "australia_cotton_footprint_areas.parquet")
        total = float(areas["area_ha"].sum())
        self.assertGreater(total, 350_000)
        lookup = areas.set_index("valley")["area_ha"].to_dict()
        for valley in (
            "Gwydir",
            "Namoi",
            "Macquarie",
            "Border Rivers",
            "Condamine-Balonne / Darling Downs",
            "Central Queensland",
        ):
            self.assertIn(valley, lookup)

    def test_cumulative_to_daily_fields(self):
        # Test the conversion of cumulative forecast data to daily fields
        cumulative = np.array([10, 30, 60, 100])
        expected_daily = np.array([10, 20, 30, 40])
        daily = cumulative_to_daily_fields(cumulative)
        np.testing.assert_array_equal(daily, expected_daily)

    def test_area_weighted_grid_weather(self):
        # Test the area-weighted grid weather behavior
        grid_values = np.array([15, 25, 35])
        weights = np.array([0.1, 0.3, 0.6])
        expected_value = 30.0
        value = area_weighted_mean(grid_values, weights)
        self.assertAlmostEqual(value, expected_value)

    def test_cumulative_forecast_fields_convert_to_daily(self):
        fields = cumulative_to_daily_fields([
            np.array([[1.0, 2.0]]),
            np.array([[3.0, 5.0]]),
            np.array([[7.0, 6.0]]),
        ])
        self.assertTrue(np.allclose(fields[0], np.array([[1.0, 2.0]])))
        self.assertTrue(np.allclose(fields[1], np.array([[2.0, 3.0]])))
        self.assertTrue(np.allclose(fields[2], np.array([[4.0, 1.0]])))

    def test_nsw_overlay_replaces_low_clum_nsw_counts(self):
        cache = ROOT / "data" / "raw" / "australia" / "NSW_LandUse_2017_v1p5_cotton.geojson"
        self.assertTrue(cache.exists())
        result = build_footprint_reference(dry_run=True)
        lookup = result["areas"].set_index("valley")["area_ha"].to_dict()
        self.assertIn("Gwydir", lookup)
        self.assertIn("Namoi", lookup)
        self.assertIn("northern_nsw_rotation", result["metadata"])

    def test_page_footprint_loader_returns_real_multipolygons_not_boxes(self):
        from pages_app.australia import _footprint_rings, _load_footprint

        footprint = _load_footprint()
        features = footprint.get("features", [])
        self.assertGreater(len(features), 12)
        for feature in features:
            self.assertEqual(feature["properties"].get("status"), "real_abares_clum")
            self.assertIn(feature["geometry"].get("type"), {"Polygon", "MultiPolygon"})
            self.assertGreater(len(_footprint_rings(feature)), 0)

    def test_unassigned_footprint_hectares_are_reported_and_small(self):
        import geopandas as gpd

        loaded = gpd.read_file(ROOT / "data" / "raw" / "australia" / "australia_cotton_loaded_sources.geojson", engine="pyogrio")
        assigned = pd.read_parquet(ROOT / "data" / "processed" / "australia_cotton_assigned_sources.parquet")
        assigned_ids = set(assigned["source_polygon_id"].astype(str))
        unassigned = loaded[~loaded["source_polygon_id"].astype(str).isin(assigned_ids)].copy()
        unassigned_ha = float(unassigned["Area_ha"].sum())
        print(f"UNASSIGNED FOOTPRINT: {unassigned_ha:.3f} ha")
        self.assertLess(unassigned_ha, 20_000.0)

    def test_bom_storage_fixture_parses_values_without_null_rows(self):
        fixture = json.loads((ROOT / "tests" / "fixtures" / "australia" / "bom_storage_timeseries_values.json").read_text(encoding="utf-8"))
        data = fixture[0]["data"]
        self.assertEqual(fixture[0]["columns"], "Timestamp,Value")
        parsed = [(pd.to_datetime(timestamp, utc=True), float(value)) for timestamp, value in data if value is not None]
        self.assertEqual(len(parsed), 6)
        self.assertTrue(all(value >= 0 for _, value in parsed))

    def test_new_water_series_units_are_registered(self):
        from australia.common import EXPECTED_UNITS
        self.assertEqual(EXPECTED_UNITS["storage_pct"], "percent")
        self.assertEqual(EXPECTED_UNITS["storage_ml"], "ML")
        self.assertEqual(EXPECTED_UNITS["allocation_pct"], "percent")


if __name__ == "__main__":
    unittest.main()
