"""Giantのオーラ範囲と効果終了。"""
import unittest

import game_logic as game


class GiantTests(unittest.TestCase):
  def test_sub_recovers_stamina_and_respects_maximum(self):
    for doubles, expected in ((False, 17.5), (True, 17.5 * 2 / 3)):
      with self.subTest(doubles=doubles):
        player = game.Player(1, 200, 350, (0, 0, 0), {}, [], None,
                             fixed_team=['Giant', 'Speed', 'Power'])
        player.doubles = doubles
        player.stamina = 0
        player.use_skill(0, game.Ball(None))
        self.assertAlmostEqual(player.stamina, expected)
        player.slot_cooldowns[0] = player.slot_cooldowns[1] = 0
        player.stamina = player.max_stamina - 1
        player.use_skill(0, game.Ball(None))
        self.assertEqual(player.stamina, player.max_stamina)

  def test_sub_recovery_is_fixed_when_maximum_stamina_increases(self):
    player = game.Player(1, 200, 350, (0, 0, 0), {}, [], None,
                         fixed_team=['Giant', 'Speed', 'Grim Reaper'])
    player.blood_points = 100
    player.grim_active = True
    self.assertGreater(player.max_stamina, 50)
    player.stamina = 0
    player.use_skill(0, game.Ball(None))
    self.assertEqual(player.stamina, 17.5)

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
        self.assertEqual(player.radius, round(game.PLAYER_RADIUS * 3.3))
        self.assertEqual(player.core_radius, core_radius)
        player.update(3.98, None, ball, move_override=(0, 0))
        self.assertEqual(player.radius, round(game.PLAYER_RADIUS * 3.3))
        player.update(0.02, None, ball, move_override=(0, 0))
        self.assertEqual(player.radius, game.PLAYER_RADIUS)
        self.assertEqual(player.core_radius, core_radius)

  def test_main_cooldowns_giant_sixteen_power_fourteen(self):
    for doubles in (False, True):
      for skill, cooldown in (('Giant', 16), ('Power', 14)):
        with self.subTest(doubles=doubles, skill=skill):
          player = game.Player(1, 200, 350, (0, 0, 0), {}, [], None,
                               fixed_team=['Speed', 'Haste', skill])
          player.doubles = doubles
          ball = game.Ball(None)
          player.use_skill(2, ball)
          self.assertEqual(player.slot_cooldowns[2], cooldown)
          player.update(cooldown - 0.1, None, ball, move_override=(0, 0))
          self.assertGreater(player.slot_cooldowns[2], 0)
          player.update(0.2, None, ball, move_override=(0, 0))
          self.assertEqual(player.slot_cooldowns[2], 0)


if __name__ == '__main__':
  unittest.main()
