"""Rainblessのメインとサブの回復効果。"""
import unittest

from smash_demo.shared.simulation import Ball, Player
from smash_demo.shared.simulation.player_timers import advance_player_timers


class RainblessTests(unittest.TestCase):
  def test_main_heals_six_per_second_for_five_seconds(self):
    player = Player(1, 200, 350, None, {}, [], None,
                    fixed_team=['Power', 'Speed', 'Rainbless'])
    player.hp = 50
    player.use_skill(2, Ball(None))
    self.assertEqual(player.slot_cooldowns[2], 18)
    for dt, expected in ((1, 56), (3.5, 77), (1, 80), (1, 80)):
      advance_player_timers(player, dt)
      self.assertAlmostEqual(player.hp, expected)

  def test_sub_heals_and_adds_shield_within_max_hp(self):
    for hp, expected_hp, expected_shield in ((60, 70, 10), (100, 110, 10)):
      with self.subTest(hp=hp):
        player = Player(1, 200, 350, (0, 0, 0), {}, [], None,
                             fixed_team=['Rainbless', 'Speed', 'Power'])
        player.hp = hp
        player.use_skill(0, Ball(None))
        self.assertEqual(player.hp, expected_hp)
        self.assertEqual(player.shield_amount, expected_shield)
