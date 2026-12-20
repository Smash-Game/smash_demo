"""Speedキャラクターの固定スキル効果処理。"""
import math

from smash_demo.shared.rules.skills import DASH_DURATION, SPEED_MAIN_DURATION, SPEED_MAIN_COOLDOWN


def apply_speed_skill(player, special: bool, _ball) -> tuple[bool, float | None]:
  """Apply Speed's main buff or directional sub dash."""
  if special:
    player.speed_timer = SPEED_MAIN_DURATION
    return True, SPEED_MAIN_COOLDOWN
  dx, dy = player.move_input
  length = math.hypot(dx, dy)
  if length < 0.1 or player.stamina <= player.stamina_cost(10):
    return False, None
  player.dash_direction = (dx / length, dy / length)
  player.dash_timer = DASH_DURATION
  player.consume_stamina(10)
  return True, None

