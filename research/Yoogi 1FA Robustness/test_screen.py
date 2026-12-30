import unittest

import numpy as np
import pandas as pd

from screen import feature_scores, outcomes


class ExecutionTests(unittest.TestCase):
    def trade(self, prices, clock, side=1, hours=2, slip=0):
        array = np.array(prices, dtype=np.float64)
        return outcomes(array, np.array(clock), np.array([0]), np.array([side]), np.array([10.0]),
                        1.0, 1.0, 1.0, hours, slip)

    def test_same_bar_stop_precedes_target_for_either_side(self):
        bar = [[100, 120, 80, 102, 101, 121, 81, 103]]
        for side in (1, -1):
            exit_index, pnl = self.trade(bar, [30], side=side)
            self.assertEqual(exit_index[0], 0)
            self.assertAlmostEqual(pnl[0], -1)

    def test_stop_gap_fills_at_worse_open(self):
        prices = [[100, 105, 97, 102, 101, 106, 98, 103],
                  [85, 95, 84, 93, 86, 96, 85, 94]]
        exit_index, pnl = self.trade(prices, [30, 31], slip=1)
        self.assertEqual(exit_index[0], 1)
        self.assertAlmostEqual(pnl[0], -1.8)

    def test_time_exit_uses_quote_after_deadline(self):
        prices = [[100, 105, 97, 102, 101, 106, 98, 103],
                  [105, 120, 90, 103, 106, 121, 91, 104]]
        exit_index, pnl = self.trade(prices, [66, 75], hours=7)
        self.assertEqual(exit_index[0], 1)
        self.assertAlmostEqual(pnl[0], 0.4)

    def test_signal_ignores_the_open_hour_and_future(self):
        clock = pd.date_range("2021-01-01", periods=640, freq="15min", tz="UTC")
        mid = 1.2 + np.sin(np.arange(640) / 40) * 0.002 + np.arange(640) * 0.00001
        bars = pd.DataFrame({key: mid + shift for key, shift in
                             zip(("bo", "bh", "bl", "bc", "ao", "ah", "al", "ac"),
                                 (0, 0.0001, -0.0001, 0.00003, 0.00005, 0.00015, -0.00005, 0.00008))}, index=clock)
        cut = 580
        change = bars.copy()
        change.iloc[cut:] *= 1.005
        original, atr1 = feature_scores(bars)
        modified, atr2 = feature_scores(change)
        self.assertTrue(np.isfinite(atr1[cut]))
        np.testing.assert_allclose(atr1[:cut + 1], atr2[:cut + 1], equal_nan=True)
        for key in original:
            np.testing.assert_array_equal(original[key][:cut + 1], modified[key][:cut + 1])


if __name__ == "__main__":
    unittest.main()
