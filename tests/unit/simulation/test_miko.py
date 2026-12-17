"""Mikoの加護・基礎ステータスとダメージ境界。"""
import unittest
from unittest.mock import patch

import game_logic as game
from smash_demo.shared.simulation.player_timers import advance_player_timers
from smash_demo.server.snapshot.snapshot_builder import SnapshotManager
from smash_demo.shared.protocol.codec import encode_message, decode_message
from tests.unit.protocol.test_protocol import sample_snapshot


def player(team, pid=1):
  return game.Player(pid, 200 if pid == 1 else 1000, 350, (0, 0, 0), {}, [], None, fixed_team=team)


class MikoTests(unittest.TestCase):
  def test_stats_depend_on_main_character(self):
    main = player(['Power', 'Speed', 'Shrine Maiden'])
    sub = player(['Shrine Maiden', 'Speed', 'Power'])
    self.assertEqual((main.current_atk, main.current_def, main.current_mag), (15, 7, 18))
    self.assertEqual((sub.current_atk, sub.current_def, sub.current_mag), (20, 10, 10))

  def test_main_uses_displayed_blessing_then_rolls_next(self):
    for blessing in range(3):
      with self.subTest(blessing=blessing):
        p = player(['Power', 'Speed', 'Shrine Maiden'])
        p.miko_next = blessing
        with patch('smash_demo.shared.simulation.abilities.miko.random.randrange', return_value=0):
          p.use_skill(2, game.Ball(None))
        self.assertEqual(p.miko_timers[blessing], 15)
        self.assertEqual(p.miko_next, 1 if blessing == 0 else 0)
        self.assertEqual(p.slot_cooldowns[2], 15)
        self.assertEqual(p.current_atk, 25 if blessing == 0 else 15)
        self.assertEqual(p.current_def, 17 if blessing == 1 else 7)

  def test_sub_roll_and_duration(self):
    for blessing in range(3):
      p = player(['Shrine Maiden', 'Speed', 'Power'])
      with patch('smash_demo.shared.simulation.abilities.miko.random.randrange', return_value=blessing):
        p.use_skill(0, game.Ball(None))
      self.assertEqual(p.miko_timers[blessing], 8)
      self.assertEqual(p.slot_cooldowns[:2], [8, 8])
      advance_player_timers(p, 8)
      self.assertEqual(p.miko_timers, [0, 0, 0])

  def test_both_followup_options_exclude_previous_blessing(self):
    from smash_demo.shared.simulation.abilities.miko import _roll_blessing
    for previous in range(3):
      with self.subTest(previous=previous):
        with patch('smash_demo.shared.simulation.abilities.miko.random.randrange', side_effect=[0, 1]):
          self.assertEqual({_roll_blessing(previous), _roll_blessing(previous)}, set(range(3)) - {previous})

  def test_sub_does_not_repeat_first_blessing(self):
    for first in range(3):
      for roll in (0, 1):
        with self.subTest(first=first, roll=roll):
          p = player(['Shrine Maiden', 'Speed', 'Power'])
          with patch('smash_demo.shared.simulation.abilities.miko.random.randrange', side_effect=[first, roll]):
            p.use_skill(0, game.Ball(None))
            advance_player_timers(p, 8)
            p.use_skill(0, game.Ball(None))
          self.assertNotEqual(p.miko_last_sub, first)
          self.assertEqual(p.miko_timers[p.miko_last_sub], 8)

  def test_healing_is_percent_of_current_max_and_stops_at_expiry(self):
    p = player(['Power', 'Speed', 'Shrine Maiden'])
    p.hp = 40
    p.max_hp = 100
    p.miko_timers[2] = 1.5
    advance_player_timers(p, 2.0)
    self.assertEqual(p.hp, 43)
    self.assertEqual(p.miko_timers[2], 0)

  def test_guard_prevents_negative_attack_but_not_ball_base_damage(self):
    attacker = player(['Power', 'Speed', 'Shrine Maiden'])
    defender = player(['Speed', 'Power', 'Shrine Maiden'], 2)
    defender.miko_timers[1] = 15
    ball = game.Ball(None)
    ball._damage_castle(defender, attacker)
    self.assertEqual(defender.hp, game.MAX_HP - ball.base_damage)

  def test_server_snapshot_preserves_blessing_state(self):
    p = player(['Power', 'Speed', 'Shrine Maiden'])
    p.miko_next, p.miko_timers = 1, [3.0, 5.0, 0.0]
    state = SnapshotManager.player_state(p, 1)
    self.assertEqual(state['miko_next'], 1)
    self.assertEqual(state['miko_timers'], [3, 5, 0])
    packet = sample_snapshot()
    packet.payload['players'][0] = state
    decoded = decode_message(encode_message(packet))
    self.assertEqual(decoded.payload['players'][0]['miko_next'], 1)
    self.assertEqual(decoded.payload['players'][0]['miko_timers'], [3, 5, 0])

