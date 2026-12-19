import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from features import build
from run import GlobalForecast


class TemporalChecks(unittest.TestCase):
    def test_future_transaction_changes_label_but_not_origin_features(self):
        dates = pd.date_range("2010-01-01", periods=100)
        history = pd.DataFrame({"day": dates, "sku": "10001", "units": 1,
                                "revenue": 2., "orders": 1, "bulk": 0})
        origin = dates[dates.weekday == 6][9]
        changed = history.copy()
        changed.loc[changed["day"] == origin + pd.Timedelta(days=1), ["units", "revenue"]] = [51, 1000]
        with tempfile.TemporaryDirectory() as target:
            original = build(history, history, Path(target) / "base.parquet").loc[(origin, "10001")]
            shifted = build(changed, changed, Path(target) / "changed.parquet").loc[(origin, "10001")]
        labels = ["target_7", "target_14"]
        pd.testing.assert_series_equal(original.drop(labels), shifted.drop(labels))
        self.assertEqual(shifted["target_7"] - original["target_7"], 50)
        self.assertEqual(shifted["target_14"] - original["target_14"], 50)

    def test_refit_excludes_unclosed_training_windows(self):
        dates = pd.date_range("2011-01-02", periods=5, freq="W-SUN")
        frame = pd.DataFrame({
            "origin": dates, "sku": "10001", "sales_lag_1": 10,
            "eligible_training": True, "target_7": np.arange(1, 6), "target_14": np.arange(2, 7),
        }).set_index(["origin", "sku"])
        model = GlobalForecast(frame, 1)
        first, _ = model.train_data(dates[-1], 7)
        second, _ = model.train_data(dates[-1], 14)
        np.testing.assert_array_equal(first.get_label(), [1, 2, 3, 4])
        np.testing.assert_array_equal(second.get_label(), [2, 3, 4])


if __name__ == "__main__":
    unittest.main()
