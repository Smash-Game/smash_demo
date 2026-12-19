"""Temporary aura drag must not alter collision response or permanent speed."""
import unittest

from smash_demo.shared.simulation import Ball, Player
from smash_demo.shared.simulation.ball_tick import prepare_ball_tick


class AuraTests(unittest.TestCase):
  def setUp(self):
    self.p = Player(1, 200, 350, None, {}, [], None)
    self.q = Player(2, 1000, 350, None, {}, [], None)
    self.ball = Ball(None)
    self.players = (self.p, self.q)

  def test_speed_growth_and_pulse(self):
    b = self.ball
    b.aura_slow[1] = 0
    self.assertEqual(b._aura_factor(self.players), 1)
    b.elapsed = 1000
    b.speed_hit_credit = 10
    prepare_ball_tick(b, 0, self.players)
    self.assertEqual(b.normal_speed, 935)
    slow = b._aura_factor(self.players)
    self.assertAlmostEqual(slow * b.normal_speed, self.p.base_speed - 30)
    b.aura_slow[1] = .06
    self.assertAlmostEqual(b._aura_factor(self.players), (1 + slow) / 2)
    b.aura_slow[1] = .12
    self.assertEqual(b._aura_factor(self.players), 1)
    b.aura_slow[1] = 0
    b.activate_smash(1)
    self.assertEqual(b._aura_factor(self.players), 1)
    b.clear_smash()
    b.apply_haste_slash(1, 1)
    self.assertEqual(b._aura_factor(self.players), 1)

  def test_reentry_and_reset(self):
    b = self.ball
    b.elapsed = 1000
    prepare_ball_tick(b, 0, self.players)
    def touch(x):
      b.x, b.y = x, 350
      b._collide_player(self.p, self.players, 0, 1, .01, .01)
      return b._aura_factor(self.players)
    self.assertLess(touch(255), 1)
    self.assertEqual(touch(270), 1)
    self.assertEqual(touch(255), 1)
    touch(270)
    b.elapsed += .13
    self.assertLess(touch(255), 1)
    b.reset()
    self.assertFalse(b.aura_slow or b.aura_rearm)
