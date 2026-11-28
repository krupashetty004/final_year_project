import unittest
from app.modules.forecasting.baselines import moving_average, seasonal_naive, tsb


class ForecastBaselineTests(unittest.TestCase):
    def test_season_repeats_in_order(self):
        self.assertEqual(seasonal_naive([1, 2, 3, 4, 5, 6, 7], 9), [1, 2, 3, 4, 5, 6, 7, 1, 2])

    def test_moving_average_ignores_censored_days(self):
        self.assertEqual(moving_average([2, None, 4], 2, 3), [3, 3])

    def test_intermittent_all_zero_and_decay(self):
        self.assertEqual(tsb([0, 0, 0], 2), [0, 0])
        self.assertLess(tsb([4, 0, 0], 1)[0], tsb([0, 0, 4], 1)[0])

    def test_bad_inputs_rejected(self):
        for values in ([], [-1], [float('nan')], [None]):
            with self.assertRaises(ValueError):
                moving_average(values, 1)
        with self.assertRaises(ValueError):
            seasonal_naive([1, None], 1, 2)
        with self.assertRaises(ValueError):
            tsb([1], 0)


if __name__ == '__main__':
    unittest.main()
