"""Speed main commits only to a feasible sweep or a necessary save."""
import unittest
from smash_demo.shared.simulation import Ball
from smash_demo.shared.simulation.cpu_ex.burst import target
from smash_demo.shared.simulation.cpu_ex.player import ExPlayer


class SpeedIntentTests(unittest.TestCase):
  def setUp(self):
    def player(pid,x):
      return ExPlayer(pid,x,350,None,{},[],None,True,
                      ["Giant","Power","Speed"],enemy=None,seed=pid)
    self.p, self.e = player(1,300), player(2,900)
    self.p.enemy = self.e
    self.b = Ball(None)
    self.b.x, self.b.y, self.b.vx, self.b.vy = 425,350,-400,0

  def test_attack_needs_stock_and_offset(self):
    p,e,b = self.p,self.e,self.b
    self.assertIsNone(target(p,e,b,"spin"))
    p.sp = 50
    self.assertGreater(target(p,e,b,"spin")[1], p.y)
    e.y = 200
    self.assertLess(target(p,e,b,"spin")[1], p.y)
    b.vx = 400
    self.assertIsNone(target(p,e,b,"spin"))

  def test_save_only_when_needed_and_reachable(self):
    p,e,b = self.p,self.e,self.b
    self.assertIsNone(target(p,e,b,"save"))
    b.y, b.vx = 545,-650
    b.x = 460
    self.assertIsNotNone(target(p,e,b,"save"))
    b.x = 310
    self.assertIsNone(target(p,e,b,"save"))

  def test_stale_defensive_command(self):
    p,b=self.p,self.b
    b.vx=400
    p.observation=b
    p.queue[0]=[(0,None,[2],None,"save",None)]
    p._think(1/60,b)
    self.assertEqual(p.slot_cooldowns[2],0)
