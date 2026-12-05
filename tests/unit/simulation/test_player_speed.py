"""Checks normal ball and player speed progression."""
import unittest

import game_logic as game


class PlayerSpeedTests(unittest.TestCase):
  def test_player_stays_ahead_while_margin_shrinks(self):
    p1 = game.Player(1, 200, 350, (0, 0, 0), {}, [], None)
    p2 = game.Player(2, 1000, 350, (0, 0, 0), {}, [], None)
    ball = game.Ball(None)
    previous_margin = float("inf")
    for growth in (0, 1, 50, 100, 200, 270):
      ball.elapsed = growth / game.BALL_SPEED_PER_SECOND
      ball.update(0.0, p1, p2)
      margin = p1.base_speed - ball.normal_speed
      self.assertGreater(margin, 0)
      self.assertLess(margin, previous_margin)
      self.assertAlmostEqual(p1.base_speed, p2.base_speed)
      previous_margin = margin

  def test_early_growth_matches_previous_rate(self):
    p1 = game.Player(1, 200, 350, (0, 0, 0), {}, [], None)
    p2 = game.Player(2, 1000, 350, (0, 0, 0), {}, [], None)
    ball = game.Ball(None)
    ball.elapsed = 10 / game.BALL_SPEED_PER_SECOND
    ball.update(0.0, p1, p2)
    previous_speed = game.BALL_BASE_SPEED + game.PLAYER_SPEED_MARGIN + 10 * game.PLAYER_SPEED_GROWTH_RATIO
    self.assertLess(abs(p1.base_speed - previous_speed), 0.3)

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
