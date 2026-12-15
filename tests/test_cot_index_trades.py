import csv
import io
import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cot_index_trades_updater import parse_index_trades_csv, parse_index_trades_html


HTML_FIXTURE = """
COT -- Supplemental Report - Option and Futures Combined Positions as of December 08, 2026
COTTON NO. 2 - ICE FUTURES U.S.
CFTC Code #033661 Open Interest is 460,906
: Positions
: 82,930 30,644 149,229 125,408 261,506 85,882 11,008 443,449 452,386: 17,457 8,520
: Changes from: December 1, 2026 (Change in open interest: 22,863)
: 13,713 4,990 6,343 627 13,281 945 -559 21,628 24,055: 1,235 -1,192
: Percent of Open Interest Represented by Each Category of Trader
: 18.0 6.6 32.4 27.2 56.7 18.6 2.4 96.2 98.2: 3.8 1.8
"""


def build_cotton_csv_fixture() -> str:
    row = [""] * 54
    row[0] = "COTTON NO. 2 - ICE FUTURES U.S."
    row[1] = "261208"
    row[2] = "2026-12-08"
    row[3] = "033661"
    row[4] = "ICUS"
    row[5] = "01"
    row[6] = "033"
    row[7] = "460906"
    row[17] = "85882"
    row[18] = "11008"
    row[29] = "945"
    row[30] = "-559"
    row[41] = "18.6"
    row[42] = "2.4"

    output = io.StringIO()
    csv.writer(output).writerow(row)
    return output.getvalue()


class CotIndexTradesParserTests(unittest.TestCase):
    def test_cotton_index_positions_are_parsed(self):
        result = parse_index_trades_html(HTML_FIXTURE)
        row = result.iloc[0]
        self.assertEqual(row["report_date"], pd.Timestamp("2026-12-08"))
        self.assertEqual(row["open_interest"], 460906)
        self.assertEqual(row["index_long"], 85882)
        self.assertEqual(row["index_short"], 11008)
        self.assertEqual(row["index_net"], 74874)
        self.assertEqual(row["index_long_change"], 945)
        self.assertEqual(row["index_short_change"], -559)

    def test_cotton_index_positions_are_parsed_from_csv(self):
        result = parse_index_trades_csv(build_cotton_csv_fixture())
        row = result.iloc[0]
        self.assertEqual(row["commodity"], "Cotton")
        self.assertEqual(row["report_date"], pd.Timestamp("2026-12-08"))
        self.assertEqual(row["open_interest"], 460906)
        self.assertEqual(row["index_long"], 85882)
        self.assertEqual(row["index_short"], 11008)
        self.assertEqual(row["index_net"], 74874)
        self.assertEqual(row["index_long_change"], 945)
        self.assertEqual(row["index_short_change"], -559)
        self.assertEqual(row["index_long_pct_oi"], 18.6)
        self.assertEqual(row["index_short_pct_oi"], 2.4)


if __name__ == "__main__":
    unittest.main()
