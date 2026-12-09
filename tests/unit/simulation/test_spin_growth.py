"""ゲームレベルによるスピン蓄積の変化。"""
import unittest

import game_logic as game
from smash_demo.shared.simulation.collision import collide_player
from smash_demo.shared.simulation.ball_motion import apply_ball_spin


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
  def test_spin_delay_and_ramp_follow_distance(self):
    ball = game.Ball(None)
    ball.curve_rate = 1.0
    ball.vx, ball.vy = game.BALL_BASE_SPEED, 0.0
    apply_ball_spin(ball, 0.35)
    self.assertAlmostEqual(ball.spin_distance, game.SPIN_DELAY_DISTANCE)
    self.assertAlmostEqual(ball.vy, 0.0)
    apply_ball_spin(ball, 0.5)
    self.assertAlmostEqual(ball.spin_distance, game.SPIN_DELAY_DISTANCE + game.SPIN_RAMP_DISTANCE)
    self.assertGreater(ball.vy, 0.0)

  def test_smash_counts_half_distance_without_resetting_progress(self):
    ball = game.Ball(None)
    ball.curve_rate = 1.0
    ball.vx, ball.vy = 600, 0
    apply_ball_spin(ball, 0.1)
    self.assertAlmostEqual(ball.spin_distance, 60)
    ball.activate_smash(1)
    apply_ball_spin(ball, 0.1)
    self.assertAlmostEqual(ball.spin_distance, 120)
    ball.clear_smash()
    ball.vx, ball.vy = 600, 0
    apply_ball_spin(ball, 0.1)
    self.assertAlmostEqual(ball.spin_distance, 180)

  def test_distance_is_scaled_for_doubles(self):
    ball = game.Ball(None, scale=1.5)
    ball.curve_rate = 1.0
    ball.vx, ball.vy = 870, 0
    apply_ball_spin(ball, 0.1)
    self.assertAlmostEqual(ball.spin_distance, 58)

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
