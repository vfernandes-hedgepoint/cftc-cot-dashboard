import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.validate_australia_exports import (
    validate_and_refresh,
    validate_current_files,
    validate_export_frames,
)


class AustraliaExportValidatorTests(unittest.TestCase):
    @staticmethod
    def valid_frame() -> pd.DataFrame:
        return pd.DataFrame(
            [
                {
                    "date": pd.Timestamp("2026-10-01"),
                    "series": "exports_volume_t",
                    "region": "China",
                    "value": 1234.5,
                    "unit": "tonnes",
                    "source": "UN Comtrade HS 5201 exports",
                    "published_at": pd.Timestamp("2026-12-03T00:00:00Z"),
                    "ingested_at": pd.Timestamp("2026-12-17T00:00:00Z"),
                }
            ]
        )

    def test_passing_current_data_and_retained_previous_rows(self):
        current = self.valid_frame()
        previous = current.copy()
        previous.loc[0, "value"] = 1000.0
        validate_export_frames(current, previous)

    def test_validator_rejects_empty_data(self):
        with self.assertRaisesRegex(ValueError, "empty"):
            validate_export_frames(self.valid_frame().iloc[0:0])

    def test_validator_rejects_missing_schema_fields(self):
        invalid = self.valid_frame().drop(columns=["unit"])
        with self.assertRaisesRegex(ValueError, "missing columns"):
            validate_export_frames(invalid)

    def test_validator_rejects_null_required_and_negative_values(self):
        invalid = self.valid_frame()
        invalid.loc[0, "region"] = None
        with self.assertRaisesRegex(ValueError, "null required"):
            validate_export_frames(invalid)
        invalid = self.valid_frame()
        invalid.loc[0, "value"] = -1
        with self.assertRaisesRegex(ValueError, "negative"):
            validate_export_frames(invalid)

    def test_validator_rejects_invalid_series_units(self):
        invalid = self.valid_frame()
        invalid.loc[0, "unit"] = "kg"
        with self.assertRaisesRegex(ValueError, "must use unit tonnes"):
            validate_export_frames(invalid)

    def test_validator_rejects_duplicate_observation_keys(self):
        frame = self.valid_frame()
        invalid = pd.concat([frame, frame], ignore_index=True)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            validate_export_frames(invalid)

    def test_validator_rejects_missing_previous_observations(self):
        previous = self.valid_frame()
        current = previous.iloc[0:0].copy()
        current = pd.concat([current, previous.assign(region="India")], ignore_index=True)
        with self.assertRaisesRegex(ValueError, "missing previously saved"):
            validate_export_frames(current, previous)

    def test_current_parquet_and_health_file_pass_and_step_summary_is_written(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            exports_path = root / "exports.parquet"
            health_path = root / "health.json"
            summary_path = root / "summary.txt"
            self.valid_frame().to_parquet(exports_path, index=False)
            health_path.write_text("{}", encoding="utf-8")

            with patch(
                "scripts.validate_australia_exports.refresh_australia_cotton_exports",
                return_value={"status": "ok", "rows_added": 0},
            ):
                outcome = validate_and_refresh(
                    exports_path=exports_path,
                    health_path=health_path,
                    summary_path=str(summary_path),
                )

            self.assertIn("1 observations through 2026-10-01", outcome["message"])
            self.assertIn(outcome["message"], summary_path.read_text(encoding="utf-8"))

    def test_current_file_guard_rejects_missing_health_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            exports_path = root / "exports.parquet"
            self.valid_frame().to_parquet(exports_path, index=False)
            with self.assertRaisesRegex(ValueError, "source-health"):
                validate_current_files(exports_path=exports_path, health_path=root / "missing.json")


if __name__ == "__main__":
    unittest.main()
