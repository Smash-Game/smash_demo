"""Keyboard and per-controller skill binding configuration."""


class KeyConfig:
  DEFAULT_CONTROLLER_BINDINGS = (0, 1, 2, 5)
  CONTROLLER_BUTTON_NAMES = ("X", "Y", "B", "LB", "RB", "RT", "LT")
  ACTION_NAMES_JP = ("\u57fa\u790e\u30b9\u30ad\u30eb1", "\u57fa\u790e\u30b9\u30ad\u30eb2", "\u7279\u6b8a\u30b9\u30ad\u30eb", "\u30b9\u30de\u30c3\u30b7\u30e5")
  ACTION_NAMES_EN = ("Basic skill 1", "Basic skill 2", "Special skill", "Smash")

  def __init__(self, pygame):
    self.pygame = pygame
    self.keyboard_skill_keys = [pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4]
    self.controller_skill_bindings = {}
    self.keyboard_selection = 0
    self.keyboard_waiting = False
    self.controller_selections = [0, 0]
    self.controller_waiting = [False, False]

  def enter(self):
    self.keyboard_selection = 0
    self.keyboard_waiting = False
    self.controller_selections = [0, 0]
    self.controller_waiting = [False, False]

  def handle_keydown(self, key):
    pygame = self.pygame
    if self.keyboard_waiting:
      if key == pygame.K_ESCAPE:
        self.keyboard_waiting = False
      else:
        old_key = self.keyboard_skill_keys[self.keyboard_selection]
        if key in self.keyboard_skill_keys:
          other = self.keyboard_skill_keys.index(key)
          self.keyboard_skill_keys[other] = old_key
        self.keyboard_skill_keys[self.keyboard_selection] = key
        self.keyboard_waiting = False
    elif key in (pygame.K_UP, pygame.K_w):
      self.keyboard_selection = max(0, self.keyboard_selection - 1)
      self.controller_selections[0] = self.keyboard_selection
    elif key in (pygame.K_DOWN, pygame.K_s):
      self.keyboard_selection = min(3, self.keyboard_selection + 1)
      self.controller_selections[0] = self.keyboard_selection
    elif key in (pygame.K_RETURN, pygame.K_SPACE):
      self.keyboard_waiting = True
    elif key == pygame.K_ESCAPE:
      return "back"
    return "handled"

  def back_chord_pressed(self, player_index, data):
    return (data.get("back_chord_edge", False)
            and not self.controller_waiting[player_index])

  def handle_controller_input(self, player_index, device_id, data, direction,
                              repeated, move_menu_cursor):
    if direction:
      self.controller_selections[player_index] = move_menu_cursor(
          self.controller_selections[player_index], 4, direction, repeated)
    bindings = self.controller_skill_bindings.setdefault(
        device_id, list(self.DEFAULT_CONTROLLER_BINDINGS))
    if self.controller_waiting[player_index]:
      pressed = next((index for index, down in enumerate(data["skill_edges"])
                      if down), None)
      if pressed is not None:
        action_index = self.controller_selections[player_index]
        old_binding = bindings[action_index]
        if pressed in bindings:
          other = bindings.index(pressed)
          bindings[other] = old_binding
        bindings[action_index] = pressed
        self.controller_waiting[player_index] = False
    elif data["confirm_edge"]:
      self.controller_waiting[player_index] = True

  def controller_action_edges(self, device_id, data):
    buttons = list(data["skill_edges"])
    if len(buttons) > 5:
      buttons[5] = buttons[5] or data["confirm_edge"]
    return self._buttons_to_actions(device_id, buttons)

  def controller_actions_down(self, device_id, data):
    buttons = list(data["skills"])
    if len(buttons) > 5:
      buttons[5] = buttons[5] or data["confirm"]
    return self._buttons_to_actions(device_id, buttons)

  def _buttons_to_actions(self, device_id, buttons):
    bindings = self.controller_skill_bindings.get(
        device_id, self.DEFAULT_CONTROLLER_BINDINGS)
    actions = [False] * 4
    for button_index, pressed in enumerate(buttons):
      if pressed and button_index in bindings:
        actions[bindings.index(button_index)] = True
    return actions

  def draw(self, screen, controllers, font_s, font_m, font_l,
           width, height, center_x, panel_bg, white, gray, cyan, yellow,
           use_jp):
    pygame = self.pygame

    overlay = pygame.Surface((width, height), pygame.SRCALPHA)
    overlay.fill((0, 0, 0, 220))
    screen.blit(overlay, (0, 0))
    title_text = "\u30ad\u30fc\u8a2d\u5b9a" if use_jp else "KEY SETTINGS"
    title = font_l.render(title_text, True, yellow)
    screen.blit(title, title.get_rect(center=(center_x, height // 2 - 300)))

    action_names = self.ACTION_NAMES_JP if use_jp else self.ACTION_NAMES_EN
    column_width = center_x - 32
    column_x = (16, center_x + 16)
    card_top = height // 2 - 205
    for controller_index, device_id in enumerate(controllers.assignments):
      heading = (f"\u30b3\u30f3\u30c8\u30ed\u30fc\u30e9\u30fc{controller_index + 1}" if use_jp
                 else f"Controller {controller_index + 1}")
      if device_id is None:
        heading += "\uff08\u672a\u63a5\u7d9a\uff09" if use_jp else " (not connected)"
      heading_text = font_m.render(heading, True, cyan)
      screen.blit(heading_text, heading_text.get_rect(
          center=(column_x[controller_index] + column_width // 2,
                  height // 2 - 250)))
      bindings = self.controller_skill_bindings.get(
          device_id, self.DEFAULT_CONTROLLER_BINDINGS)
      for action_index, label in enumerate(action_names):
        rect = pygame.Rect(column_x[controller_index],
                           card_top + action_index * 94, column_width, 82)
        selected = action_index == self.controller_selections[controller_index]
        pygame.draw.rect(screen, (65, 88, 112) if selected else panel_bg,
                         rect, border_radius=8)
        pygame.draw.rect(screen, cyan if selected else gray, rect, 2,
                         border_radius=8)
        button_name = self.CONTROLLER_BUTTON_NAMES[bindings[action_index]]
        waiting = self.controller_waiting[controller_index] or (
            controller_index == 0 and self.keyboard_waiting
            and action_index == self.keyboard_selection)
        suffix = ("\uff08\u30dc\u30bf\u30f3\u3092\u62bc\u3057\u3066\u304f\u3060\u3055\u3044\uff09" if use_jp else " (Press a button)") if waiting and selected else ""
        action_text = font_m.render(f"{label} / {button_name}{suffix}", True, white)
        screen.blit(action_text, action_text.get_rect(
            midleft=(rect.x + 16, rect.y + 26)))
        key_name = pygame.key.name(self.keyboard_skill_keys[action_index]).upper()
        key_label = "\u30ad\u30fc\u30dc\u30fc\u30c9" if use_jp else "Keyboard"
        keyboard_text = font_s.render(f"{key_label}: {key_name}", True, yellow)
        screen.blit(keyboard_text, keyboard_text.get_rect(
            midleft=(rect.x + 16, rect.y + 60)))

    hint = ("\u5404\u30b3\u30f3\u30c8\u30ed\u30fc\u30e9\u30fc\u306e\u4e0a\u4e0b\u5165\u529b\u3067\u500b\u5225\u9078\u629e / \u6c7a\u5b9a: \u5272\u308a\u5f53\u3066 / RT+LT: \u623b\u308b"
            if use_jp else
            "Each controller moves its own cursor / Confirm: Bind / RT+LT: Back")
    hint_text = font_s.render(hint, True, white)
    screen.blit(hint_text, hint_text.get_rect(center=(center_x, height - 38)))
