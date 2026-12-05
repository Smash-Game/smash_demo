"""CPU decisions for attack skills when the ball is deep in the enemy area."""
import unittest
from unittest.mock import patch

import game_logic as game
from smash_demo.shared.simulation import cpu_ai


class CpuAttackSkillsTests(unittest.TestCase):
  def decide(self, level, side, skill, ball_x):
    x = 200 if side == 1 else 1000
    cpu = game.Player(side, x, 350, (0, 0, 0), {}, [], None, is_cpu=True,
                      fixed_team=[skill, "Speed", "Giant"])
    cpu.cpu_level = level
    cpu.cpu_skill_think_timer = 0
    ball = game.Ball(None)
    ball.x, ball.y = ball_x, 350
    with patch.object(cpu_ai.random, "random", return_value=0.99), \
         patch.object(cpu_ai.random, "uniform", return_value=0.0):
      cpu._cpu_update_skills(0.01, ball)
    return cpu, ball

  def test_high_level_cpu_uses_power_in_enemy_deep_area_on_both_sides(self):
    for side, deep, outside in ((1, 930, 900), (2, 270, 300)):
      for level in (3, 4):
        with self.subTest(side=side, level=level):
          cpu, _ = self.decide(level, side, "Power", deep)
          self.assertGreater(cpu.basic_power_timer, 0)
          cpu, _ = self.decide(level, side, "Power", outside)
          self.assertEqual(cpu.basic_power_timer, 0)

  def test_low_level_cpu_does_not_gain_deep_area_trigger(self):
    for level in (1, 2):
      cpu, _ = self.decide(level, 2, "Power", 270)
      self.assertEqual(cpu.basic_power_timer, 0)

  def test_high_level_cpu_can_use_booom_basic_in_enemy_deep_area(self):
    cpu, ball = self.decide(4, 2, "Booom", 270)
    self.assertEqual(ball.booom_basic_events, [cpu.side])


if __name__ == "__main__":
  unittest.main()
