"""EX rift use for saves and stamina management."""
import unittest

from smash_demo.shared.simulation import Ball
from smash_demo.shared.simulation.cpu_ex.player import ExPlayer
from smash_demo.shared.simulation.cpu_ex.timing import slash


class ExHasteTests(unittest.TestCase):
  def setUp(self):
    def cpu(pid, x):
      return ExPlayer(pid, x, 350, None, {}, [], None, True,
                      ["Giant", "Speed", "Haste"], enemy=None, seed=pid)
    self.p, self.e = cpu(1, 300), cpu(2, 900)
    self.p.enemy, self.e.enemy = self.e, self.p
    self.p.haste_rift = [200, 350]
    self.b = Ball(None)
    self.b.x, self.b.y, self.b.vx, self.b.vy = 270, 350, -300, 0

  def test_routine_return_and_low_stamina(self):
    p, e, b = self.p, self.e, self.b
    self.assertFalse(slash(p, e, b, 0))
    p.stamina = 12
    self.assertTrue(slash(p, e, b, 0))
    b.vx = 300
    self.assertFalse(slash(p, e, b, 0))

  def test_smash_and_miss(self):
    p, e, b = self.p, self.e, self.b
    b.activate_smash(e.pid)
    self.assertTrue(slash(p, e, b, 0))
    b.y = 500
    self.assertFalse(slash(p, e, b, 0))

  def test_fast_rally_with_delay_on_both_sides(self):
    b = self.b
    for p, e, d in ((self.p, self.e, 1), (self.e, self.p, -1)):
      p.haste_rift = [600 - d * 400, 350]
      b.vx, b.x = -800 * d, 600 - d * 120
      self.assertTrue(slash(p, e, b, .2))
      self.assertFalse(slash(p, e, b, 0))

  def test_cancel_obsolete_queued_slash(self):
    p, b = self.p, self.b
    p.observation = b
    p.queue[0] = [(0, None, [2], None, None, None)]
    p._think(1/60, b)
    self.assertIsNone(p.haste_slash)
    self.assertEqual(p.haste_rift, [200, 350])
