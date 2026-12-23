from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.chart_utils import level_question, padded_price_range  # noqa: E402


class ChartUtilsTests(unittest.TestCase):
    def test_range_contains_prices_and_outlying_levels(self):
        low, high = padded_price_range([47000, 44000, 48000], [40000, 49600], padding=0.1)
        self.assertLess(low, 40000)
        self.assertGreater(high, 49600)

    def test_flat_prices_still_have_usable_bounds(self):
        low, high = padded_price_range([100, 100], padding=0.1)
        self.assertLess(low, 100)
        self.assertGreater(high, 100)

    def test_empty_values_and_negative_padding_are_rejected(self):
        with self.assertRaises(ValueError):
            padded_price_range([])
        with self.assertRaises(ValueError):
            padded_price_range([100], padding=-0.1)

    def test_video_question_wraps_onto_two_lines(self):
        question = level_question(49600, 40000, lambda value: f"${value / 1000:.1f}K")
        self.assertEqual(question, "Break $49.6K\nor retest $40.0K?")


if __name__ == "__main__":
    unittest.main()
