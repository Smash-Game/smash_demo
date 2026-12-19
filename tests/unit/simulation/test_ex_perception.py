import unittest

from smash_demo.shared.rules.ball import SPIN_DELAY_DISTANCE
from smash_demo.shared.simulation import Ball
from smash_demo.shared.simulation.cpu_ex.counter import estimate
from smash_demo.shared.simulation.cpu_ex.player import ExPlayer
from smash_demo.shared.simulation.cpu_ex.rally import attack_return
from smash_demo.shared.simulation.cpu_ex.timing import smash_lane


class ExPerceptionTests(unittest.TestCase):
  def setUp(self):
    def cpu(pid, x):
      return ExPlayer(pid, x, 350, None, {}, [], None, True,
                      ["Giant", "Speed", "Power"], enemy=None, seed=pid)
    self.p, self.e = cpu(1, 300), cpu(2, 900)
    self.p.enemy, self.e.enemy = self.e, self.p
    self.b = Ball(None)
    self.b.x, self.b.y, self.b.vx, self.b.vy = 600, 350, 500, 0

  def test_delayed_spin_and_smash_do_not_change_ball(self):
    b = self.b
    b.curve_rate = 1
    b.spin_distance = SPIN_DELAY_DISTANCE + 20
    b.activate_smash(self.e.pid)
    for _ in range(4):
      view = self.p.perception.observe(b, self.e)
      self.assertFalse(view.is_smashed)
      self.assertEqual(view.curve_rate, 0)
      self.assertLess(view.vx, 530)
    view = self.p.perception.observe(b, self.e)
    self.assertTrue(view.is_smashed)
    self.assertGreater(view.curve_rate, 0)
    self.assertEqual((b.vx, b.vy, b.curve_rate), (1000, 0, 1))

  def test_reversal(self):
    delay = self.p.perception.movement_delay
    self.assertEqual([delay(i, dy) for i, dy in enumerate([60, -60, -50, -45, -40])],
                     [0, 3, 2, 1, 0])

  def test_lane_and_break_exception(self):
    self.assertFalse(smash_lane(self.p, self.e, self.b))
    self.e.stamina = 4
    self.assertTrue(smash_lane(self.p, self.e, self.b))
    self.e.break_timer = 3
    self.assertFalse(smash_lane(self.p, self.e, self.b))
    self.assertIsNotNone(estimate(self.e, self.p, self.b, 0.15))
    self.e.y = 190
    self.assertTrue(smash_lane(self.p, self.e, self.b))

  def test_no_smash_into_healthy_defender(self):
    self.p.sp = 100
    for _ in range(20):
      self.p.update(1/60, None, self.b)
    self.assertEqual(self.p.sp, 100)
    self.assertFalse(self.b.is_smashed)

  def test_broken_core_avoidance_on_both_sides(self):
    for p, e, d in ((self.p, self.e, 1), (self.e, self.p, -1)):
      p.break_timer, e.break_timer = 0, 3
      self.b.vx = -d * 400
      dx, dy = attack_return(p, e, self.b, d * 100, 0)
      self.assertNotEqual(dy, 0)
      self.assertGreater(dx * d, 0)
