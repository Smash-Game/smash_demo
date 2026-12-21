"""EX must not roll the Shrine Maiden sub without a valuable window."""
import unittest

from smash_demo.shared.simulation import Ball
from smash_demo.shared.simulation.cpu_ex import timing
from smash_demo.shared.simulation.cpu_ex.player import ExPlayer


class ExMikoTests(unittest.TestCase):
  def setUp(self):
    self.p = ExPlayer(1,300,350,None,{},[],None,True,
                      ["Giant","Shrine Maiden","Speed"],enemy=None,seed=1)
    self.e = ExPlayer(2,900,350,None,{},[],None,True,
                      ["Giant","Speed","Power"],enemy=self.p,seed=2)
    self.p.enemy = self.e
    self.b = Ball(None)

  def test_neutral_rally_and_first_return_preserve_uses(self):
    self.b.x,self.b.y,self.b.vx,self.b.vy = 420,350,-400,0
    self.p.requests = []
    timing.decide(self.p,self.e,self.b)
    self.assertNotIn(1,self.p.requests)
    self.b.x,self.b.vx = 740,400
    self.p.requests = []
    timing.decide(self.p,self.e,self.b)
    self.assertNotIn(1,self.p.requests)

  def test_heal_value_depends_on_possible_blessing(self):
    self.p.hp = self.p.max_hp*.3
    self.assertGreater(timing.miko_priority(self.p,self.e,self.b,0),0)
    self.p.miko_last_sub = 2
    self.assertEqual(timing.miko_priority(self.p,self.e,self.b,0),0)
    self.p.miko_last_sub = 1
    self.assertGreater(timing.miko_priority(self.p,self.e,self.b,0),0)
    self.p.miko_timers[2] = 6
    self.assertEqual(timing.miko_priority(self.p,self.e,self.b,0),0)

  def test_attack_that_can_finish_enemy_is_worth_a_roll(self):
    self.b.x,self.b.y,self.b.vx,self.b.vy = 1080,350,400,0
    self.b.last_touch_pid = self.p.pid
    self.e.hp = 32
    self.assertGreater(timing.miko_priority(self.p,self.e,self.b,0),0)
    self.p.miko_last_sub = 0
    self.assertEqual(timing.miko_priority(self.p,self.e,self.b,0),0)

  def test_delayed_request_rechecks_neutral_state(self):
    p = self.p
    p.observation = self.b
    p.queue[0] = [(0,None,[1],None,None,None)]
    before = p.basic_uses[1]
    p._think(1/60,self.b)
    self.assertEqual(p.basic_uses[1],before)
    self.assertIsNone(p.miko_last_sub)
