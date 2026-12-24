import unittest
from fractions import Fraction

from smash_demo.client.app.mastery import entry_fee, glv_multiplier, rank, rank_progress, settle


class MasteryRulesTests(unittest.TestCase):
  def test_fee_boundaries(self):
    for level, base in enumerate((1, 2, 4, 8, 20), 1):
      self.assertEqual(entry_fee(0, level), 0)
      self.assertEqual(entry_fee(base * 5000, level), 0)
      self.assertEqual(entry_fee(base * 5000 + 1, level), base * 30)
      self.assertEqual(entry_fee(base * 75000, level), base * 130)
      self.assertEqual(entry_fee(base * 100000, level), base * 130)

  def test_documented_examples(self):
    examples = ((4, 120, 3, 0, 0, 960, 960),
                (5, 60, 5, 0, 0, 2400, 2400),
                (5, 109, 6, 0, 2600, 2834, 234),
                (5, 100, 3, 0, 2600, 2000, 0),
                (5, 100, 3, 2, 2600, 2880, 280))
    for level, seconds, glv, streak, fee, gross, delta in examples:
      result = settle(3000, level, seconds, glv, streak, True, fee=fee)
      self.assertEqual((result.gross, result.delta), (gross, delta))

  def test_streaks_and_defeat(self):
    self.assertEqual(settle(100, 4, 10, 3, 4, True).streak_after, 4)
    self.assertEqual(settle(100, 4, 10, 3, 4, False, fee=200).streak_after, 4)
    result = settle(100, 5, 10, 3, 4, False, fee=200)
    self.assertEqual((result.points_after, result.delta, result.streak_after), (0, -100, 0))
    self.assertEqual(settle(0, 5, 10, 3, 2, True).multiplier, Fraction(36, 25))
    self.assertEqual(settle(0, 4, 10, 3, 2, True).gross, 80)

  def test_rank_thresholds_and_large_values(self):
    for expected in (1, 2, 5, 100, 300, 10**40):
      threshold = 100 * expected * (expected - 1)
      self.assertEqual(rank(threshold), expected)
      if expected > 1:
        self.assertEqual(rank(threshold - 1), expected - 1)
      self.assertEqual(rank_progress(threshold), (expected, 0, 200 * expected))

  def test_glv_and_rounding(self):
    self.assertEqual(glv_multiplier(10), Fraction(21, 10))
    self.assertEqual(glv_multiplier(11), Fraction(23, 10))
    self.assertEqual(settle(0, 1, '0.5', 1, 0, True).gross, 1)
    for invalid in ('nan', '-1', 'inf'):
      with self.assertRaises(ValueError):
        settle(0, 1, invalid, 1, 0, True)


if __name__ == '__main__':
  unittest.main()
