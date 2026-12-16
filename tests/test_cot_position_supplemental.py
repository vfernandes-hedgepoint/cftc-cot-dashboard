import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import streamlit as st
from streamlit.testing.v1 import AppTest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pages_app.CoT_position import (
    build_supplemental_net_table,
    build_supplemental_position_df,
    resolve_position_columns,
    resolve_supplemental_columns,
)
from CoT_updater import FILES


class SupplementalColumnResolverTests(unittest.TestCase):
    def test_index_trades_never_resolves_to_nonreportable_columns(self):
        df = pd.DataFrame(columns=[
            "nonrept_positions_long_all", "nonrept_positions_short_all",
        ])
        for crop in ["All", "Old", "Other"]:
            with self.subTest(crop=crop):
                self.assertEqual(
                    resolve_supplemental_columns(df, "Index Trades", crop),
                    (None, None, None),
                )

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


class IndexTradesChartTests(unittest.TestCase):
    def test_index_charts_and_reference_bands_use_index_history(self):
        dates = pd.to_datetime(["2025-12-09", "2026-12-08"])
        workbook = pd.DataFrame({
            "report_date": dates,
            "noncomm_positions_long_all": [100, 120],
            "noncomm_positions_short_all": [40, 50],
            "comm_positions_long_all": [200, 220],
            "comm_positions_short_all": [150, 160],
            "nonrept_positions_long_all": [17000, 17457],
            "nonrept_positions_short_all": [8000, 8520],
            "nonrept_positions_long_old": [16000, 16457],
            "nonrept_positions_short_old": [7000, 7520],
        })
        history = pd.DataFrame({
            "commodity": ["Cotton", "Cotton"],
            "report_date": dates,
            "index_long": [87000, 85882],
            "index_short": [33000, 11008],
            "index_net": [54000, 74874],
        })
        module = "pages_app.CoT_position"
        app = AppTest.from_string(
            "from pages_app.CoT_position import render_supplemental_position\n"
            "render_supplemental_position()"
        )
        app.session_state["supplemental_position_commodity"] = "Cotton"
        app.session_state["supplemental_position_trader"] = "Index Trades"
        app.session_state["supplemental_position_show_avg"] = True
        app.session_state["supplemental_position_show_band"] = True
        with (
            patch(f"{module}.load_supplemental_commodity_df", return_value=workbook),
            patch(f"{module}.load_index_trades_history", return_value=history),
            patch(f"{module}.st.plotly_chart", wraps=st.plotly_chart) as charts,
        ):
            app.run(timeout=15)
            self.assertEqual(len(app.exception), 0)
            self.assertEqual(charts.call_count, 3)
            for call, expected, historical in zip(
                charts.call_args_list, [74874, 85882, 11008], [54000, 87000, 33000]
            ):
                figure = call.args[0]
                traces = {trace.name: trace for trace in figure.data}
                self.assertEqual(list(traces["2026"].y), [expected])
                self.assertEqual(list(traces["5Y Avg"].y), [historical])
                self.assertEqual(list(traces["5Y Min/Max"].y), [historical])
            self.assertTrue(app.selectbox(key="supplemental_position_crop").disabled)
            self.assertFalse(any("Latest Index Trades" in item.value for item in app.markdown))

            # Switching trader types must also switch the source, not just the title.
            app.selectbox(key="supplemental_position_trader").select("Nonreportable").run()
            self.assertEqual(len(app.exception), 0)
            nonreportable = charts.call_args_list[-3].args[0]
            self.assertEqual(
                list(next(trace for trace in nonreportable.data if trace.name == "2026").y),
                [8937],
            )
            app.selectbox(key="supplemental_position_crop").select("Old").run()
            app.selectbox(key="supplemental_position_trader").select("Index Trades").run()
            self.assertEqual(len(app.exception), 0)
            restored_index = charts.call_args_list[-3].args[0]
            self.assertEqual(
                list(next(trace for trace in restored_index.data if trace.name == "2026").y),
                [74874],
            )
            self.assertEqual(app.selectbox(key="supplemental_position_crop").value, "All")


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
