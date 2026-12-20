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
      self.assertEqual(dx, 0)
      self.assertGreater(abs(dy), b.radius+p.radius)
      b.vx *= -1
      self.assertEqual(recover(p,b)[0],0)
      b.vx = -60*d
      p.y = 450
      dx, dy = recover(p,b)
      self.assertLess(dx*d,0)
      self.assertEqual(dy,0)
      b.x = p.x+180*d
      self.assertIsNone(recover(p,b))
