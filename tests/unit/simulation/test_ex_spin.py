"""EX offensive Speed requires a smash stock. Defensive saves stay available."""
import unittest
from unittest.mock import patch

from smash_demo.shared.rules.player import MAX_SP
from smash_demo.shared.simulation import Ball
from smash_demo.shared.simulation.cpu_ex import strategy, burst
from smash_demo.shared.simulation.cpu_ex.hybrid import hybrid
from smash_demo.shared.simulation.cpu_ex.player import ExPlayer


class ExSpinTests(unittest.TestCase):
  def setUp(self):
    def cpu(pid, x):
      return ExPlayer(pid, x, 350, None, {}, [], None, True,
                      ["Giant", "Speed", "Power"], enemy=None, seed=pid)
    self.p, self.e = cpu(1, 300), cpu(2, 900)
    self.p.enemy, self.e.enemy = self.e, self.p
    self.b = Ball(None)
    self.b.x, self.b.y, self.b.vx, self.b.vy = 500, 350, -300, 0
    self.p.confirm = 3

  def sweep(self):
    with patch.object(strategy, "path", return_value=[(.25, 425, 367), (.5, 350, 367)]):
      strategy.plan(self.p, self.e, self.b, .15)
    return self.p.action

  def test_stock_and_seal(self):
    self.p.sp = MAX_SP - 1
    self.assertIsNone(self.sweep())
    self.p.sp = MAX_SP
    self.assertEqual(self.sweep(), "spin")
    self.p.haste_smash_sealed = True
    self.assertIsNone(self.sweep())

  def test_active_main_can_keep_spinning(self):
    self.p.slots[:3] = ["Giant", "Power", "Speed"]
    self.b.x,self.b.y,self.b.vx = 500,300,-400
    hybrid(self.p,self.e,self.b,.15)
    self.assertIsNone(self.p.action)
    self.p.speed_timer = 1
    hybrid(self.p,self.e,self.b,.15)
    self.assertEqual(self.p.action,"spin")

  def test_main_sweep_validates_wall_stock_and_flight(self):
    self.p.slots[:3] = ["Giant", "Power", "Speed"]
    self.b.x,self.b.y,self.b.vx = 500,155,-400
    self.assertIsNone(burst.target(self.p,self.e,self.b,"spin"))
    self.p.sp = MAX_SP
    tx,ty,t = burst.target(self.p,self.e,self.b,"spin")
    self.assertGreaterEqual(ty,self.b.geometry.field_top+self.p.radius)
    self.assertLessEqual(ty,self.b.geometry.field_bottom-self.p.radius)
    self.assertGreater(t,0)
    self.assertLess(ty,self.p.y-50)
    # The same delayed command must be cancelled if the flight reverses.
    self.b.vx = 400
    self.assertIsNone(burst.target(self.p,self.e,self.b,"spin"))

  def test_sweep_has_follow_through(self):
    self.p.slots[:3] = ["Giant", "Power", "Speed"]
    self.p.sp = MAX_SP
    self.b.x,self.b.y,self.b.vx = 500,300,-400
    tx,ty,eta = burst.target(self.p,self.e,self.b,"spin")
    from math import hypot
    # Destination is beyond the path contact, so CPU has not stopped there.
    self.assertGreater(hypot(tx-self.p.x,ty-self.p.y),self.p.current_speed*2*eta+10)

  def test_queued_blink(self):
    for action, stock, expected in (("spin", 0, False), ("spin", MAX_SP, True), ("save", 0, True)):
      with self.subTest(action=action, stock=stock):
        self.setUp()
        p = self.p
        p.sp = stock
        p.observation = self.b
        p.queue[0] = [(0, None, [1], (1, 1), action, None)]
        p._think(1/60, self.b)
        self.assertEqual(p.dash_timer > 0, expected)
