"""SDL2 ゲームコントローラーのポーリング・デッドゾーン処理・メニューリピート判定。"""
import math
import time

CONTROLLER_DEADZONE = 0.2
MENU_STICK_REPEAT_DELAY = 0.4
MENU_STICK_REPEAT_INTERVAL = 0.13


def controller_skill_edges(data) -> list[bool]:
  return [
      pressed or (index == 3 and data["confirm_edge"])
      for index, pressed in enumerate(data["skill_edges"])
  ]


def menu_stick_repeat(direction, previous, now):
  """Return a menu movement, whether it is a hold repeat, and its deadline."""
  if direction != previous.get("vertical", 0):
    return direction, False, now + MENU_STICK_REPEAT_DELAY if direction else None
  if not direction:
    return 0, False, None
  deadline = previous.get("vertical_repeat_at")
  if deadline is not None and now >= deadline:
    return direction, True, now + MENU_STICK_REPEAT_INTERVAL
  return 0, False, deadline


def move_menu_cursor(index, count, direction, repeated=False):
  if not direction or count <= 0:
    return index
  if repeated:
    return max(0, min(count - 1, index + direction))
  return (index + direction) % count


class ControllerManager:
  def __init__(self, pygame_module=None, controller_module=None):
    self._pygame = pygame_module
    self._game_controller = controller_module
    self.devices = {}
    self.assignments = [None, None]
    self.previous = {}
    self.auto_assign = True

  def bind_modules(self, pygame_module, controller_module) -> None:
    self._pygame = pygame_module
    self._game_controller = controller_module

  def begin_assignment(self) -> None:
    self.assignments = [None, None]
    self.auto_assign = False

  def poll(self) -> dict:
    pygame_mod = self._pygame
    controller_mod = self._game_controller
    if pygame_mod is None or controller_mod is None:
      return {}
    for device_id, controller in list(self.devices.items()):
      if not controller.attached():
        controller.quit()
        del self.devices[device_id]
        self.previous.pop(device_id, None)
        self.assignments = [
            None if assigned == device_id else assigned
            for assigned in self.assignments
        ]
    for index in range(controller_mod.get_count()):
      if not controller_mod.is_controller(index):
        continue
      try:
        device_id = pygame_mod.joystick.Joystick(index).get_instance_id()
        if device_id not in self.devices:
          self.devices[device_id] = controller_mod.Controller(index)
      except pygame_mod.error:
        continue
    if self.auto_assign:
      for device_id in self.devices:
        if device_id not in self.assignments and None in self.assignments:
          self.assignments[self.assignments.index(None)] = device_id

    inputs = {}
    for device_id, controller in self.devices.items():
      try:
        x = controller.get_axis(pygame_mod.CONTROLLER_AXIS_LEFTX) / 32767.0
        y = controller.get_axis(pygame_mod.CONTROLLER_AXIS_LEFTY) / 32767.0
        magnitude = math.hypot(x, y)
        strength = min(
            1.0,
            max(0.0, (magnitude - CONTROLLER_DEADZONE) / (1.0 - CONTROLLER_DEADZONE)),
        )
        stick = (
            (x / magnitude * strength, y / magnitude * strength)
            if magnitude
            else (0.0, 0.0)
        )
        current = {
            "skills": [
                bool(controller.get_button(i))
                for i in (
                    pygame_mod.CONTROLLER_BUTTON_X,
                    pygame_mod.CONTROLLER_BUTTON_Y,
                    pygame_mod.CONTROLLER_BUTTON_B,
                )
            ]
            + [controller.get_axis(pygame_mod.CONTROLLER_AXIS_TRIGGERRIGHT) > 16384],
            "confirm": bool(controller.get_button(pygame_mod.CONTROLLER_BUTTON_A)),
            "options": bool(controller.get_button(pygame_mod.CONTROLLER_BUTTON_START)),
            "guide": bool(controller.get_button(pygame_mod.CONTROLLER_BUTTON_GUIDE)),
            "vertical": -1 if y < -0.5 else 1 if y > 0.5 else 0,
            "horizontal": -1 if x < -0.5 else 1 if x > 0.5 else 0,
            "stick": stick,
        }
      except pygame_mod.error:
        continue
      previous = self.previous.get(device_id, {})
      current["skill_edges"] = [
          pressed and not old
          for pressed, old in zip(
              current["skills"], previous.get("skills", [False] * 4)
          )
      ]
      for name in ("confirm", "options", "guide"):
        current[name + "_edge"] = current[name] and not previous.get(name, False)
      for name in ("vertical", "horizontal"):
        current[name + "_edge"] = (
            current[name] if current[name] != previous.get(name, 0) else 0
        )
      (
          current["vertical_edge"],
          current["vertical_repeated"],
          current["vertical_repeat_at"],
      ) = menu_stick_repeat(current["vertical"], previous, time.monotonic())
      inputs[device_id] = current
      self.previous[device_id] = current
    return inputs

  def assign(self, device_id) -> None:
    if device_id not in self.assignments and None in self.assignments:
      self.assignments[self.assignments.index(None)] = device_id
