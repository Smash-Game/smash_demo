"""擦りによる球速補正と、既存の接触・スピン処理の組み合わせ。"""
import math
import unittest

from smash_demo.shared.simulation import Ball, Player
from smash_demo.shared.simulation.ball_boundaries import resolve_vertical_boundary, resolve_horizontal_boundary
from smash_demo.shared.simulation.ball_motion import apply_ball_spin
from smash_demo.shared.simulation.collision import collide_player
from smash_demo.shared.simulation.rub_speed import RubSpeed, rub_multiplier


class RubTests(unittest.TestCase):
  def setUp(self):
    self.p = Player(1, 200, 350, None, {}, [], None)
    self.q = Player(2, 1000, 350, None, {}, [], None)
    self.players = (self.p, self.q)
    self.b = Ball(None)

  def test_curve_and_ramp(self):
    self.assertEqual([rub_multiplier(d) for d in (0, 10, 20, 50)], [1, 1.25, 1.5, 1.5])
    for fps in (30, 60, 144):
      speed = RubSpeed()
      speed.travel[3] = 40
      speed.hit(3)
      speed.release(3)
      self.assertEqual(speed.multiplier, 1)
      for _ in range(math.ceil(0.1 * fps)):
        old = speed.multiplier
        speed.advance(1 / fps)
        self.assertLessEqual(old, speed.multiplier)
      self.assertAlmostEqual(speed.multiplier, 1.5)
      speed.cancel()
      speed.advance(0.05)
      self.assertAlmostEqual(speed.multiplier, 1.25)
      speed.advance(0.05)
      self.assertAlmostEqual(speed.multiplier, 1)

  def test_tangential_travel_and_return(self):
    for sign in (1, -1):
      self.setUp()
      b = self.b
      b.x, b.y, b.vx, b.vy = 252, 350, -300, 0
      self.p.vy = sign * 500
      collide_player(b, self.p, self.players, 0, .01, .01)
      b.x = 300
      collide_player(b, self.p, self.players, 0, .01, .01)
      self.assertAlmostEqual(b.rub_speed.target, rub_multiplier(5 * 6 / 11))
      self.assertGreater(b.curve_rate * sign, 0)
      b.rub_speed.advance(.1)
      b.x, b.y = 948, 350
      collide_player(b, self.q, self.players, 0, .01, .01)
      self.assertEqual(b.rub_speed.target, 1)
      self.assertGreater(b.rub_speed.multiplier, 1)

  def test_smash_walls_and_reset(self):
    b = self.b
    b.rub_speed.hit(1)
    b.rub_speed.travel[1] = 32
    b.rub_speed.release(1)
    b.activate_smash(1)
    b.update(.10, *self.players)
    self.assertAlmostEqual(math.hypot(b.vx, b.vy), 3 * b.normal_speed)
    b.y = b.geometry.field_top
    resolve_vertical_boundary(b)
    self.assertEqual(b.rub_speed.target, 1.5)
    b.x = b.geometry.field_right
    resolve_horizontal_boundary(b, self.players, *self.players)
    self.assertEqual(b.rub_speed.target, 1)
    self.assertFalse(b.is_smashed)
    b.reset()
    self.assertEqual(b.flight_speed, b.normal_speed)

  def test_equal_distance_keeps_spin_angle(self):
    for b, factor in ((self.b, 1), (Ball(None), 1.5)):
      b.rub_speed.multiplier = factor
      b.vx, b.vy = 400 * factor, 0
      b.curve_rate = 0.9
      apply_ball_spin(b, .8 / factor)
      self.assertAlmostEqual(math.atan2(b.vy, b.vx), math.atan2(self.b.vy, self.b.vx))
