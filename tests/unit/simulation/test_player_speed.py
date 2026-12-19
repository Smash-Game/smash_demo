"""通常のボールとプレイヤーの速度成長の確認。"""
import unittest

import game_logic as game


class PlayerSpeedTests(unittest.TestCase):
  def test_margin_reverses_as_speed_grows(self):
    p1 = game.Player(1, 200, 350, (0, 0, 0), {}, [], None)
    p2 = game.Player(2, 1000, 350, (0, 0, 0), {}, [], None)
    ball = game.Ball(None)
    previous_margin = float("inf")
    for growth in (0, 1, 50, 100, 200, 270, 400, 439, 440, 800):
      ball.elapsed = growth / game.BALL_SPEED_PER_SECOND
      ball.update(0.0, p1, p2)
      margin = p1.base_speed - ball.normal_speed
      self.assertEqual(margin > 0, growth < 439.445)
      self.assertLess(margin, previous_margin)
      self.assertAlmostEqual(p1.base_speed, p2.base_speed)
      previous_margin = margin

  def test_ball_speed_keeps_growing_past_former_cap(self):
    ball = game.Ball(None, scale=1.5, level_growth=2.0)
    ball.elapsed = 400
    ball.speed_hit_credit = 20
    expected = (game.BALL_BASE_SPEED + (400 * game.BALL_SPEED_PER_SECOND
                + 20 * game.BALL_SPEED_PER_HIT) * 2.0) * 1.5
    self.assertGreater(expected, 560 * ball.scale)
    self.assertAlmostEqual(ball.normal_speed, expected)
    ball.elapsed += 10
    self.assertGreater(ball.normal_speed, expected)

  def test_early_growth_matches_previous_rate(self):
    p1 = game.Player(1, 200, 350, (0, 0, 0), {}, [], None)
    p2 = game.Player(2, 1000, 350, (0, 0, 0), {}, [], None)
    ball = game.Ball(None)
    ball.elapsed = 10 / game.BALL_SPEED_PER_SECOND
    ball.update(0.0, p1, p2)
    previous_speed = game.BALL_BASE_SPEED + game.PLAYER_SPEED_MARGIN + 10 * game.PLAYER_SPEED_GROWTH_RATIO
    self.assertLess(abs(p1.base_speed - previous_speed), 0.3)

  def test_speed_margin_shrinks_more_slowly(self):
    p1 = game.Player(1, 200, 350, (0, 0, 0), {}, [], None)
    p2 = game.Player(2, 1000, 350, (0, 0, 0), {}, [], None)
    ball = game.Ball(None)
    ball.elapsed = 200 / game.BALL_SPEED_PER_SECOND
    ball.update(0.0, p1, p2)
    self.assertAlmostEqual(p1.base_speed - ball.normal_speed, 32.783679, places=5)

  def test_speed_margin_approaches_minus_forty(self):
    p1 = game.Player(1, 200, 350, (0, 0, 0), {}, [], None)
    p2 = game.Player(2, 1000, 350, (0, 0, 0), {}, [], None)
    ball = game.Ball(None)
    ball.elapsed = 10000 / game.BALL_SPEED_PER_SECOND
    ball.update(0.0, p1, p2)
    self.assertAlmostEqual(p1.base_speed - ball.normal_speed, -40.0, places=5)

  def test_ball_base_damage_grows_for_each_100_ball_speed_increase(self):
    p1 = game.Player(1, 200, 350, (0, 0, 0), {}, [], None)
    p2 = game.Player(2, 1000, 350, (0, 0, 0), {}, [], None)
    ball = game.Ball(None, scale=1.5, level_growth=2.0)
    ball.elapsed = 50
    for hit_credit, expected in ((4.4, 0), (4.5, 1), (20, 2)):
      with self.subTest(hit_credit=hit_credit):
        ball.speed_hit_credit = hit_credit
        ball.update(0.0, p1, p2)
        self.assertEqual(ball.game_level, expected)
        self.assertEqual(ball.base_damage, 20 + expected)
        self.assertEqual(p1.current_atk, 20)
        self.assertEqual(p2.current_atk, 20)

  def test_progress_and_level_ignore_smash_speed(self):
    ball = game.Ball(None)
    self.assertEqual(ball.progress, 0)
    self.assertEqual(ball.game_level, 0)
    ball.elapsed = 100 / game.BALL_SPEED_PER_SECOND
    self.assertAlmostEqual(ball.progress, 100)
    ball.activate_smash(1)
    self.assertAlmostEqual(ball.progress, 100)
    self.assertEqual(ball.game_level, 1)

  def test_dash_distance_increases_with_movement_speed(self):
    ball = game.Ball(None)
    for base_speed, buff, expected_distance in ((370, False, 135),
                                                 (555, False, 168.75),
                                                 (370, True, 202.5)):
      with self.subTest(base_speed=base_speed, buff=buff):
        player = game.Player(1, 200, 350, (0, 0, 0), {}, [], None,
                             fixed_team=["Speed", "Power", "Haste"])
        player.base_speed = base_speed
        player.speed_timer = 4.0 if buff else 0.0
        player.move_input = (1, 0)
        player.use_skill(0, ball)
        player.update(game.DASH_DURATION, None, ball, move_override=(1, 0))
        self.assertAlmostEqual(player.x - 200, expected_distance)


if __name__ == "__main__":
  unittest.main()
