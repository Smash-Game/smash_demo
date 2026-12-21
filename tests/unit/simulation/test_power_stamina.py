"""Power's added stamina damage is independent of normal and smash costs."""
import unittest
from smash_demo.shared.simulation import Ball,Player
from smash_demo.shared.simulation.collision import collide_player
from smash_demo.shared.rules.skills import POWER_EXTRA_STAMINA_DMG
from smash_demo.shared.rules.player import STAMINA_COST_ON_HIT,SMASH_EXTRA_STAMINA_COST,AURA_STAMINA_COST_PER_SEC

class PowerStaminaTests(unittest.TestCase):
  def test_extra_cost_is_four_for_both_sides_and_smash(self):
    self.assertEqual(POWER_EXTRA_STAMINA_DMG,4)
    for pid in (1,2):
      for powered in (False,True):
        for smashed in (False,True):
          d=1 if pid==1 else -1
          target=Player(pid,600-350*d,350,None,{},[],None,False,['Giant','Speed','Rainbless'])
          enemy=Player(3-pid,600+350*d,350,None,{},[],None,False,['Giant','Speed','Power'])
          b=Ball(None)
          b.x,b.y,b.vx,b.vy=target.x+54*d,target.y,-290*d,0
          if powered: enemy.power_timer=2
          if smashed: b.activate_smash(enemy.pid)
          start=target.stamina
          collide_player(b,target,(target,enemy),0,.01,.01)
          expected=STAMINA_COST_ON_HIT+POWER_EXTRA_STAMINA_DMG*powered+SMASH_EXTRA_STAMINA_COST*smashed+AURA_STAMINA_COST_PER_SEC*.01
          self.assertAlmostEqual(start-target.stamina,expected)
          self.assertGreater(b.vx*d,0)
