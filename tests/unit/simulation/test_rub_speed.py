"""擦りによる球速補正と、既存の接触・スピン処理の組み合わせ。"""
import math
import unittest

from smash_demo.shared.simulation import Ball, Player
from smash_demo.shared.simulation.ball_boundaries import resolve_vertical_boundary, resolve_horizontal_boundary
from smash_demo.shared.simulation.ball_motion import apply_ball_spin
from smash_demo.shared.simulation.collision import collide_player
from smash_demo.shared.simulation.rub_speed import RubSpeed, rub_multiplier, smoothstep


class RubTests(unittest.TestCase):
  def setUp(self):
    self.p = Player(1, 200, 350, None, {}, [], None)
    self.q = Player(2, 1000, 350, None, {}, [], None)
    self.players = (self.p, self.q)
    self.b = Ball(None)

  def test_curve_and_ramp(self):
    self.assertEqual([rub_multiplier(d) for d in (0, 375, 750, 1000)], [1, 1.2, 1.2, 1.2])
    for d in range(325):
      self.assertEqual(rub_multiplier(d), 1 + 0.5 * smoothstep(d / 750))
    for d in range(325, 1501):
      self.assertEqual(rub_multiplier(d), 1.2)
    for fps in (30, 60, 144):
      speed = RubSpeed()
      speed.sample(3, 750, 750, 1, 1)
      speed.hit(3)
      speed.release(3)
      self.assertEqual(speed.multiplier, 1)
      for _ in range(math.ceil(0.1 * fps)):
        old = speed.multiplier
        speed.advance(1 / fps)
        self.assertLessEqual(old, speed.multiplier)
      self.assertAlmostEqual(speed.multiplier, 1.2)
      speed.cancel()
      speed.advance(0.05)
      self.assertAlmostEqual(speed.multiplier, 1.1)
      speed.advance(0.05)
      self.assertAlmostEqual(speed.multiplier, 1)

  def test_tangential_speed_and_return(self):
    for sign in (1, -1):
      self.setUp()
      b = self.b
      b.x, b.y, b.vx, b.vy = 252, 350, -300, 0
      self.p.vy = sign * 500
      collide_player(b, self.p, self.players, 0, .01, .01)
      b.x = 300
      collide_player(b, self.p, self.players, 0, .01, .01)
      self.assertAlmostEqual(b.rub_speed.target, rub_multiplier(500 * smoothstep(6 / 11)))
      self.assertGreater(b.curve_rate * sign, 0)
      b.rub_speed.advance(.1)
      b.x, b.y = 948, 350
      collide_player(b, self.q, self.players, 0, .01, .01)
      self.assertEqual(b.rub_speed.target, 1)
      self.assertGreater(b.rub_speed.multiplier, 1)

  def test_slow_rub_never_accumulates_speed(self):
    for count in (1, 60, 144):
      speed = RubSpeed()
      speed.hit(1)
      for _ in range(count):
        speed.sample(1, 75, 75, 1, 1)
      speed.release(1)
      self.assertAlmostEqual(speed.target, 1.014)

  def test_long_forward_press_can_spin_without_boost(self):
    b = self.b
    b.x, b.y, b.vx, b.vy = 252, 350, 0, 0
    self.p.vx, self.p.vy = 360, 100
    for _ in range(30):
      collide_player(b, self.p, self.players, 0, 1/60, 1/60)
    b.x = 300
    collide_player(b, self.p, self.players, 0, 1/60, 1/60)
    self.assertGreater(b.hit_count, 0)
    self.assertGreater(b.curve_rate, 0)
    self.assertEqual(b.rub_speed.target, 1)

  def test_brief_diagonal_sweep_and_glancing_contact(self):
    for scale in (1, 1.5):
      for sign in (-1, 1):
        speed = RubSpeed()
        speed.hit(2)
        speed.sample(2, sign * 650 * scale, 750 * scale, 1, scale)
        speed.sample(2, 0, 750 * scale, 1, scale)
        speed.release(2)
        self.assertEqual(speed.target, 1.2)
        speed.hit(2)
        speed.sample(2, 750 * scale, 750 * scale, 0.1, scale)
        speed.release(2)
        self.assertLess(speed.target, 1.01)

  def test_smash_walls_and_reset(self):
    b = self.b
    b.rub_speed.hit(1)
    b.rub_speed.sample(1, 750, 750, 1, 1)
    b.rub_speed.release(1)
    b.activate_smash(1)
    b.update(.10, *self.players)
    self.assertAlmostEqual(math.hypot(b.vx, b.vy), 2.4 * b.normal_speed)
    b.y = b.geometry.field_top
    resolve_vertical_boundary(b)
    self.assertEqual(b.rub_speed.target, 1.2)
    b.x = b.geometry.field_right
    resolve_horizontal_boundary(b, self.players, *self.players)
    self.assertEqual(b.rub_speed.target, 1)
    self.assertFalse(b.is_smashed)
    b.reset()
    self.assertEqual(b.flight_speed, b.normal_speed)

  def test_equal_distance_keeps_spin_angle(self):
    for b, factor in ((self.b, 1), (Ball(None), 1.2)):
      b.rub_speed.multiplier = factor
      b.vx, b.vy = 400 * factor, 0
      b.curve_rate = 0.9
      apply_ball_spin(b, .8 / factor)
      self.assertAlmostEqual(math.atan2(b.vy, b.vx), math.atan2(self.b.vy, self.b.vx))
