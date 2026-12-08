import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pages_app.on_call import (
    cotton_contract_crop_year,
    crop_year_label,
    prepare_crop_year_on_call_sales,
)


class CottonContractCropYearTests(unittest.TestCase):
    def test_contract_months_are_assigned_to_crop_years(self):
        cases = {
            "2026-10-01": 2026,
            "2026-12-01": 2026,
            "2027-03-01": 2026,
            "2027-05-01": 2026,
            "2027-07-01": 2026,
            "2027-10-01": 2027,
            "2027-12-01": 2027,
            "2028-03-01": 2027,
        }
        for date_text, expected in cases.items():
            actual = cotton_contract_crop_year(pd.Timestamp(date_text))
            self.assertEqual(actual, expected, date_text)

    def test_crop_year_label(self):
        self.assertEqual(crop_year_label(2026), "26/27")
        self.assertEqual(crop_year_label(2027), "27/28")


class CropYearSalesTests(unittest.TestCase):
    def test_latest_report_totals_match_contract_crop_year(self):
        report_date = pd.Timestamp("2026-11-27")
        rows = [
            {"report_date": report_date, "contract_month": "December 2026", "futures_contract_date": pd.Timestamp("2026-12-01"), "unfixed_call_sales": 17, "is_total": False},
            {"report_date": report_date, "contract_month": "March 2027", "futures_contract_date": pd.Timestamp("2027-03-01"), "unfixed_call_sales": 35131, "is_total": False},
            {"report_date": report_date, "contract_month": "May 2027", "futures_contract_date": pd.Timestamp("2027-05-01"), "unfixed_call_sales": 14220, "is_total": False},
            {"report_date": report_date, "contract_month": "July 2027", "futures_contract_date": pd.Timestamp("2027-07-01"), "unfixed_call_sales": 17764, "is_total": False},
            {"report_date": report_date, "contract_month": "October 2027", "futures_contract_date": pd.Timestamp("2027-10-01"), "unfixed_call_sales": 8417, "is_total": False},
        ]

        result = prepare_crop_year_on_call_sales(pd.DataFrame(rows))
        latest = result[result["report_date"] == report_date]

        crop_2627 = latest[latest["crop_year_start"] == 2026]
        crop_2728 = latest[latest["crop_year_start"] == 2027]

        self.assertEqual(int(crop_2627["unfixed_call_sales_contracts"].iloc[0]), 67132)
        self.assertEqual(int(crop_2728["unfixed_call_sales_contracts"].iloc[0]), 8417)

    def test_malformed_and_far_future_contract_years_are_filtered(self):
        report_date = pd.Timestamp("2026-11-27")
        rows = pd.DataFrame([
            {"report_date": report_date, "contract_month": "July 2111", "futures_contract_date": pd.Timestamp("2111-07-01"), "unfixed_call_sales": 0, "is_total": False},
            {"report_date": report_date, "contract_month": "March 2031", "futures_contract_date": pd.Timestamp("2031-03-01"), "unfixed_call_sales": 0, "is_total": False},
            {"report_date": report_date, "contract_month": "December 2028", "futures_contract_date": pd.Timestamp("2028-12-01"), "unfixed_call_sales": 595, "is_total": False},
        ])
        result = prepare_crop_year_on_call_sales(rows)
        starts = set(result["crop_year_start"])
        self.assertNotIn(2110, starts)
        self.assertNotIn(2030, starts)
        self.assertIn(2028, starts)

    def test_lifecycle_alignment_for_201819(self):
        rows = []
        contracts = [
            ("October 2018", pd.Timestamp("2018-10-01"), 100),
            ("December 2018", pd.Timestamp("2018-12-01"), 200),
            ("March 2019", pd.Timestamp("2019-03-01"), 300),
            ("May 2019", pd.Timestamp("2019-05-01"), 400),
            ("July 2019", pd.Timestamp("2019-07-01"), 500),
        ]
        for report_date in (pd.Timestamp("2016-04-01"), pd.Timestamp("2017-02-10"), pd.Timestamp("2019-07-19")):
            for contract_month, futures_contract_date, sales in contracts:
                rows.append({
                    "report_date": report_date,
                    "contract_month": contract_month,
                    "futures_contract_date": futures_contract_date,
                    "unfixed_call_sales": sales,
                    "is_total": False,
                })

        result = prepare_crop_year_on_call_sales(pd.DataFrame(rows))
        crop = result[result["crop_year_start"] == 2018].sort_values("report_date")

        self.assertEqual(crop["lifecycle_start"].min(), pd.Timestamp("2016-04-01"))
        self.assertEqual(crop["weeks_since_lifecycle_start"].iloc[0], 0)
        self.assertGreater(crop["weeks_since_lifecycle_start"].iloc[-1], 150)

    def test_lifecycle_report_dates_are_sorted(self):
        report_dates = [pd.Timestamp("2019-07-19"), pd.Timestamp("2016-04-01"), pd.Timestamp("2017-02-10")]
        rows = []
        for report_date in report_dates:
            rows.append({
                "report_date": report_date,
                "contract_month": "March 2019",
                "futures_contract_date": pd.Timestamp("2019-03-01"),
                "unfixed_call_sales": 300,
                "is_total": False,
            })

        result = prepare_crop_year_on_call_sales(pd.DataFrame(rows))
        crop = result[result["crop_year_start"] == 2018].sort_values("report_date")

        self.assertEqual(crop["report_date"].tolist(), sorted(report_dates))


if __name__ == "__main__":
    unittest.main()
