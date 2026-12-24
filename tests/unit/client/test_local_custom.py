import unittest
from types import SimpleNamespace

import pygame

from smash_demo.client.app.scenes.actions import menu_confirm, setup_confirm, confirm_panel, menu_back, back_one_step
from smash_demo.client.app.scenes.controller import handle_controller_inputs
from smash_demo.client.input.controller import ControllerManager
from smash_demo.client.app.state import ClientAppState, SETUP_CHOICES, CHARACTERS, RANDOM_PICK
from smash_demo.shared.simulation.cpu_ex.player import ExPlayer


class LocalCustomTests(unittest.TestCase):
  def setUp(self):
    self.assets = SimpleNamespace(p1_img=None, p2_img=None, ball_img=None, smash_ball_img=None)
    self.s = ClientAppState(state="title")
    self.confirm(1)
    self.confirm(0)

  def confirm(self, row):
    self.s.menu_cursor = row
    menu_confirm(self.s, self.assets, pygame)

  def ready(self):
    for panel in (0, 1):
      confirm_panel(self.s, panel, pygame, self.assets)

  def test_watch_ex(self):
    s = self.s
    self.confirm(0)
    self.confirm(2)
    self.confirm(4)
    self.confirm(2)
    self.assertEqual(s.state, "setup")
    self.ready()
    self.assertEqual(s.state, "playing")
    self.assertIsInstance(s.p1, ExPlayer)
    self.assertIs(s.p1.enemy, s.p2)
    self.assertTrue(s.p2.is_cpu)
    self.assertEqual(s.p2.cpu_level, 3)

  def test_swap_and_cancel(self):
    s = self.s
    self.confirm(1)
    self.confirm(0)
    self.assertEqual(s.levels, [3, 0])
    self.confirm(1)
    self.confirm(2)
    menu_back(s)
    self.assertEqual((s.picker, s.menu_cursor), ("role", 2))
    menu_back(s)
    self.assertEqual((s.picker, s.menu_cursor), ("", 1))
    self.assertEqual(s.levels, [3, 0])
    self.confirm(2)
    self.ready()
    self.assertEqual(s.p2.control_id, 1)

  def test_doubles(self):
    s = self.s
    s.fixed_mode, s.doubles_mode = False, True
    self.confirm(4)
    self.ready()
    self.assertEqual(s.setup_page, 1)
    self.ready()
    self.assertEqual([p.control_id for p in (s.p1, s.p2)], [1, 2])
    self.assertEqual([p.cpu_level for p in s.extra_players], [3, 3])

  def test_card_explicit_2p_on_left(self):
    self.s.fixed_mode = False
    self.confirm(0)
    self.confirm(1)
    self.confirm(2)
    self.assertEqual(self.s.p1.control_id, 2)
    self.assertFalse(self.s.p1.is_cpu)

  def test_pad_vertical_and_solo(self):
    s = self.s
    pads = ControllerManager()
    pads.begin_assignment()
    pads.assign(41)
    pads.assign(42)
    def press(y=0, confirm=False, x=0, device=41):
      data = dict(stick=(0, 0), vertical_edge=y, vertical_repeated=False,
                  horizontal_edge=x, options_edge=False, skill_edges=[False]*4,
                  confirm_edge=confirm)
      handle_controller_inputs(s, {device: data}, [], pads, self.assets, pygame, True)
    press(x=1)
    self.assertEqual(s.levels, [0, 3])
    press(confirm=True)
    press(1)
    press(1)
    press(confirm=True)
    self.assertEqual(s.picker, "level")
    press(1)
    press(confirm=True)
    self.assertEqual(s.levels, [4, 3])
    press(1)
    press(1)
    press(confirm=True)
    press(1, device=42)
    self.assertEqual(s.setup_slots, [0, 0])
    for panel in (0, 1):
      self.assertEqual(s.setup_player, panel)
      for _ in range(4):
        press(1)
      press(confirm=True)
    self.assertEqual(s.state, "playing")

  def test_three_random(self):
    s = self.s
    self.confirm(2)
    setup_confirm(s, 0)
    s.setup_grid[0] = len(SETUP_CHOICES) - 1
    for _ in range(3):
      setup_confirm(s, 0)
    self.ready()
    team = s.local_teams["fixed"][0]
    self.assertEqual(team, [RANDOM_PICK] * 3)
    actual = s.p1.fixed_team
    self.assertEqual(len(set(actual)), 3)
    self.assertTrue(set(actual) <= set(CHARACTERS))

  def test_mixed_cancel(self):
    s = self.s
    original = s.local_teams["fixed"][0].copy()
    self.confirm(2)
    setup_confirm(s, 0)
    for i in (len(CHARACTERS), 0, len(CHARACTERS)):
      s.setup_grid[0] = i
      setup_confirm(s, 0)
    self.assertEqual(s.teams[0][1], CHARACTERS[0])
    self.assertEqual(s.teams[0], [RANDOM_PICK, CHARACTERS[0], RANDOM_PICK])
    back_one_step(s, self.assets, pygame)
    self.assertEqual(s.local_teams["fixed"][0], original)
