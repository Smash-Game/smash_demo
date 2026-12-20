"""EX Drinker: attack, cover and alcohol budget."""
import unittest

from smash_demo.shared.simulation import Ball
from smash_demo.shared.simulation.cpu_ex.player import ExPlayer
from smash_demo.shared.simulation.cpu_ex.timing import drink_count, drink_window


class ExDrinkerTests(unittest.TestCase):
  def setUp(self):
    def cpu(pid, x):
      return ExPlayer(pid, x, 350, None, {}, [], None, True,
                      ["Giant", "Speed", "Drinker"], enemy=None, seed=pid)
    self.p, self.e = cpu(1, 300), cpu(2, 900)
    self.p.enemy, self.e.enemy = self.e, self.p
    self.b = Ball(None)
    self.b.x, self.b.y, self.b.vx, self.b.vy = 1000, 350, 400, 0
    self.b.last_touch_pid = 1

  def test_attack_before_goal_and_limit(self):
    p, e, b = self.p, self.e, self.b
    p.alcohol = 45
    self.assertTrue(drink_window(p, e, b, .2, False))
    p.alcohol = 46
    self.assertEqual(drink_count(p, e, b, False), 0)
    p.alcohol = 0
    p.last_drink_hit = b.hit_count
    self.assertFalse(drink_window(p, e, b, 0, False))

  def test_defense_requires_shield_room_and_risk(self):
    p, e, b = self.e, self.p, self.b
    self.assertFalse(drink_window(p, e, b, .2, False))
    p.hp -= 30
    self.assertTrue(drink_window(p, e, b, .2, False))
    b.x, b.vx = 800, 600
    self.assertFalse(drink_window(p, e, b, .2, False))
    b.y = 550
    self.assertTrue(drink_window(p, e, b, .2, False))

  def test_do_not_reserve_after_impact(self):
    self.b.x = 1100
    self.assertFalse(drink_window(self.p, self.e, self.b, .2, False))

  def test_finish_with_minimum_bottles(self):
    p, e, b = self.p, self.e, self.b
    base = b.base_damage + max(0, p.current_atk - e.current_def)
    for bonus, bottles in ((0, 0), (2, 1), (4, 2), (7, 3)):
      e.hp = base + bonus
      self.assertEqual(drink_count(p, e, b, False), bottles)
    p.alcohol = 75
    self.assertEqual(drink_count(p, e, b, False), 0)

  def test_three_bottle_save_and_cancel_on_return(self):
    p, e, b = self.e, self.p, self.b
    p.hp = 10
    b.x = 900
    b.activate_smash(e.pid, e.current_mag)
    self.assertEqual(drink_count(p, e, b, False), 3)
    p._drink(b, b, 0, 3, False)
    p.frame = 6
    b.vx *= -1
    p.observation = b
    p._think(1/60, b)
    self.assertIsNone(p.drink_follow)
    self.assertEqual(p.drinker_bottles, 2)
