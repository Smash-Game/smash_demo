"""ダブルスの共有HPはメインキャラクター2人分の合計。"""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import pygame
from smash_demo.client.app.match_factory import create_match_entities
from smash_demo.client.app.state import ClientAppState
from smash_demo.shared.rules.characters import CHARACTER_STATS, CharacterStats


class DoublesCharacterHpTests(unittest.TestCase):
  def test_team_hp_is_sum_and_shared(self):
    state = ClientAppState(doubles_mode=True)
    state.teams[0] = ['Power', 'Rainbless', 'Speed']
    state.doubles_cpu_teams[1] = ['Speed', 'Rainbless', 'Power']
    assets = SimpleNamespace(p1_img=None, p2_img=None, ball_img=None, smash_ball_img=None)
    stats = {'Speed': CharacterStats(20, 10, 10, 180, 80, 410)}
    with patch.dict(CHARACTER_STATS, stats):
      create_match_entities(pygame, state, assets)
      first, second = state.p1, state.extra_players[0]
      self.assertEqual((first.hp, second.hp, first.max_hp, second.max_hp), (300, 300, 300, 300))
      first.apply_corrosion(20)
      self.assertEqual((first.hp, second.hp, first.max_hp, second.max_hp), (280, 280, 280, 280))


if __name__ == '__main__':
  unittest.main()
