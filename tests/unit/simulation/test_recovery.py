import unittest
from smash_demo.shared.simulation import Ball
from smash_demo.shared.simulation.cpu_ex.player import ExPlayer
from smash_demo.shared.simulation.cpu_ex.recovery import recover


class RecoveryTests(unittest.TestCase):
  def test_mirrored_detour_and_clearance(self):
    for pid, d in ((1, 1), (2, -1)):
      p = ExPlayer(pid, 600-350*d, 350, None, {}, [], None, True,
                   ['Power','Speed','Giant'], enemy=None, seed=1)
      p.motor = 9
      b = Ball(None)
      b.x, b.y, b.vx, b.vy = p.x-30*d, 350, -500*d, 0
      dx, dy = recover(p,b)
      self.assertLessEqual(dx*d, 0)
      self.assertGreater(abs(dy), 0)
      b.vx *= -1
      self.assertLessEqual(recover(p,b)[0]*d, 0)
      b.vx = -60*d
      p.y = 450
      dx, dy = recover(p,b)
      self.assertLess(dx*d,0)
      self.assertEqual(dy,0)
      b.x = p.x+180*d
      self.assertIsNone(recover(p,b))

  def test_keep_side_across_rebound_until_fully_clear(self):
    for pid, d in ((1, 1), (2, -1)):
      p = ExPlayer(pid, 600-350*d, 350, None, {}, [], None, True,
                   ['Power','Speed','Giant'], enemy=None, seed=1)
      b = Ball(None)
      b.x, b.y, b.vx, b.vy = p.x-40*d, 349, -400*d, 0
      for y in (349, 351, 348, 352):
        b.y = y
        self.assertGreater(recover(p,b)[1], 0)
      p.y = 430
      b.vx = 400*d
      b.x = p.x + 10*d
      self.assertLess(recover(p,b)[0]*d, 0)
      b.x = p.x + (p.radius+b.radius)*d
      self.assertIsNone(recover(p,b))
      self.assertIsNone(p.recovery_route)

  def test_diagonal_approach_uses_free_side(self):
    for vy in (100, -100):
      p = ExPlayer(1, 250, 350, None, {}, [], None, True,
                   ['Power','Speed','Giant'], enemy=None, seed=1)
      b = Ball(None)
      b.x, b.y, b.vx, b.vy = 220, 350, -90, vy
      dx, dy = recover(p,b)
      self.assertLess(dx, 0)
      self.assertLess(dy*vy, 0)

  def test_observed_curve_and_rebounds(self):
    from smash_demo.shared.simulation.cpu_ex.strategy import path
    from smash_demo.shared.rules.ball import SPIN_DELAY_DISTANCE, SPIN_RAMP_DISTANCE
    b = Ball(None)
    b.x, b.y, b.vx, b.vy = 250, 350, -300, 0
    b.spin_distance = SPIN_DELAY_DISTANCE + SPIN_RAMP_DISTANCE
    b.curve_rate = .8
    self.assertLess(next(path(b, rebound=True))[2], b.y)
    b.curve_rate = 0
    b.x, b.y, b.vy = 94, 144, -200
    self.assertFalse(list(path(b)))
    pts = list(path(b, rebound=True))
    self.assertGreater(pts[1][1], pts[0][1])
    self.assertGreater(pts[1][2], pts[0][2])
