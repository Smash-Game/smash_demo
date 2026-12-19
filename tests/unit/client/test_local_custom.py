import unittest
from types import SimpleNamespace

import pygame

from smash_demo.client.app.scenes.actions import menu_confirm, setup_confirm, finish_seat
from smash_demo.client.app.state import ClientAppState, SETUP_CHOICES, CHARACTERS
from smash_demo.shared.simulation.cpu_ex.player import ExPlayer


class LocalCustomTests(unittest.TestCase):
  def setUp(self):
    self.assets = SimpleNamespace(p1_img=None, p2_img=None, ball_img=None, smash_ball_img=None)
    self.s = ClientAppState(state="title")
    self.confirm(0)
    self.confirm(0)

  def confirm(self, row):
    self.s.menu_cursor = row
    menu_confirm(self.s, self.assets, pygame)

  def test_watch_ex(self):
    s = self.s
    s.change_seat(-1)
    self.confirm(2)
    self.assertEqual(s.state, "playing")
    self.assertIsInstance(s.p1, ExPlayer)
    self.assertIs(s.p1.enemy, s.p2)
    self.assertTrue(s.p2.is_cpu)
    self.assertEqual(s.p2.cpu_level, 3)

  def test_right_only(self):
    s = self.s
    s.levels[:] = [2, 0]
    self.confirm(2)
    self.assertTrue(s.p1.is_cpu)
    self.assertFalse(s.p2.is_cpu)
    self.assertEqual(s.p2.control_id, 1)

  def test_doubles(self):
    s = self.s
    s.fixed_mode, s.doubles_mode = False, True
    s.menu_cursor = 1
    s.levels[1] = 4
    s.change_seat(1)
    self.assertEqual(s.levels, [0, 1, 0, 3])
    self.confirm(5)
    self.assertEqual([p.control_id for p in (s.p1, s.p2)], [1, 2])
    self.assertEqual([p.cpu_level for p in s.extra_players], [1, 3])

  def test_three_random(self):
    s = self.s
    self.confirm(1)
    setup_confirm(s, 0)
    s.setup_grid[0] = len(SETUP_CHOICES) - 1
    for _ in range(3):
      setup_confirm(s, 0)
    finish_seat(s, True)
    team = s.local_teams["fixed"][1]
    self.assertEqual(len(set(team)), 3)
    self.assertTrue(set(team) <= set(CHARACTERS))

  def test_mixed_cancel(self):
    s = self.s
    original = s.local_teams["fixed"][0].copy()
    self.confirm(0)
    setup_confirm(s, 0)
    for i in (len(CHARACTERS), 0, len(CHARACTERS)):
      s.setup_grid[0] = i
      setup_confirm(s, 0)
    self.assertEqual(s.draft_team[1], CHARACTERS[0])
    self.assertEqual(len(set(s.draft_team)), 3)
    finish_seat(s, False)
    self.assertEqual(s.local_teams["fixed"][0], original)
