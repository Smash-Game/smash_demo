"""Booom input delay, stale actions and mirrored lanes."""
import unittest

from smash_demo.shared.rules.skills import FIXED_COOLDOWNS, BOOOM_REMOTE_DELAY
from smash_demo.shared.simulation import Ball
from smash_demo.shared.simulation.cpu_ex.player import ExPlayer
from smash_demo.shared.simulation.cpu_ex.timing import bomb_window


class ExBooomTests(unittest.TestCase):
  def setUp(self):
    def cpu(pid, x):
      return ExPlayer(pid, x, 350, None, {}, [], None, True,
                      ["Giant", "Speed", "Booom"], enemy=None, seed=pid)
    self.p, self.e = cpu(1, 300), cpu(2, 900)
    self.p.enemy, self.e.enemy = self.e, self.p
    self.b = Ball(None)
    self.b.x, self.b.y, self.b.vx, self.b.vy = 600, 350, 300, 0

  def test_attach_after_input_delay_before_opponent_contact(self):
    for p, d in ((self.p, 1), (self.e, -1)):
      b = Ball(None)
      b.x, b.y = 600, 350
      for _ in range(15):
        p.update(1/60, None, b)
        self.assertIsNone(b.booom_owner)
        b.x += 5 * d
      p.update(1/60, None, b)
      self.assertEqual(b.booom_owner, p.pid)
      self.assertFalse(b.booom_remote_requested)

  def test_return_during_input_delay_cancels_attachment(self):
    for k in range(20):
      if k == 9:
        self.b.hit_count += 1
        self.b.last_touch_pid = self.e.pid
      self.b.x += 5 if k < 9 else -5
      self.p.update(1/60, None, self.b)
    self.assertIsNone(self.b.booom_owner)
    self.assertEqual(self.p.booom_stacks, 1)

  def test_forecast_boundary_and_actual_release(self):
    b = self.b
    b.x = b.geometry.left_move_limit - 25
    self.assertTrue(bomb_window(self.p, self.e, b, 0.2))
    self.assertFalse(bomb_window(self.p, self.e, b, 0))
    b.x = b.geometry.field_right - b.radius - 30
    self.assertFalse(bomb_window(self.p, self.e, b, 0.2))

  def test_remote_requires_armed_bomb_and_range(self):
    b = self.b
    b.booom_owner, b.booom_stacks = 1, 1
    b.x = self.e.x - 80
    self.p.slot_cooldowns[2] = FIXED_COOLDOWNS[2]
    self.assertFalse(bomb_window(self.p, self.e, b, 0.2))
    self.p.slot_cooldowns[2] -= BOOOM_REMOTE_DELAY
    self.assertTrue(bomb_window(self.p, self.e, b, 0))
    b.x = 600
    self.assertFalse(bomb_window(self.p, self.e, b, 0))

  def test_attachment_cannot_become_remote(self):
    for k in range(16):
      self.b.x = 750 + k * 5
      if k == 10:
        self.b.booom_owner, self.b.booom_stacks = 1, 1
      self.p.update(1/60, None, self.b)
    self.assertFalse(self.b.booom_remote_requested)
