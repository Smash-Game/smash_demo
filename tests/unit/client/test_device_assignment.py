"""入力機器の登録順とローカル対戦での割り当て。"""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from smash_demo.client.app.local_match import step_local_match
from smash_demo.client.app.online_session import step_online_session
from smash_demo.client.app.state import ClientAppState
from smash_demo.client.app.scenes.keyboard import handle_keydown
from smash_demo.client.app.scenes.controller import handle_controller_inputs
from smash_demo.client.input.key_config import KeyConfig
from smash_demo.client.input.controller import (
    ControllerManager, KEYBOARD_DEVICE, KEY_MOUSE_DEVICE,
)


class DeviceAssignmentTests(unittest.TestCase):
  def test_second_player_owns_pause_after_pressing_options(self):
    pygame = SimpleNamespace(K_1=1, K_2=2, K_3=3, K_4=4)
    controllers = ControllerManager()
    controllers.begin_assignment()
    controllers.assign(41)
    controllers.assign(42)
    state = SimpleNamespace(state="playing", online_client=None, show_help_in_game=False,
                            pause_selection=0, menu_owner=None, key_config=KeyConfig(pygame))
    data = {"stick": (0.0, 0.0), "vertical_edge": 0, "vertical_repeated": False,
            "horizontal_edge": 0, "options_edge": True, "skill_edges": [False] * 4,
            "confirm_edge": False}
    handle_controller_inputs(state, {42: data}, [], controllers, None, pygame, False)
    self.assertEqual(state.state, "paused")
    self.assertEqual(state.menu_owner, 42)
    navigate = {**data, "options_edge": False, "vertical_edge": 1}
    handle_controller_inputs(state, {41: navigate}, [], controllers, None, pygame, False)
    self.assertEqual(state.pause_selection, 0)
    handle_controller_inputs(state, {42: navigate}, [], controllers, None, pygame, False)
    self.assertEqual(state.pause_selection, 1)

  def test_second_player_keyboard_owns_options_opened_with_tab(self):
    pygame = SimpleNamespace(K_1=1, K_2=2, K_3=3, K_4=4, K_TAB=9,
                             K_UP=10, K_w=11, K_DOWN=12, K_s=13,
                             K_RETURN=14, K_SPACE=15, K_ESCAPE=16)
    controllers = ControllerManager()
    controllers.begin_assignment()
    controllers.assign(42)
    controllers.assign(KEYBOARD_DEVICE)
    state = SimpleNamespace(state="title", online_client=None, options_selection=0,
                            menu_owner=None, key_config=KeyConfig(pygame))
    handle_keydown(state, SimpleNamespace(key=pygame.K_TAB), pygame, None, controllers, False)
    self.assertEqual(state.state, "options")
    self.assertEqual(state.menu_owner, KEYBOARD_DEVICE)
    handle_keydown(state, SimpleNamespace(key=pygame.K_DOWN), pygame, None, controllers, False)
    self.assertEqual(state.options_selection, 1)

  def test_menu_input_is_reserved_for_first_player(self):
    pygame = SimpleNamespace(K_1=1, K_2=2, K_3=3, K_4=4, K_TAB=9,
                             K_UP=10, K_w=11, K_DOWN=12, K_s=13,
                             K_RETURN=14, K_SPACE=15, K_ESCAPE=16)
    controllers = ControllerManager()
    controllers.begin_assignment()
    controllers.assign(42)
    controllers.assign(KEYBOARD_DEVICE)
    state = SimpleNamespace(state="options", online_client=None, options_selection=0,
                            key_config=KeyConfig(pygame))
    handle_keydown(state, SimpleNamespace(key=pygame.K_DOWN), pygame, None, controllers, False)
    self.assertEqual(state.options_selection, 0)
    data = {"stick": (0.0, 0.0), "vertical_edge": 1, "vertical_repeated": False,
            "horizontal_edge": 0, "options_edge": False, "skill_edges": [False] * 4,
            "confirm_edge": False}
    handle_controller_inputs(state, {42: data}, [], controllers, None, pygame, False)
    self.assertEqual(state.options_selection, 1)

    controllers.assignments = [KEYBOARD_DEVICE, 42]
    state.options_selection = 0
    handle_controller_inputs(state, {42: data}, [], controllers, None, pygame, False)
    self.assertEqual(state.options_selection, 0)
    handle_keydown(state, SimpleNamespace(key=pygame.K_DOWN), pygame, None, controllers, False)
    self.assertEqual(state.options_selection, 1)

  def test_key_settings_follow_keyboard_player_assignment(self):
    pygame = SimpleNamespace(K_1=1, K_2=2, K_3=3, K_4=4, K_TAB=9,
                             K_UP=10, K_w=11, K_DOWN=12, K_s=13,
                             K_RETURN=14, K_SPACE=15, K_ESCAPE=16)
    for device in (KEYBOARD_DEVICE, KEY_MOUSE_DEVICE):
      with self.subTest(device=device):
        controllers = ControllerManager()
        controllers.begin_assignment()
        controllers.assign(42)
        controllers.assign(device)
        config = KeyConfig(pygame)
        state = SimpleNamespace(state="keybinds", online_client=None,
                                key_config=config, key_config_return="options")
        for key in (pygame.K_DOWN, pygame.K_RETURN, 55):
          handle_keydown(state, SimpleNamespace(key=key), pygame, None, controllers, False)
        self.assertEqual(config.controller_selections, [0, 1])
        self.assertEqual(config.keyboard_skill_keys, [1, 55, 3, 4])
        self.assertFalse(config.keyboard_waiting)

  def test_registration_order_and_shared_keyboard(self):
    controllers = ControllerManager()
    controllers.begin_assignment()
    controllers.assign(42)
    controllers.assign(KEY_MOUSE_DEVICE)
    controllers.assign(KEYBOARD_DEVICE)
    self.assertEqual(controllers.assignments, [42, KEY_MOUSE_DEVICE])

    controllers.begin_assignment()
    controllers.assign(KEYBOARD_DEVICE)
    controllers.assign(KEY_MOUSE_DEVICE)
    controllers.assign(42)
    self.assertEqual(controllers.assignments, [KEYBOARD_DEVICE, 42])

  def test_keyboard_or_mouse_can_control_second_player(self):
    for device in (KEYBOARD_DEVICE, KEY_MOUSE_DEVICE):
      with self.subTest(device=device):
        controllers = ControllerManager()
        controllers.begin_assignment()
        controllers.assign(42)
        controllers.assign(device)
        keys = {1: False, 2: True, 3: False, 4: False}
        pygame = SimpleNamespace(K_a=1, K_d=2, K_w=3, K_s=4,
                                 key=SimpleNamespace(get_pressed=lambda: keys))
        p1 = SimpleNamespace(x=100, y=100, update=Mock())
        p2 = SimpleNamespace(x=200, y=100, update=Mock())
        ball = SimpleNamespace(update=Mock())
        state = ClientAppState(p1=p1, p2=p2, ball=ball)
        with patch("smash_demo.client.app.local_match.determine_winner", return_value=None):
          step_local_match(state, pygame, 0.01, [(0.0, 1.0), (0.0, 0.0)],
                           (200, 200), controllers)
        self.assertEqual(p1.update.call_args.kwargs["move_override"], (0.0, 1.0))
        move = p2.update.call_args.kwargs["move_override"]
        if device == KEYBOARD_DEVICE:
          self.assertEqual(move, (1.0, 0.0))
        else:
          self.assertEqual(move[0], 0.0)
          self.assertGreater(move[1], 0.0)

  def test_first_player_uses_configured_movement_keys(self):
    controllers = ControllerManager()
    controllers.begin_assignment()
    controllers.assign(KEYBOARD_DEVICE)
    keys = {10: False, 11: False, 12: False, 13: True}
    pygame = SimpleNamespace(key=SimpleNamespace(get_pressed=lambda: keys))
    p1 = SimpleNamespace(pid=1, x=100, y=100, update=Mock())
    p2 = SimpleNamespace(pid=2, x=200, y=100, update=Mock())
    state = ClientAppState(p1=p1, p2=p2, ball=SimpleNamespace(update=Mock()),
                           key_config=SimpleNamespace(keyboard_move_keys=[10, 11, 12, 13]))
    with patch("smash_demo.client.app.local_match.determine_winner", return_value=None):
      step_local_match(state, pygame, 0.01, [(0, 0), (0, 0)], None, controllers)
    self.assertEqual(p1.update.call_args.kwargs["move_override"], (1.0, 0.0))
    self.assertEqual(p1.key_map["right"], 13)

  def test_online_player_uses_configured_movement_keys(self):
    import time
    keys = {10: False, 11: False, 12: True, 13: False,
            20: False, 21: False, 22: False, 23: False}
    pygame = SimpleNamespace(K_w=119, K_s=115, K_a=97, K_d=100,
                             key=SimpleNamespace(get_pressed=lambda: keys))
    controllers = ControllerManager()
    config = SimpleNamespace(keyboard_move_keys=[10, 11, 12, 13],
                             keyboard_skill_keys=[20, 21, 22, 23])
    for pid in (1, 2):
      client = SimpleNamespace(poll=Mock(return_value=None), phase="playing",
          last_received=time.monotonic(), role="player", pid=pid, send_input=Mock(),
          update_interpolation_delay=Mock(), pending_inputs=[], snapshot_history=[],
          interpolation_delay_ticks=0)
      player = SimpleNamespace(dash_timer=1)
      state = ClientAppState(state="playing", online_client=client, key_config=config,
                             p1=player, p2=player,
                             ball=SimpleNamespace(spin_elapsed=0, curve_rate=0))
      with patch("smash_demo.client.app.online_session._handle_online_packet"), \
           patch("smash_demo.client.app.online_session.interpolate_online_state"):
        step_online_session(state, pygame, 0.01, [(0, 0), (0, 0)], {}, controllers, None, False)
      client.send_input.assert_called_once_with((-1.0, 0.0), [], 0.01)


if __name__ == "__main__":
  unittest.main()
