"""Checks for held-stick menu navigation and wrap behaviour."""
import unittest

import main


class MenuStickTests(unittest.TestCase):
  def test_repeat_waits_then_moves_at_intervals(self):
    previous = {}

    def poll(direction, now):
      nonlocal previous
      movement, repeated, deadline = main.menu_stick_repeat(direction, previous, now)
      previous = {"vertical": direction, "vertical_repeat_at": deadline}
      return movement, repeated

    self.assertEqual(poll(1, 0.0), (1, False))
    self.assertEqual(poll(1, 0.39), (0, False))
    self.assertEqual(poll(1, 0.4), (1, True))
    self.assertEqual(poll(1, 0.5), (0, False))
    self.assertEqual(poll(1, 0.54), (1, True))
    self.assertEqual(poll(0, 0.6), (0, False))
    self.assertEqual(poll(1, 0.61), (1, False))
    self.assertEqual(poll(-1, 0.62), (-1, False))

  def test_hold_stops_at_edge_and_new_tilt_wraps(self):
    self.assertEqual(main.move_menu_cursor(1, 3, 1, True), 2)
    self.assertEqual(main.move_menu_cursor(2, 3, 1, True), 2)
    self.assertEqual(main.move_menu_cursor(2, 3, 1, False), 0)
    self.assertEqual(main.move_menu_cursor(0, 3, -1, True), 0)
    self.assertEqual(main.move_menu_cursor(0, 3, -1, False), 2)
    self.assertEqual(main.move_menu_cursor(1, 3, 0, False), 1)


if __name__ == "__main__":
  unittest.main()
