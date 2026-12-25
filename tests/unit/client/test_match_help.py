import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from smash_demo.client.app.scenes.keyboard import handle_keydown
from smash_demo.client.app.scenes.controller import handle_controller_inputs
from smash_demo.client.app.state import ClientAppState
from smash_demo.client.input.controller import ControllerManager
from smash_demo.client.presentation.menu_renderer import draw_overlay
from smash_demo.shared.rules import MatchGeometry


class MatchHelpTests(unittest.TestCase):
  def test_guide_key_opens_and_closes_help_in_both_languages(self):
    for use_jp in (False, True):
      with self.subTest(use_jp=use_jp):
        pygame = SimpleNamespace(K_ESCAPE=27, K_TAB=9, K_SPACE=32, K_RETURN=13, K_g=103,
                                 K_UP=1, K_w=2, K_DOWN=3, K_s=4,
                                 SRCALPHA=1, Surface=Mock(),
                                 key=SimpleNamespace(name=lambda key: chr(key)),
                                 draw=SimpleNamespace(rect=Mock()))
        app = ClientAppState(state="playing", key_config=SimpleNamespace(
            keyboard_help_key=pygame.K_g, keyboard_move_keys=[119, 115, 97, 100],
            keyboard_skill_keys=[49, 50, 51, 52]))
        controllers = ControllerManager()
        event = SimpleNamespace(key=pygame.K_g)
        font = Mock()
        font.render.return_value.get_width.return_value = 100
        assets = SimpleNamespace(font_s=font, font_m=font, font_l=font, use_jp=use_jp)
        handle_keydown(app, event, pygame, assets, controllers, use_jp)
        self.assertTrue(app.show_help_in_game)
        draw_overlay(pygame, Mock(), MatchGeometry.singles(), app, assets, controllers)
        handle_keydown(app, event, pygame, assets, controllers, use_jp)
        self.assertFalse(app.show_help_in_game)
        self.assertEqual(app.state, "playing")

  def test_space_can_activate_an_assigned_skill(self):
    pygame = SimpleNamespace(K_ESCAPE=27, K_TAB=9, K_SPACE=32)
    player = SimpleNamespace(is_cpu=False, control_id=1, pid=1, use_skill=Mock())
    opponent = SimpleNamespace(is_cpu=True)
    config = SimpleNamespace(keyboard_skill_keys=[32, 1, 2, 3])
    ball = object()
    app = ClientAppState(state="playing", key_config=config, p1=player,
                         p2=opponent, ball=ball, match_elapsed=1)
    handle_keydown(app, SimpleNamespace(key=32), pygame, None, ControllerManager(), False)
    player.use_skill.assert_called_once_with(0, ball)
    self.assertFalse(app.show_help_in_game)

  def test_help_key_can_be_changed(self):
    pygame = SimpleNamespace(K_ESCAPE=27, K_TAB=9, K_SPACE=32, K_g=103)
    config = SimpleNamespace(keyboard_help_key=32)
    app = ClientAppState(state="playing", key_config=config)
    handle_keydown(app, SimpleNamespace(key=32), pygame, None, ControllerManager(), False)
    self.assertTrue(app.show_help_in_game)
    handle_keydown(app, SimpleNamespace(key=32), pygame, None, ControllerManager(), False)
    self.assertFalse(app.show_help_in_game)

  def test_controller_options_closes_match_help(self):
    app = ClientAppState(state="playing", show_help_in_game=True, key_config=Mock())
    controllers = ControllerManager()
    controllers.assignments = [42, None]
    app.menu_owner = 42
    data = {"stick": (0.0, 0.0), "vertical_edge": 0, "vertical_repeated": False,
            "horizontal_edge": 0, "options_edge": False, "skill_edges": [False] * 4,
            "confirm_edge": False}
    data.update(options_edge=True)
    handle_controller_inputs(app, {42: data}, [], controllers, None, None, False)
    self.assertEqual(app.state, "playing")
    self.assertFalse(app.show_help_in_game)


if __name__ == "__main__":
  unittest.main()
