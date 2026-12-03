"""Unit tests for explicit MatchGeometry isolation (singles vs doubles)."""
import unittest

from smash_demo.shared.rules import DOUBLES_FIELD_BOTTOM, BASE_FIELD_BOTTOM, MatchGeometry
from smash_demo.shared.simulation import Ball, Player


class MatchGeometryTests(unittest.TestCase):
  def test_player_and_ball_respect_explicit_geometry(self):
    singles = MatchGeometry.singles()
    doubles = MatchGeometry.doubles()

    p_singles = Player(1, 200, 300, (70, 150, 255), {}, [], None, geometry=singles)
    p_doubles = Player(1, 200, 800, (70, 150, 255), {}, [], None, geometry=doubles)
    b_singles = Ball(None, geometry=singles)
    b_doubles = Ball(None, geometry=doubles)

    self.assertEqual(singles.field_bottom, BASE_FIELD_BOTTOM)
    self.assertEqual(doubles.field_bottom, DOUBLES_FIELD_BOTTOM)

    p_singles.y = 2000.0
    p_singles.update(1 / 60, None, b_singles, move_override=(0.0, 0.0))
    p_doubles.y = 2000.0
    p_doubles.update(1 / 60, None, b_doubles, move_override=(0.0, 0.0))

    self.assertLess(p_singles.y, p_doubles.y)
    self.assertEqual(p_singles.y, singles.field_bottom - p_singles.radius)
    self.assertEqual(p_doubles.y, doubles.field_bottom - p_doubles.radius)
    self.assertEqual(b_singles.y, float(singles.center_y_int))
    self.assertEqual(b_doubles.y, float(doubles.center_y_int))


if __name__ == "__main__":
  unittest.main()
