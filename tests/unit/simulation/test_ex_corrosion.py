"""EX recognizes max-HP corrosion and can prioritize an early zone exit."""
import unittest
from unittest.mock import patch

from smash_demo.shared.simulation import Ball,Player
from smash_demo.shared.simulation.cpu_ex.player import ExPlayer
from smash_demo.shared.simulation.cpu_ex.corrosion import urgency,escape_smash,cap_loss
from smash_demo.shared.simulation.cpu_ex.strategy import plan
from smash_demo.shared.simulation.cpu_ex import timing


class ExCorrosionTests(unittest.TestCase):
  def scenario(self,pid):
    d=1 if pid==1 else -1
    p=ExPlayer(pid,600-400*d,350,None,{},[],None,True,
               ['Power','Giant','Rainbless'],enemy=None,seed=1)
    e=Player(3-pid,600+400*d,350,None,{},[],None,False,
             ['Power','Giant','Speed'])
    p.enemy=e
    b=Ball(None)
    b.x,b.y,b.vx,b.vy=600-140*d,350,-290*d,0
    return p,e,b,d

  def test_own_zone_near_corrosion_promotes_earlier_interception(self):
    for pid in (1,2):
      p,e,b,d=self.scenario(pid)
      base=plan(p,e,b,.15)
      b.zone_hold_time[pid-1]=5
      self.assertGreater(urgency(b,pid),0)
      self.assertGreater(plan(p,e,b,.15)[0]*d,base[0]*d)
      self.assertEqual(urgency(b,3-pid),0)
      b.vx=290*d
      self.assertEqual(urgency(b,pid),0) # Exit before the threshold.

  def test_enemy_corrosion_promotes_pressure_only_with_stamina(self):
    for pid in (1,2):
      p,e,b,d=self.scenario(pid)
      b.x,b.vx=600+200*d,290*d
      base=plan(p,e,b,.15)
      b.zone_hold_time[e.side-1]=5
      self.assertGreater(plan(p,e,b,.15)[0]*d,base[0]*d)
      p.stamina=8
      move=plan(p,e,b,.15)
      b.zone_hold_time[e.side-1]=0
      self.assertEqual(move,plan(p,e,b,.15))

  def test_delayed_smash_can_escape_corrosion_without_attack_lane(self):
    for pid in (1,2):
      p,e,b,d=self.scenario(pid)
      b.x,b.vx,b.last_touch_pid=600-400*d,200*d,pid
      b.zone_hold_time[pid-1]=4.6
      p.sp=50
      self.assertTrue(escape_smash(p,b,p.choice/60))
      p.requests=[]
      with patch.object(timing,"smash_lane",return_value=False):
        timing.decide(p,e,b)
        self.assertIn(3,p.requests)
        p.observation=b
        p.queue[0]=[(0,None,[3],None,None,None)]
        p._think(1/60,b)
      self.assertTrue(b.is_smashed)
      self.assertEqual(p.sp,0)

  def test_safe_exit_never_spends_smash_and_corrosion_estimate(self):
    p,e,b,d=self.scenario(1)
    p.sp=50
    b.last_touch_pid=p.pid
    b.vx=400
    b.zone_hold_time[0]=5.2
    self.assertFalse(escape_smash(p,b,.2))
    self.assertAlmostEqual(cap_loss(5,1),24)
    self.assertAlmostEqual(cap_loss(6,1),8)
    self.assertEqual(cap_loss(4,.5),0)

  def test_zone_timer_is_snapshotted_not_live_reference(self):
    p,e,b,d=self.scenario(1)
    b.zone_hold_time[0]=4.9
    view=p.perception.observe(b,e)
    b.zone_hold_time[0]=0
    self.assertEqual(view.zone_hold_time,(4.9,0))


if __name__=="__main__":
  unittest.main()
