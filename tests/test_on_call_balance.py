import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pages_app.on_call import prepare_crop_year_on_call_balance


class CropYearBalanceTests(unittest.TestCase):
    def test_sales_minus_purchases(self):
        report_date = pd.Timestamp("2026-11-27")
        sales = pd.DataFrame([{
            "crop_year_start": 2026,
            "crop_year": "26/27",
            "report_date": report_date,
            "unfixed_call_sales_contracts": 67132,
        }])
        purchases = pd.DataFrame([{
            "crop_year_start": 2026,
            "report_date": report_date,
            "unfixed_call_purchases_contracts": 21072,
        }])

        balance = prepare_crop_year_on_call_balance(sales, purchases)
        self.assertEqual(int(balance.iloc[0]["sales_minus_purchases"]), 46060)


if __name__ == "__main__":
    unittest.main()
