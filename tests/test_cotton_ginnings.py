import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cotton_ginnings_updater import (
    align_to_crop_year,
    infer_release_date,
    parse_quickstats_rows,
    validate_ginnings,
    release_period_index,
)


class CottonGinningsDateTests(unittest.TestCase):
    def test_crop_year_starts_august(self):
        df = pd.DataFrame({"release_date": pd.to_datetime(["2025-07-31", "2025-08-01", "2026-01-15"])})
        aligned = align_to_crop_year(df)
        self.assertEqual(aligned.loc[0, "crop_year"], 2024)
        self.assertEqual(aligned.loc[1, "crop_year"], 2025)
        self.assertEqual(aligned.loc[2, "crop_year"], 2025)
        self.assertEqual(aligned.loc[1, "crop_year_day"], 0)

    def test_cotton_release_period_mapping(self):
        self.assertEqual(infer_release_date(2025, "FIRST OF AUG"), pd.Timestamp("2025-08-01"))
        self.assertEqual(infer_release_date(2025, "MID JAN"), pd.Timestamp("2026-01-15"))
        self.assertEqual(infer_release_date(2025, "MAY"), pd.Timestamp("2026-05-15"))
        self.assertEqual(
            infer_release_date(2026, "FIRST OF NOV", "2026-11-10 12:00:00"),
            pd.Timestamp("2026-11-10"),
        )
        self.assertEqual(
            infer_release_date(2026, "MID NOV", "2026-11-23 12:00:00"),
            pd.Timestamp("2026-11-23"),
        )

    def test_release_period_index(self):
        self.assertEqual(release_period_index("FIRST OF AUG"), 1)
        self.assertEqual(release_period_index("MID AUG"), 2)
        self.assertEqual(release_period_index("FIRST OF SEP"), 3)
        self.assertEqual(release_period_index("MID SEP"), 4)
        self.assertEqual(release_period_index("FIRST OF OCT"), 5)
        self.assertEqual(release_period_index("MID OCT"), 6)
        self.assertEqual(release_period_index("FIRST OF NOV"), 7)
        self.assertEqual(release_period_index("MID NOV"), 8)
        self.assertEqual(release_period_index("FIRST OF DEC"), 9)
        self.assertEqual(release_period_index("MID DEC"), 10)


class CottonGinningsParsingTests(unittest.TestCase):
    def fixture_rows(self):
        return [
            {"year": 2025, "reference_period_desc": "FIRST OF NOV", "Value": "1,200",
             "unit_desc": "RUNNING BALES", "agg_level_desc": "NATIONAL",
             "state_name": "US TOTAL", "state_alpha": "US", "load_time": "2025-11-10"},
            {"year": 2025, "reference_period_desc": "MID NOV", "Value": "(D)",
             "unit_desc": "RUNNING BALES", "agg_level_desc": "STATE",
             "state_name": "Texas", "state_alpha": "TX", "load_time": "2025-11-20"},
        ]

    def test_parse_and_withheld_values(self):
        df = parse_quickstats_rows(self.fixture_rows(), "All cotton")
        self.assertEqual(len(df), 2)
        self.assertEqual(df.loc[0, "value"], 1200)
        self.assertTrue(pd.isna(df.loc[1, "value"]))
        self.assertEqual(df.loc[1, "value_status"], "(D)")

    def test_validation_flags_duplicate_and_nonmonotonic(self):
        df = pd.DataFrame({
            "series_name": ["All cotton"] * 3,
            "agg_level_desc": ["NATIONAL"] * 3,
            "state_name": ["US TOTAL"] * 3,
            "release_date": pd.to_datetime(["2025-08-01", "2025-08-01", "2025-09-01"]),
            "value": [100, 90, 80],
            "unit_desc": ["RUNNING BALES"] * 3,
        })
        warnings = validate_ginnings(df)
        self.assertTrue(any("Duplicate" in warning for warning in warnings))
        self.assertTrue(any("Non-monotonic" in warning for warning in warnings))


if __name__ == "__main__":
    unittest.main()
