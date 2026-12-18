"""The HUD must show the active bindings, not fixed default labels."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from smash_demo.client.input.controller import KEYBOARD_DEVICE, KEY_MOUSE_DEVICE
from smash_demo.client.input.key_config import KeyConfig
from smash_demo.client.presentation.hud_renderer import (
    CardGlowTracker, _booom_card_stacks, _control_labels, _draw_control_label, _draw_doubles_slots, _draw_slots,
    _slot_motif, _slot_skill_label, draw_hud,
)


class HudControlLabelsTests(unittest.TestCase):
  def test_haste_sealed_without_activation_does_not_scatter(self):
    player = SimpleNamespace(pid=1)
    tracker = CardGlowTracker()
    tracker.opacity(player, 2, 'Haste', True, 0)
    tracker.opacity(player, 2, 'Haste', False, 1, passive_unavailable=True)
    self.assertFalse(tracker.scatters(player, 2))
    self.assertEqual(tracker.opacity(player, 2, 'Haste', False, 2), 0.25)
    self.assertEqual(tracker.opacity(player, 2, 'Haste', True, 3), 1)
    self.assertTrue(tracker.scatters(player, 2))

  def test_card_glow_fades_without_delaying_ready_state_and_resets_on_new_skill(self):
    player = SimpleNamespace(pid=1)
    tracker = CardGlowTracker()
    self.assertEqual(tracker.opacity(player, 0, 'Power', True, 0), 1)
    self.assertEqual(tracker.opacity(player, 0, 'Power', False, 1), 1)
    middle = tracker.opacity(player, 0, 'Power', False, 1.25)
    self.assertGreater(middle, 0)
    self.assertLess(middle, 1)
    self.assertEqual(tracker.opacity(player, 0, 'Power', False, 2), 0)
    self.assertEqual(tracker.opacity(player, 0, 'Power', True, 2.1), 1)
    self.assertEqual(tracker.opacity(player, 0, 'Speed', False, 2.2), 0)

  def test_shared_cooldown_only_scatters_the_used_sub_skill(self):
    for team, activated in ((('Power', 'Rainbless', 'Giant'), 0),
                            (('Power', 'Rainbless', 'Giant'), 1),
                            (('Speed', 'Power', 'Giant'), 0),
                            (('Speed', 'Power', 'Giant'), 1)):
      with self.subTest(team=team, activated=activated):
        player = SimpleNamespace(pid=1, fixed_team=team, slot_cooldowns=[0, 0, 0],
                                 basic_uses=[3, 3], dash_timer=0)
        tracker = CardGlowTracker()
        tracker.observe(player, 0)
        for i in range(2):
          tracker.opacity(player, i, team[i], True, 0)
        player.slot_cooldowns[:2] = [8, 8]
        if team[activated] == 'Speed':
          player.dash_timer = 0.2
        else:
          player.basic_uses[activated] -= 1
        tracker.observe(player, 1)
        for i in range(2):
          tracker.opacity(player, i, team[i], False, 1)
        self.assertTrue(tracker.scatters(player, activated))
        self.assertFalse(tracker.scatters(player, 1 - activated))
        self.assertEqual(tracker.opacity(player, 1 - activated, team[1 - activated], False, 4), 0.25)
        self.assertEqual(tracker.opacity(player, activated, team[activated], False, 4), 0)

  def test_ambiguous_shared_cooldown_does_not_scatter_either_sub(self):
    player = SimpleNamespace(pid=1, fixed_team=('Speed', 'Power', 'Giant'),
                             slot_cooldowns=[0, 0, 0], basic_uses=[3, 3], dash_timer=0)
    tracker = CardGlowTracker()
    tracker.observe(player, 0)
    for i, skill in enumerate(player.fixed_team[:2]):
      tracker.opacity(player, i, skill, True, 0)
    player.slot_cooldowns[:2] = [8, 8]
    tracker.observe(player, 1)
    for i, skill in enumerate(player.fixed_team[:2]):
      tracker.opacity(player, i, skill, False, 1)
      self.assertFalse(tracker.scatters(player, i))

  def test_booom_card_uses_stored_or_attached_bomb_stacks(self):
    player = SimpleNamespace(pid=1, fixed_team=('Power', 'Speed', 'Booom'), booom_stacks=2)
    ball = SimpleNamespace(booom_owner=None, booom_stacks=0)
    self.assertEqual(_booom_card_stacks(player, ball, 2, 'Booom'), 2)
    ball.booom_owner, ball.booom_stacks = 1, 3
    self.assertEqual(_booom_card_stacks(player, ball, 2, 'Booom'), 3)
    ball.booom_owner = 2
    self.assertEqual(_booom_card_stacks(player, ball, 2, 'Booom'), 2)
    self.assertIsNone(_booom_card_stacks(player, ball, 0, 'Booom'))

  def test_haste_main_symbol_matches_the_visible_stage(self):
    player = SimpleNamespace(haste_rift=None)
    self.assertEqual(_slot_motif(player, 2, "Haste", 0), "Haste")
    self.assertEqual(_slot_skill_label(player, 2, "Haste", 0, False), "Haste")
    player.haste_rift = (100, 200)
    self.assertEqual(_slot_motif(player, 2, "Haste", 1), "Haste")
    self.assertEqual(_slot_motif(player, 2, "Haste", 0), "HasteSlash")
    self.assertEqual(_slot_skill_label(player, 2, "Haste", 0, False), "Haste")
    self.assertEqual(_slot_motif(player, 0, "Haste", 0), "Haste")

  def setUp(self):
    self.pygame = SimpleNamespace(
        K_1=1, K_2=2, K_3=3, K_4=4,
        key=SimpleNamespace(name=lambda key: f"key{key}"))
    self.config = KeyConfig(self.pygame)
    self.config.keyboard_skill_keys = [10, 11, 12, 13]
    self.config.controller_skill_bindings[42] = [4, 3, 1, 0]
    self.state = SimpleNamespace(
        online_client=None, doubles_mode=False, extra_players=[], state="setup",
        p1=SimpleNamespace(skill_keys=[1, 2, 3, 4]),
        p2=SimpleNamespace(skill_keys=[7, 8, 9, 0]), key_config=self.config)

  def test_active_keyboard_and_controller_bindings(self):
    controllers = SimpleNamespace(assignments=[42, None], auto_assign=True)
    self.assertEqual(_control_labels(self.pygame, self.state, controllers, 0),
                     ["RB", "LB", "Y", "X"])
    self.assertEqual(_control_labels(self.pygame, self.state, controllers, 1),
                     ["KEY7", "KEY8", "KEY9", "KEY0"])
    controllers.auto_assign = False
    self.assertEqual(_control_labels(self.pygame, self.state, controllers, 0),
                     ["RB", "LB", "Y", "X"])
    controllers.assignments = [KEYBOARD_DEVICE, None]
    self.assertEqual(_control_labels(self.pygame, self.state, controllers, 0),
                     ["KEY10", "KEY11", "KEY12", "KEY13"])
    controllers.assignments = [42, KEY_MOUSE_DEVICE]
    self.assertEqual(_control_labels(self.pygame, self.state, controllers, 0),
                     ["RB", "LB", "Y", "X"])
    self.assertEqual(_control_labels(self.pygame, self.state, controllers, 1),
                     ["KEY10", "KEY11", "KEY12", "KEY13"])

  def test_control_label_has_no_background_rectangle(self):
    text = Mock()
    text.get_width.return_value = 40
    font = Mock()
    font.render.return_value = text
    screen = Mock()
    color = (20, 22, 30)
    _draw_control_label(self.pygame, screen, font, "[RB]", 5, 10, 100, color)
    font.render.assert_called_once_with("[RB]", True, color)
    screen.blit.assert_called_once_with(text, (5, 10))

  def test_hud_passes_current_bindings_to_skill_cards(self):
    controllers = SimpleNamespace(assignments=[42, None], auto_assign=False)
    geom = SimpleNamespace(field_left=60, field_right=1140)
    with patch("smash_demo.client.presentation.hud_renderer._draw_player_hud"), \
         patch("smash_demo.client.presentation.hud_renderer._draw_slots") as draw_slots:
      draw_hud(self.pygame, None, geom, self.state, None, controllers)
    self.assertEqual(draw_slots.call_args_list[0].args[5], ["RB", "LB", "Y", "X"])

  def test_online_local_second_player_and_remote(self):
    self.state.online_client = SimpleNamespace(pid=2)
    controllers = SimpleNamespace(assignments=[42, None], auto_assign=False)
    self.assertEqual(_control_labels(self.pygame, self.state, controllers, 0), [""] * 4)
    self.assertEqual(_control_labels(self.pygame, self.state, controllers, 1),
                     ["RB", "LB", "Y", "X"])

  def test_fixed_skill_cards_keep_bindings_with_their_slots(self):
    player = SimpleNamespace(
        fixed_team=["Power", "Speed", "Giant"],
        slots=["Power", "Speed", "Giant", None], slot_cooldowns=[0, 0, 0],
        skill_cooldown=0, is_cpu=False, basic_uses_label=lambda i: str(i),
        has_basic_uses=lambda i: True)
    pygame = SimpleNamespace(draw=SimpleNamespace(rect=Mock()))
    assets = SimpleNamespace(font_s=Mock(), font_m=Mock(), card_imgs={})
    app = SimpleNamespace(online_client=None, ball=None, match_elapsed=0)
    labels = ["SUB1 KEY", "SUB2 KEY", "MAIN KEY", "SMASH KEY"]
    with patch("smash_demo.client.presentation.hud_renderer._draw_skill_panel"), \
         patch("smash_demo.client.presentation.hud_renderer._draw_skill_motif"), \
         patch("smash_demo.client.presentation.hud_renderer._draw_spirit_energy"), \
         patch("smash_demo.client.presentation.hud_renderer._draw_control_label") as badge:
      _draw_slots(pygame, Mock(), SimpleNamespace(field_bottom=590), player,
                  100, labels, app, assets)
    self.assertEqual([call.args[3] for call in badge.call_args_list],
                     ["[SUB1 KEY]", "[SUB2 KEY]", "[MAIN KEY]", "[SMASH KEY]"])
    self.assertEqual([call.args[4] for call in badge.call_args_list], [106, 228, 350, 472])

    player.fixed_team = None
    with patch("smash_demo.client.presentation.hud_renderer._draw_skill_panel"), \
         patch("smash_demo.client.presentation.hud_renderer._draw_skill_motif"), \
         patch("smash_demo.client.presentation.hud_renderer._draw_spirit_energy"), \
         patch("smash_demo.client.presentation.hud_renderer._draw_control_label") as badge:
      _draw_slots(pygame, Mock(), SimpleNamespace(field_bottom=590), player,
                  100, labels, app, assets)
    self.assertEqual([call.args[3] for call in badge.call_args_list], [f"[{label}]" for label in labels])

  def test_doubles_cards_keep_bindings_with_their_slots(self):
    player = SimpleNamespace(
        control_id=1, slots=["Power", "Speed", "Giant"], slot_cooldowns=[0, 0, 0],
        basic_uses_label=lambda i: str(i), has_basic_uses=lambda i: True)
    def rect(x, y, width, height):
      return SimpleNamespace(x=x, y=y, width=width, height=height)
    pygame = SimpleNamespace(Rect=rect, draw=SimpleNamespace(rect=Mock()))
    assets = SimpleNamespace(font_s=Mock(), font_m=Mock())
    with patch("smash_demo.client.presentation.hud_renderer.doubles_player_label", return_value="1P"), \
         patch("smash_demo.client.presentation.hud_renderer._draw_skill_panel"), \
         patch("smash_demo.client.presentation.hud_renderer._draw_skill_motif"), \
         patch("smash_demo.client.presentation.hud_renderer._draw_spirit_energy"), \
         patch("smash_demo.client.presentation.hud_renderer._draw_control_label") as badge:
      _draw_doubles_slots(pygame, Mock(), player, None, 100, 20,
                          ["ONE", "TWO", "THREE"], ["", "", ""], assets)
    self.assertEqual([call.args[3] for call in badge.call_args_list],
                     ["[ONE] SUB 0", "[TWO] SUB 1", "[THREE] MAIN"])
    self.assertEqual([call.args[4] for call in badge.call_args_list], [156, 251, 346])

  def test_grim_main_keeps_emission_after_activation_in_both_layouts(self):
    player = SimpleNamespace(
        fixed_team=['Power', 'Speed', 'Grim Reaper'],
        slots=['Power', 'Speed', 'Grim Reaper', None], slot_cooldowns=[0, 0, 0],
        skill_cooldown=0, is_cpu=False, control_id=1, grim_active=True, blood_points=20,
        basic_uses_label=lambda i: '2', has_basic_uses=lambda i: True)
    def rect(x, y, width, height):
      return SimpleNamespace(x=x, y=y, width=width, height=height)
    pygame = SimpleNamespace(Rect=rect, draw=SimpleNamespace(rect=Mock()))
    assets = SimpleNamespace(font_s=Mock(), font_m=Mock(), card_imgs={})
    ball = SimpleNamespace(game_level=1)
    app = SimpleNamespace(online_client=None, ball=ball, match_elapsed=0)
    with patch('smash_demo.client.presentation.hud_renderer.doubles_player_label', return_value='1P'), \
         patch('smash_demo.client.presentation.hud_renderer._draw_skill_panel'), \
         patch('smash_demo.client.presentation.hud_renderer._draw_skill_motif') as motif, \
         patch('smash_demo.client.presentation.hud_renderer._draw_spirit_energy'), \
         patch('smash_demo.client.presentation.hud_renderer._draw_control_label'):
      _draw_slots(pygame, Mock(), SimpleNamespace(field_bottom=590), player,
                  100, ['', '', '', ''], app, assets)
      _draw_doubles_slots(pygame, Mock(), player, ball, 100, 20,
                          ['', '', ''], ['', '', ''], assets)
    grim_calls = [call for call in motif.call_args_list if call.args[6] == 'Grim Reaper']
    self.assertEqual(len(grim_calls), 2)
    self.assertTrue(all(not call.args[9] and call.args[12] == 0 for call in grim_calls))
    self.assertTrue(all(call.kwargs['persistent_emission'] and call.kwargs['growth'] == 2
                        for call in grim_calls))
