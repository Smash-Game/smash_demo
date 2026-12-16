"""Giantのオーラ範囲と効果終了。"""
import unittest

import game_logic as game


class GiantTests(unittest.TestCase):
  def test_main_aura_is_three_and_half_times_radius_until_expiry(self):
    for doubles in (False, True):
      with self.subTest(doubles=doubles):
        player = game.Player(1, 200, 350, (0, 0, 0), {}, [], None,
                             fixed_team=['Power', 'Speed', 'Giant'])
        player.doubles = doubles
        ball = game.Ball(None)
        core_radius = player.core_radius
        player.use_skill(2, ball)
        player.update(0.01, None, ball, move_override=(0, 0))
        self.assertEqual(player.radius, round(game.PLAYER_RADIUS * 3.5))
        self.assertEqual(player.core_radius, core_radius)
        player.update(3.98, None, ball, move_override=(0, 0))
        self.assertEqual(player.radius, round(game.PLAYER_RADIUS * 3.5))
        player.update(0.02, None, ball, move_override=(0, 0))
        self.assertEqual(player.radius, game.PLAYER_RADIUS)
        self.assertEqual(player.core_radius, core_radius)

  def test_power_main_cooldown_is_twelve_seconds(self):
    for doubles in (False, True):
      with self.subTest(doubles=doubles):
        player = game.Player(1, 200, 350, (0, 0, 0), {}, [], None,
                             fixed_team=['Speed', 'Giant', 'Power'])
        player.doubles = doubles
        ball = game.Ball(None)
        player.use_skill(2, ball)
        self.assertEqual(player.slot_cooldowns[2], 12)
        player.update(11.9, None, ball, move_override=(0, 0))
        self.assertGreater(player.slot_cooldowns[2], 0)
        player.update(0.2, None, ball, move_override=(0, 0))
        self.assertEqual(player.slot_cooldowns[2], 0)


if __name__ == '__main__':
  unittest.main()
