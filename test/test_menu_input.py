"""Checks for held-stick menu navigation and wrap behaviour."""
import unittest

import main


class MenuStickTests(unittest.TestCase):
  def test_gameover_guard_delays_each_result_screen_only(self):
    guard = main.GameoverInputGuard()
    guard.update("playing", 10.0)
    self.assertFalse(guard.blocked("playing", 10.0))
    guard.update("gameover", 10.1)
    self.assertTrue(guard.blocked("gameover", 10.1))
    self.assertTrue(guard.blocked("gameover", 10.59))
    guard.update("gameover", 10.59)
    self.assertFalse(guard.blocked("gameover", 10.6))
    guard.update("playing", 11.0)
    guard.update("gameover", 12.0)
    self.assertTrue(guard.blocked("gameover", 12.49))
    self.assertFalse(guard.blocked("gameover", 12.5))

  def test_controller_must_release_stick_for_each_result(self):
    guard = main.GameoverInputGuard()
    guard.update("gameover", 10.0)
    guard.observe_stick("gameover", 1, (0.0, 1.0))
    self.assertTrue(guard.blocked("gameover", 10.6, 1))
    guard.observe_stick("gameover", 1, (0.0, 0.0))
    self.assertFalse(guard.blocked("gameover", 10.6, 1))
    self.assertTrue(guard.blocked("gameover", 10.6, 2))
    guard.observe_stick("gameover", 2, (0.0, 0.0))
    self.assertFalse(guard.blocked("gameover", 10.6, 2))
    guard.update("playing", 11.0)
    guard.update("gameover", 12.0)
    self.assertTrue(guard.blocked("gameover", 12.6, 1))

  def test_release_during_delay_still_requires_full_delay(self):
    guard = main.GameoverInputGuard()
    guard.update("gameover", 10.0)
    guard.observe_stick("gameover", 1, (0.0, 0.0))
    self.assertTrue(guard.blocked("gameover", 10.49, 1))
    self.assertFalse(guard.blocked("gameover", 10.5, 1))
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
