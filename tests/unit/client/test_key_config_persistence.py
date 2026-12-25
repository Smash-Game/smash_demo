"""1Pの入力設定をローカルに保存し、再起動後に復元する。"""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from smash_demo.client.input.controller import KEYBOARD_DEVICE, move_menu_cursor
from smash_demo.client.input.key_config import KeyConfig


class KeyConfigPersistenceTests(unittest.TestCase):
  def setUp(self):
    self.temp = tempfile.TemporaryDirectory()
    self.addCleanup(self.temp.cleanup)
    self.path = Path(self.temp.name) / "local" / "keys.json"
    self.pygame = SimpleNamespace(K_1=1, K_2=2, K_3=3, K_4=4, K_ESCAPE=27)

  def test_keyboard_and_controller_survive_restart_and_new_device_id(self):
    config = KeyConfig(self.pygame, self.path)
    config.keyboard_waiting = True
    config.handle_keydown(55, 0)
    config.apply_first_player_device(42)
    config.controller_waiting[0] = True
    edges = [False] * len(config.CONTROLLER_BUTTON_NAMES)
    edges[4] = True
    config.handle_controller_input(0, 42, {"binding_edges": edges}, 0, False, move_menu_cursor)

    restored = KeyConfig(self.pygame, self.path)
    restored.apply_first_player_device(99)
    self.assertEqual(restored.keyboard_skill_keys, [55, 2, 3, 4])
    self.assertEqual(restored.controller_skill_bindings[99], [4, 1, 2, 5])

  def test_second_player_changes_do_not_overwrite_first_player_profile(self):
    config = KeyConfig(self.pygame, self.path)
    config.keyboard_waiting = True
    config.handle_keydown(55, 0)
    config.keyboard_waiting = True
    config.handle_keydown(66, 1)
    config.controller_waiting[1] = True
    edges = [False] * len(config.CONTROLLER_BUTTON_NAMES)
    edges[4] = True
    config.handle_controller_input(1, 42, {"binding_edges": edges}, 0, False, move_menu_cursor)
    config.apply_first_player_device(KEYBOARD_DEVICE)
    self.assertEqual(config.keyboard_skill_keys, [55, 2, 3, 4])
    restored = KeyConfig(self.pygame, self.path)
    restored.apply_first_player_device(99)
    self.assertEqual(restored.keyboard_skill_keys, [55, 2, 3, 4])
    self.assertEqual(restored.controller_skill_bindings[99], [0, 1, 2, 5])

  def test_invalid_settings_fall_back_independently(self):
    self.path.parent.mkdir(parents=True)
    self.path.write_text(json.dumps({"keyboard": [1, 1, 2, 3], "controller": [4, 1, 2, 5]}), encoding="utf-8")
    with self.assertLogs(level="WARNING"):
      config = KeyConfig(self.pygame, self.path)
    config.apply_first_player_device(42)
    self.assertEqual(config.keyboard_skill_keys, [1, 2, 3, 4])
    self.assertEqual(config.controller_skill_bindings[42], [4, 1, 2, 5])
    self.path.write_text("{", encoding="utf-8")
    with self.assertLogs(level="WARNING"):
      config = KeyConfig(self.pygame, self.path)
    self.assertEqual(config.keyboard_skill_keys, [1, 2, 3, 4])

  def test_movement_help_swap_persists_and_reserved_tab_is_rejected(self):
    config = KeyConfig(self.pygame, self.path)
    config.keyboard_selection = 4
    config.keyboard_waiting = True
    config.handle_keydown(1)
    self.assertEqual(config.keyboard_move_keys[0], 1)
    self.assertEqual(config.keyboard_skill_keys[0], 119)
    config.keyboard_selection = 8
    config.keyboard_waiting = True
    config.handle_keydown(32)
    config.keyboard_selection = 5
    config.keyboard_waiting = True
    config.handle_keydown(9)
    self.assertTrue(config.keyboard_waiting)
    restored = KeyConfig(self.pygame, self.path)
    self.assertEqual(restored.keyboard_move_keys[0], 1)
    self.assertEqual(restored.keyboard_skill_keys[0], 119)
    self.assertEqual(restored.keyboard_help_key, 32)

  def test_old_skill_binding_to_g_moves_default_help_key(self):
    self.path.parent.mkdir(parents=True)
    self.path.write_text(json.dumps({"keyboard": [103, 2, 3, 4]}), encoding="utf-8")
    config = KeyConfig(self.pygame, self.path)
    self.assertEqual(config.keyboard_skill_keys[0], 103)
    self.assertEqual(config.keyboard_help_key, 1)


if __name__ == "__main__":
  unittest.main()
