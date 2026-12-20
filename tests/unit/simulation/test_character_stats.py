"""メインキャラクターの基本戦闘ステータス。"""
import unittest
from unittest.mock import patch

from smash_demo.shared.rules.characters import CHARACTERS, CHARACTER_STATS, CharacterStats
from smash_demo.shared.simulation.player_sim import Player
from smash_demo.shared.simulation.ball_physics import Ball
from smash_demo.shared.simulation.ball_tick import prepare_ball_tick
from smash_demo.shared.simulation.player_stamina import advance_stamina
from smash_demo.client.prediction.interpolator import apply_online_snapshot
from smash_demo.shared.protocol.codec import encode_message, decode_message
from tests.unit.protocol.test_protocol import sample_snapshot


def player(team=None):
  return Player(1, 200, 350, (0, 0, 0), {}, [], None, fixed_team=team)


class CharacterStatsTests(unittest.TestCase):
  def test_all_main_characters_use_their_configured_base_values(self):
    self.assertEqual(set(CHARACTER_STATS), set(CHARACTERS))
    for character in CHARACTERS:
      with self.subTest(character=character):
        subs = [name for name in CHARACTERS if name != character][:2]
        p = player([*subs, character])
        stats = CHARACTER_STATS[character]
        expected = (stats.atk, stats.defense, stats.mag)
        self.assertEqual((p.current_atk, p.current_def, p.current_mag), expected)

  def test_main_definition_is_used_independently_and_buffs_are_added(self):
    with patch.dict(CHARACTER_STATS, {'Speed': CharacterStats(31, 12, 17)}):
      p = player(['Shrine Maiden', 'Power', 'Speed'])
      p.miko_timers[:2] = [1, 1]
      self.assertEqual((p.current_atk, p.current_def, p.current_mag), (41, 22, 17))
      self.assertEqual(player().current_atk, 20)
      self.assertEqual(player(['Speed', 'Shrine Maiden', 'Power']).current_atk, 22)

  def test_hp_stamina_and_speed_use_the_main_character_definition(self):
    with patch.dict(CHARACTER_STATS, {'Speed': CharacterStats(20, 10, 10, 180, 80, 410)}):
      p = player(['Shrine Maiden', 'Power', 'Speed'])
      self.assertEqual((p.hp, p.max_hp, p.stamina, p.max_stamina, p.base_speed),
                       (180, 180, 80, 80, 410))
      p.hp = 100
      p.restore_hp(200)
      self.assertEqual(p.hp, 180)
      p.stamina = 0
      advance_stamina(p, 1, 0)
      self.assertAlmostEqual(p.stamina, 6.4)
      prepare_ball_tick(Ball(None), 0, [p])
      self.assertAlmostEqual(p.base_speed, 410)

  def test_online_snapshot_accepts_and_applies_character_hp(self):
    with patch.dict(CHARACTER_STATS, {'Haste': CharacterStats(20, 10, 10, 180, 80, 410)}):
      message = sample_snapshot()
      message.payload['players'][0].update(hp=180.0, max_hp=180.0, stamina=80.0)
      decoded = decode_message(encode_message(message))
      local = player(['Speed', 'Power', 'Shrine Maiden'])
      apply_online_snapshot([local], Ball(None), {'players': decoded.payload['players']})
      self.assertEqual((local.hp, local.max_hp, local.initial_max_hp, local.max_stamina),
                       (180, 180, 180, 80))

  def test_attack_defense_and_low_mag_affect_smash_damage_and_sync(self):
    stats = {'Speed': CharacterStats(30, 10, 4),
             'Power': CharacterStats(20, 15, 10)}
    with patch.dict(CHARACTER_STATS, stats):
      attacker = player(['Shrine Maiden', 'Power', 'Speed'])
      defender = Player(2, 1000, 350, (0, 0, 0), {}, [], None,
                        fixed_team=['Speed', 'Shrine Maiden', 'Power'])
      ball = Ball(None)
      ball.activate_smash(attacker.pid, attacker.current_mag)
      self.assertEqual(ball.smash_mag_bonus, -6)
      ball._damage_castle(defender, attacker)
      self.assertEqual(defender.hp, 120 - 61)

      message = sample_snapshot()
      message.payload['ball']['smash_mag_bonus'] = -6.0
      decoded = decode_message(encode_message(message))
      self.assertEqual(decoded.payload['ball']['smash_mag_bonus'], -6)


if __name__ == '__main__':
  unittest.main()
