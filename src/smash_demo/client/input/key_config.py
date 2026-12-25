"""キーボードとコントローラーごとのスキル割当設定。"""

import json
import logging
from pathlib import Path

from smash_demo.client.input.controller import KEYBOARD_DEVICE, KEY_MOUSE_DEVICE

logger = logging.getLogger(__name__)


class KeyConfig:
  DEFAULT_CONTROLLER_BINDINGS = (0, 1, 2, 5)
  CONTROLLER_BUTTON_NAMES = ("X", "Y", "B", "LB", "RB", "RT", "LT",
                             "A", "D-pad Up", "D-pad Down", "D-pad Left",
                             "D-pad Right")
  ACTION_NAMES_JP = ("基礎スキル1", "基礎スキル2", "特殊スキル", "スマッシュ")
  ACTION_NAMES_EN = ("Basic skill 1", "Basic skill 2", "Special skill", "Smash")
  KEYBOARD_NAMES_JP = ACTION_NAMES_JP + ("上移動", "下移動", "左移動", "右移動", "遊び方ガイド")
  KEYBOARD_NAMES_EN = ACTION_NAMES_EN + ("Move up", "Move down", "Move left", "Move right", "Help guide")

  DEFAULT_SETTINGS_PATH = Path(__file__).resolve().parents[4] / ".local" / "key_bindings.json"

  def __init__(self, pygame, settings_path=None):
    self.pygame = pygame
    self.keyboard_skill_keys = [pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4]
    self.keyboard_move_keys = [getattr(pygame, name, default) for name, default in
                               (("K_w", 119), ("K_s", 115), ("K_a", 97), ("K_d", 100))]
    self.keyboard_help_key = getattr(pygame, "K_g", 103)
    self.controller_skill_bindings = {}
    self.settings_path = Path(settings_path) if settings_path is not None else None
    self._saved_keyboard = self.keyboard_skill_keys.copy()
    self._saved_move = self.keyboard_move_keys.copy()
    self._saved_help = self.keyboard_help_key
    self._saved_controller = list(self.DEFAULT_CONTROLLER_BINDINGS)
    self._load_settings()
    self.keyboard_selection = 0
    self.keyboard_waiting = False
    self.controller_selections = [0, 0]
    self.controller_waiting = [False, False]
    self.keyboard_shared = False

  @staticmethod
  def _valid_bindings(value, upper_bound):
    return (isinstance(value, list) and len(value) == 4
            and all(type(item) is int and 0 <= item < upper_bound for item in value)
            and len(set(value)) == 4)

  def _load_settings(self):
    if self.settings_path is None:
      return
    try:
      data = json.loads(self.settings_path.read_text(encoding="utf-8"))
      if not isinstance(data, dict):
        raise ValueError("settings must be an object")
      keyboard = data.get("keyboard")
      controller = data.get("controller")
      if (self._valid_bindings(keyboard, 2 ** 31) and not any(
          key in (getattr(self.pygame, "K_TAB", 9), self.pygame.K_ESCAPE) for key in keyboard)):
        bindings = self.keyboard_skill_keys + self.keyboard_move_keys + [self.keyboard_help_key]
        for index, key in enumerate(keyboard):
          if key in bindings:
            other = bindings.index(key)
            bindings[other], bindings[index] = bindings[index], bindings[other]
          else:
            bindings[index] = key
        self._saved_keyboard = keyboard.copy()
        self.keyboard_skill_keys = keyboard.copy()
        self.keyboard_move_keys = bindings[4:8]
        self.keyboard_help_key = bindings[8]
        self._saved_move = self.keyboard_move_keys.copy()
        self._saved_help = self.keyboard_help_key
      elif keyboard is not None:
        logger.warning("Invalid saved keyboard bindings; using defaults")
      move = data.get("keyboard_move", self.keyboard_move_keys)
      help_key = data.get("keyboard_help", self.keyboard_help_key)
      if (self._valid_bindings(move, 2 ** 31) and type(help_key) is int
          and 0 <= help_key < 2 ** 31
          and len(set(self.keyboard_skill_keys + move + [help_key])) == 9
          and not any(key in (getattr(self.pygame, "K_TAB", 9), self.pygame.K_ESCAPE)
                      for key in self.keyboard_skill_keys + move + [help_key])):
        self.keyboard_move_keys = move.copy()
        self.keyboard_help_key = help_key
        self._saved_move = move.copy()
        self._saved_help = help_key
      elif "keyboard_move" in data or "keyboard_help" in data:
        logger.warning("Invalid saved movement or help bindings; using defaults")
      if self._valid_bindings(controller, len(self.CONTROLLER_BUTTON_NAMES)):
        self._saved_controller = controller.copy()
      elif controller is not None:
        logger.warning("Invalid saved controller bindings; using defaults")
    except FileNotFoundError:
      pass
    except (OSError, ValueError, UnicodeError) as exc:
      logger.warning("Could not load key settings from %s: %s", self.settings_path, exc)

  def _save_settings(self):
    if self.settings_path is None:
      return
    try:
      self.settings_path.parent.mkdir(parents=True, exist_ok=True)
      temporary = self.settings_path.with_suffix(".tmp")
      temporary.write_text(json.dumps({
          "keyboard": self._saved_keyboard,
          "keyboard_move": self._saved_move,
          "keyboard_help": self._saved_help,
          "controller": self._saved_controller,
      }, indent=2), encoding="utf-8")
      temporary.replace(self.settings_path)
    except OSError as exc:
      logger.warning("Could not save key settings to %s: %s", self.settings_path, exc)

  def apply_first_player_device(self, device_id):
    """Restore the saved 1P profile when an input device is assigned."""
    if device_id in (KEYBOARD_DEVICE, KEY_MOUSE_DEVICE):
      self.keyboard_skill_keys = self._saved_keyboard.copy()
      self.keyboard_move_keys = self._saved_move.copy()
      self.keyboard_help_key = self._saved_help
    if device_id is not None and device_id not in (KEYBOARD_DEVICE, KEY_MOUSE_DEVICE):
      self.controller_skill_bindings[device_id] = self._saved_controller.copy()

  def enter(self, shared_online=False):
    self.keyboard_shared = shared_online
    self.keyboard_selection = 0
    self.keyboard_waiting = False
    self.controller_selections = [0, 0]
    self.controller_waiting = [False, False]

  def handle_keydown(self, key, player_index=0):
    pygame = self.pygame
    if self.keyboard_waiting:
      if key == pygame.K_ESCAPE:
        self.keyboard_waiting = False
      elif key != getattr(pygame, "K_TAB", 9):
        bindings = self.keyboard_skill_keys + self.keyboard_move_keys + [self.keyboard_help_key]
        old_key = bindings[self.keyboard_selection]
        if key in bindings:
          bindings[bindings.index(key)] = old_key
        bindings[self.keyboard_selection] = key
        self.keyboard_skill_keys = bindings[:4]
        self.keyboard_move_keys = bindings[4:8]
        self.keyboard_help_key = bindings[8]
        self.keyboard_waiting = False
        if player_index == 0:
          self._saved_keyboard = self.keyboard_skill_keys.copy()
          self._saved_move = self.keyboard_move_keys.copy()
          self._saved_help = self.keyboard_help_key
          self._save_settings()
    elif key in (pygame.K_UP, pygame.K_w):
      self.keyboard_selection = max(0, self.keyboard_selection - 1)
      if self.keyboard_selection <= 4:
        self.controller_selections[player_index] = self.keyboard_selection
    elif key in (pygame.K_DOWN, pygame.K_s):
      self.keyboard_selection = min(4 if self.keyboard_shared else 9, self.keyboard_selection + 1)
      if self.keyboard_selection <= 4:
        self.controller_selections[player_index] = self.keyboard_selection
    elif key in (pygame.K_RETURN, pygame.K_SPACE):
      if self.keyboard_selection == (4 if self.keyboard_shared else 9):
        return "back"
      self.keyboard_waiting = True
    elif key == pygame.K_ESCAPE:
      return "back"
    return "handled"

  def back_chord_pressed(self, player_index, data):
    return (data.get("back_chord_edge", False)
            and not self.controller_waiting[player_index])

  def handle_controller_input(self, player_index, device_id, data, direction,
                              repeated, move_menu_cursor):
    if direction and not self.controller_waiting[player_index]:
      self.controller_selections[player_index] = move_menu_cursor(
          self.controller_selections[player_index], 5, direction, repeated)
    bindings = self.controller_skill_bindings.setdefault(
        device_id, list(self.DEFAULT_CONTROLLER_BINDINGS))
    if self.controller_waiting[player_index]:
      pressed = next((index for index, down in enumerate(data["binding_edges"])
                      if down), None)
      if pressed is not None:
        action_index = self.controller_selections[player_index]
        old_binding = bindings[action_index]
        if pressed in bindings:
          other = bindings.index(pressed)
          bindings[other] = old_binding
        bindings[action_index] = pressed
        self.controller_waiting[player_index] = False
        if player_index == 0:
          self._saved_controller = bindings.copy()
          self._save_settings()
    elif data["confirm_edge"] and self.controller_selections[player_index] == 4:
      return "back"
    elif data["confirm_edge"]:
      self.controller_waiting[player_index] = True
    return "handled"

  def controller_action_edges(self, device_id, data):
    buttons = list(data["binding_edges"])
    return self._buttons_to_actions(device_id, buttons)

  def controller_actions_down(self, device_id, data):
    buttons = list(data["binding_buttons"])
    return self._buttons_to_actions(device_id, buttons)

  def _buttons_to_actions(self, device_id, buttons):
    bindings = self.controller_skill_bindings.get(
        device_id, self.DEFAULT_CONTROLLER_BINDINGS)
    actions = [False] * 4
    for button_index, pressed in enumerate(buttons):
      if pressed and button_index in bindings:
        actions[bindings.index(button_index)] = True
    return actions

  def online_display_bindings(self, device_id):
    button_indices = self.controller_skill_bindings.get(
        device_id, self.DEFAULT_CONTROLLER_BINDINGS
    )
    return {
        "keyboard_keys": [
            self.pygame.key.name(key).upper()[:24]
            for key in self.keyboard_skill_keys
        ],
        "controller_buttons": [
            self.CONTROLLER_BUTTON_NAMES[index]
            for index in button_indices[:4]
        ],
    }

  def draw_online(
      self, screen, local_pid, remote_bindings, device_id, font_s, font_m,
      font_l, width, height, center_x, panel_bg, white, gray, cyan, yellow,
      use_jp,
  ):
    pygame = self.pygame
    overlay = pygame.Surface((width, height), pygame.SRCALPHA)
    overlay.fill((0, 0, 0, 220))
    screen.blit(overlay, (0, 0))
    title = font_l.render("キー設定" if use_jp else "KEY SETTINGS", True, yellow)
    screen.blit(title, title.get_rect(center=(center_x, height // 2 - 300)))

    action_names = self.ACTION_NAMES_JP if use_jp else self.ACTION_NAMES_EN
    panel_width = width // 2 - 32
    panel_x = (16, width // 2 + 16)
    card_top = height // 2 - 190
    local_bindings = self.online_display_bindings(device_id)
    displays = {str(local_pid): local_bindings, **remote_bindings}
    for index, player_id in enumerate((1, 2)):
      is_local = player_id == local_pid
      player_label = f"P{player_id}"
      if is_local:
        player_label += "（あなた）" if use_jp else " (You)"
      header = font_m.render(player_label, True, cyan if is_local else gray)
      screen.blit(header, header.get_rect(
          center=(panel_x[index] + panel_width // 2, height // 2 - 238)
      ))
      binding = displays.get(str(player_id))
      for action_index in range(5):
        rect = pygame.Rect(
            panel_x[index], card_top + action_index * 72, panel_width, 62
        )
        selected = is_local and (
            action_index == self.keyboard_selection
            or action_index == self.controller_selections[0]
        )
        pygame.draw.rect(
            screen, (65, 88, 112) if selected else panel_bg,
            rect, border_radius=8,
        )
        pygame.draw.rect(
            screen, cyan if selected else gray, rect, 2, border_radius=8
        )
        if action_index == 4:
          label = "決定" if use_jp else "Done"
          if not is_local:
            label = "設定中" if use_jp else "Editing"
          done_text = font_m.render(label, True, white if selected else gray)
          screen.blit(done_text, done_text.get_rect(center=rect.center))
          continue
        action = action_names[action_index]
        if binding is None:
          details = "相手の設定を待っています" if use_jp else "Waiting for their settings"
        else:
          key_name = binding["keyboard_keys"][action_index]
          button_name = binding["controller_buttons"][action_index]
          details = (
              f"キー: {key_name}   ボタン: {button_name}"
              if use_jp
              else f"Key: {key_name}   Button: {button_name}"
          )
        line = font_s.render(action, True, white if selected else gray)
        value = font_s.render(details, True, yellow if is_local else white)
        screen.blit(line, line.get_rect(midleft=(rect.x + 12, rect.y + 18)))
        screen.blit(value, value.get_rect(midleft=(rect.x + 12, rect.y + 43)))

    hint = (
        "上下で項目を選択 / Enter・決定ボタンで変更・決定"
        if use_jp
        else "Up/Down: Select / Enter or Confirm: Change or Done"
    )
    hint_text = font_s.render(hint, True, white)
    screen.blit(hint_text, hint_text.get_rect(center=(center_x, height - 24)))

  def draw(self, screen, controllers, font_s, font_m, font_l,
           width, height, center_x, panel_bg, white, gray, cyan, yellow,
           use_jp):
    pygame = self.pygame

    overlay = pygame.Surface((width, height), pygame.SRCALPHA)
    overlay.fill((0, 0, 0, 220))
    screen.blit(overlay, (0, 0))
    title_text = "キー設定" if use_jp else "KEY SETTINGS"
    title = font_l.render(title_text, True, yellow)
    screen.blit(title, title.get_rect(center=(center_x, height // 2 - 300)))

    action_names = self.ACTION_NAMES_JP if use_jp else self.ACTION_NAMES_EN
    column_width = center_x - 32
    column_x = (16, center_x + 16)
    card_top = height // 2 - 205
    for controller_index, device_id in enumerate(controllers.assignments):
      keyboard_column = device_id in (KEYBOARD_DEVICE, KEY_MOUSE_DEVICE)
      if controllers.auto_assign and controller_index == 0:
        keyboard_column = True
      controller_column = device_id is not None and device_id not in (KEYBOARD_DEVICE, KEY_MOUSE_DEVICE)
      if device_id == KEYBOARD_DEVICE:
        device_label = "キーボード" if use_jp else "Keyboard"
      elif device_id == KEY_MOUSE_DEVICE:
        device_label = "キーマウ" if use_jp else "Key + Mouse"
      elif controller_column:
        device_label = "コントローラー" if use_jp else "Controller"
      else:
        device_label = "未登録" if use_jp else "Not assigned"
      heading = f"{controller_index + 1}P: {device_label}"
      if device_id is None:
        if keyboard_column:
          heading = "1P: キーボード" if use_jp else "1P: Keyboard"
      heading_text = font_m.render(heading, True, cyan)
      screen.blit(heading_text, heading_text.get_rect(
          center=(column_x[controller_index] + column_width // 2,
                  height // 2 - 250)))
      bindings = self.controller_skill_bindings.get(
          device_id, self.DEFAULT_CONTROLLER_BINDINGS)
      keyboard_names = self.KEYBOARD_NAMES_JP if use_jp else self.KEYBOARD_NAMES_EN
      count = 10 if keyboard_column else 5
      row_height = 49 if keyboard_column else 94
      bindings_for_keyboard = self.keyboard_skill_keys + self.keyboard_move_keys + [self.keyboard_help_key]
      for action_index in range(count):
        is_done = action_index == count - 1
        names = keyboard_names if keyboard_column else action_names
        label = ("決定" if use_jp else "Done") if is_done else names[action_index]
        button_width = column_width // 4 if is_done else column_width
        button_x = column_x[controller_index] + (column_width - button_width) // 2
        rect = pygame.Rect(button_x, card_top + action_index * row_height,
                           button_width, row_height - 6)
        selected = action_index == (self.keyboard_selection if keyboard_column else self.controller_selections[controller_index])
        pygame.draw.rect(screen, (65, 88, 112) if selected else panel_bg,
                         rect, border_radius=8)
        pygame.draw.rect(screen, cyan if selected else gray, rect, 2,
                         border_radius=8)
        button_name = "" if is_done or keyboard_column or not controller_column else self.CONTROLLER_BUTTON_NAMES[bindings[action_index]]
        waiting = self.controller_waiting[controller_index] or (
            keyboard_column and self.keyboard_waiting
            and action_index == self.keyboard_selection)
        suffix = ("（ボタンを押してください）" if use_jp else " (Press a button)") if waiting and selected else ""
        button_text = f"{label}{' / ' + button_name if button_name else ''}{suffix}"
        action_text = font_m.render(button_text, True, white)
        if is_done:
          screen.blit(action_text, action_text.get_rect(center=rect.center))
        else:
          screen.blit(action_text, action_text.get_rect(
              midleft=(rect.x + 16, rect.y + (13 if keyboard_column else 26))))
        if is_done or not keyboard_column:
          continue
        key_name = pygame.key.name(bindings_for_keyboard[action_index]).upper()
        key_label = "キーボード" if use_jp else "Keyboard"
        keyboard_text = font_s.render(f"{key_label}: {key_name}", True, yellow)
        screen.blit(keyboard_text, keyboard_text.get_rect(
            midleft=(rect.x + 16, rect.y + 33)))

    hint = ("上下: 選択 / Enter: 割り当て / Esc: 取消 / Tabは変更不可"
            if use_jp else
            "Up/Down: Select / Enter: Bind / Esc: Cancel / Tab is reserved")
    hint_text = font_s.render(hint, True, white)
    screen.blit(hint_text, hint_text.get_rect(center=(center_x, height - 38)))
