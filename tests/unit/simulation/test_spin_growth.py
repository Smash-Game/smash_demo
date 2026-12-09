"""ゲームレベルによるスピン蓄積の変化。"""
import unittest

import game_logic as game
from smash_demo.shared.simulation.collision import collide_player


def rub_at_level(level):
  player = game.Player(1, 200, 350, (0, 0, 0), {}, [], None)
  opponent = game.Player(2, 1000, 350, (0, 0, 0), {}, [], None)
  ball = game.Ball(None)
  ball.elapsed = level * 100 / game.BALL_SPEED_PER_SECOND
  ball.x, ball.y = player.x + 52, player.y
  player.vx, player.vy = 0, 100
  ball.aura_locked[player.pid] = True
  collide_player(ball, player, (player, opponent), 0, 0.035, 0.035)
  accumulated = ball.rubbing[player.pid]
  ball.x = player.x + 60
  collide_player(ball, player, (player, opponent), 0, 0.035, 0.035)
  return accumulated, ball.curve_rate


class SpinGrowthTests(unittest.TestCase):
  def test_level_steps_increase_rubbing(self):
    baseline, _ = rub_at_level(0)
    for level, multiplier in ((2, 1.0), (3, 1.1), (4, 1.2),
                              (5, 1.3), (6, 1.4), (7, 1.5), (11, 1.9)):
      with self.subTest(level=level):
        accumulated, _ = rub_at_level(level)
        self.assertAlmostEqual(accumulated, baseline * multiplier)

  def test_growth_can_make_a_short_rub_trigger_spin(self):
    _, before = rub_at_level(2)
    _, after = rub_at_level(3)
    self.assertEqual(before, 0.0)
    self.assertGreater(after, 0.0)
