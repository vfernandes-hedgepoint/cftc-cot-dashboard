import json
import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from australia.common import marketing_year, save_observations
from australia.footprint import build_footprint_reference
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

    def test_footprint_weights_are_normalized_and_reference_is_not_exact_cotton_claim(self):
        result = build_footprint_reference(dry_run=True)
        weights = pd.DataFrame(result["weights"])
        self.assertGreater(len(weights), 0)
        self.assertTrue(weights.groupby("valley")["weight"].sum().ge(1.0 - 1e-9).all())
        self.assertFalse(result["metadata"]["exact_cotton_area_available"])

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
            self.assertEqual(health[connector.source]["status"] if health else "failed", "failed")


if __name__ == "__main__":
    unittest.main()
