import unittest

from smash_demo.shared.rules.characters import CHARACTER_STATS
from smash_demo.shared.rules.player import MAX_SMASH_STOCK, MAX_SP
from smash_demo.shared.simulation import Player


class MainUPRTests(unittest.TestCase):
  def test_upr_only_scales_actual_contact_spending(self):
    for name, stats in CHARACTER_STATS.items():
      with self.subTest(main=name):
        if name not in ("Rainbless", "Grim Reaper"):
          points = stats.atk + stats.defense + stats.mag + stats.max_hp / 5
          points += (stats.max_stamina - 50) / 2 + (stats.upr - 100) / 8
          self.assertEqual(points, 59 if name == "Poisoner" else 64)
        team = [c for c in CHARACTER_STATS if c != name][:2] + [name]
        p = Player(1, 200, 350, None, {}, [], None, fixed_team=team)
        self.assertEqual(p.current_speed, 370)
        p.consume_stamina(10)
        self.assertEqual(p.sp, 0)
        p.consume_stamina(5, ball_contact=True)
        self.assertAlmostEqual(p.sp, 5 * stats.upr / 100)
        p.sp = MAX_SP * MAX_SMASH_STOCK - 1
        p.consume_stamina(5, ball_contact=True)
        self.assertEqual(p.sp, MAX_SP * MAX_SMASH_STOCK)
        p.stamina = 2
        p.sp = 0
        p.consume_stamina(10, ball_contact=True)
        self.assertAlmostEqual(p.sp, 2 * stats.upr / 100)

  def test_main_skill_scaling(self):
    from smash_demo.shared.simulation import Ball
    ball = Ball(None)
    def build(main):
      return Player(1, 200, 350, None, {}, [], None, fixed_team=["Grim Reaper", "Haste", main])
    p = build("Speed")
    p.use_skill(2, ball)
    self.assertAlmostEqual(p.speed_timer, 3.0)
    self.assertAlmostEqual(p.slot_cooldowns[2], 10.0)
    self.assertEqual(p.current_speed, 740)
    p = build("Power")
    p.use_skill(2, ball)
    self.assertEqual(p.current_atk, 44)
    p.use_skill(0, ball)
    self.assertEqual(p.current_atk, 50)
    self.assertEqual(p.slot_cooldowns[2], 14)
