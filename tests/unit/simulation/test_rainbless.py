"""Rainblessのサブスキル。"""
import unittest

import game_logic as game


class RainblessTests(unittest.TestCase):
  def test_sub_heals_and_adds_shield_within_max_hp(self):
    for hp, expected_hp, expected_shield in ((60, 75, 15), (100, 115, 5)):
      with self.subTest(hp=hp):
        player = game.Player(1, 200, 350, (0, 0, 0), {}, [], None,
                             fixed_team=['Rainbless', 'Speed', 'Power'])
        player.hp = hp
        player.use_skill(0, game.Ball(None))
        self.assertEqual(player.hp, expected_hp)
        self.assertEqual(player.shield_amount, expected_shield)
