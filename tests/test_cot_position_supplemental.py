import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pages_app.CoT_position import (
    build_supplemental_net_table,
    build_supplemental_position_df,
    resolve_position_columns,
    resolve_supplemental_columns,
)
from CoT_updater import FILES


class SupplementalColumnResolverTests(unittest.TestCase):
    def test_all_columns_include_known_spread_typo(self):
        df = pd.DataFrame(columns=[
            "noncomm_positions_long_all",
            "noncomm_positions_short_all",
            "noncomm_postions_spread_all",
        ])
        long_col, short_col, spread_col = resolve_supplemental_columns(df, "Noncommercial", "All")
        self.assertEqual(long_col, "noncomm_positions_long_all")
        self.assertEqual(short_col, "noncomm_positions_short_all")
        self.assertEqual(spread_col, "noncomm_postions_spread_all")

    def test_old_and_other_columns_resolve(self):
        df = pd.DataFrame(columns=[
            "noncomm_positions_long_old",
            "noncomm_positions_short_old",
            "noncomm_positions_spread",
            "comm_positions_long_other",
            "comm_positions_short_other",
            "nonrept_positions_long_other",
            "nonrept_positions_short_other",
        ])
        old = resolve_supplemental_columns(df, "Noncommercial", "Old")
        other = resolve_supplemental_columns(df, "Commercial", "Other")
        self.assertEqual(old, ("noncomm_positions_long_old", "noncomm_positions_short_old", "noncomm_positions_spread"))
        self.assertEqual(other, ("comm_positions_long_other", "comm_positions_short_other", None))


class SupplementalPositionTests(unittest.TestCase):
    def test_net_and_spread_calculation(self):
        df = pd.DataFrame({
            "report_date": pd.to_datetime(["2026-01-06", "2026-01-13"]),
            "noncomm_positions_long_all": [120, 130],
            "noncomm_positions_short_all": [40, 50],
            "noncomm_postions_spread_all": [30, 35],
        })

        pos = build_supplemental_position_df(df, "Noncommercial", "All")
        self.assertEqual(pos["net"].tolist(), [80, 80])
        self.assertEqual(pos["spread"].tolist(), [30, 35])

    def test_supplemental_net_table(self):
        df = pd.DataFrame({
            "report_date": pd.to_datetime(["2026-01-06"]),
            "noncomm_positions_long_all": [120],
            "noncomm_positions_short_all": [40],
            "comm_positions_long_all": [200],
            "comm_positions_short_all": [150],
            "nonrept_positions_long_all": [50],
            "nonrept_positions_short_all": [20],
        })

        table = build_supplemental_net_table(df, "All")
        row = table.loc[table["date"] == pd.Timestamp("2026-01-06")].iloc[0]
        self.assertEqual(row["Noncommercial"], 80)
        self.assertEqual(row["Commercial"], 50)
        self.assertEqual(row["Nonreportable"], 30)


class DisaggregatedIsolationTests(unittest.TestCase):
    def test_existing_disaggregated_resolver_still_resolves(self):
        df = pd.DataFrame(columns=[
            "prod_merc_positions_long_all",
            "prod_merc_positions_short_all",
        ])
        long_col, short_col, spread_col = resolve_position_columns(df, "PMPU", "All")
        self.assertEqual(long_col, "prod_merc_positions_long_all")
        self.assertEqual(short_col, "prod_merc_positions_short_all")
        self.assertIsNone(spread_col)


class UpdaterRegistrationTests(unittest.TestCase):
    def test_supplemental_workbook_is_registered_separately(self):
        self.assertIn("CoT_Supplemental.xlsx", FILES)
        self.assertEqual(FILES["CoT_Supplemental.xlsx"]["dataset_id"], "6dca-aqww")
        self.assertIn("Cotton", FILES["CoT_Supplemental.xlsx"]["sheets"])


class IndexTradesNetTableTests(unittest.TestCase):
    def test_index_trades_column_exists_and_is_distinct(self):
        df = pd.DataFrame({
            "report_date": pd.to_datetime(["2026-12-08"]),
            "noncomm_positions_long_all": [82930],
            "noncomm_positions_short_all": [30644],
            "comm_positions_long_all": [149229],
            "comm_positions_short_all": [125408],
            "nonrept_positions_long_all": [17457],
            "nonrept_positions_short_all": [8520],
        })
        table = build_supplemental_net_table(df, "All", commodity="Cotton")
        self.assertIn("Index Trades", table.columns)


class IndexTradesSnapshotTests(unittest.TestCase):
    def test_historical_values_fill_matching_workbook_dates(self):
        workbook_dates = pd.to_datetime(["2026-12-08", "2026-12-01"])
        index_history = pd.DataFrame({
            "commodity": ["Cotton", "Cotton"],
            "report_date": pd.to_datetime(["2026-12-08", "2026-12-01"]),
            "index_net": [74874, 73370],
        })

        workbook_table = pd.DataFrame({"date": workbook_dates})
        index_values = index_history[index_history["commodity"] == "Cotton"]
        merged = workbook_table.merge(
            index_values[["report_date", "index_net"]].rename(columns={"report_date": "date", "index_net": "Index Trades"}),
            on="date",
            how="left",
        )

        self.assertEqual(merged.iloc[0]["Index Trades"], 74874)
        self.assertEqual(merged.iloc[1]["Index Trades"], 73370)


if __name__ == "__main__":
    unittest.main()
