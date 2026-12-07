"""Effects for the fixed-character skill mode."""
import math

from smash_demo.shared.rules.modes import (
    BASIC_HEAL_AMOUNT,
    DOUBLES_BASIC_STAMINA_RECOVERY,
)
from smash_demo.shared.rules.player import MAX_STAMINA
from smash_demo.shared.rules.skills import (
    BASIC_HEAL_SHIELD_DURATION,
    BOOOM_REMOTE_DELAY,
    DASH_DURATION,
    FIXED_COOLDOWNS,
    HASTE_BASIC_DURATION,
    HASTE_RIFT_DELAY,
    HASTE_SLASH_LIFETIME,
    HASTE_SPECIAL_COOLDOWN,
    HASTE_WARP_TRAIL_DURATION,
    POWER_DURATION,
    SPEED_DURATION,
)


def _power(player, special: bool, _ball) -> tuple[bool, float | None]:
  if special:
    player.power_timer = POWER_DURATION
  else:
    player.basic_power_timer = 4.0
  return True, None


def _rainbless(player, special: bool, _ball) -> tuple[bool, float | None]:
  if special:
    player.heal_timer = 5.0
  else:
    player.restore_hp(BASIC_HEAL_AMOUNT)
    player.add_shield(BASIC_HEAL_AMOUNT, BASIC_HEAL_SHIELD_DURATION)
  return True, None


def _speed(player, special: bool, _ball) -> tuple[bool, float | None]:
  if special:
    player.speed_timer = SPEED_DURATION
    return True, None
  dx, dy = player.move_input
  length = math.hypot(dx, dy)
  if length < 0.1 or player.stamina <= player.stamina_cost(10):
    return False, None
  player.dash_direction = (dx / length, dy / length)
  player.dash_timer = DASH_DURATION
  player.consume_stamina(10)
  return True, None


def _giant(player, special: bool, _ball) -> tuple[bool, float | None]:
  if special:
    player.giant_timer = 4.0
  else:
    amount = DOUBLES_BASIC_STAMINA_RECOVERY if player.doubles else MAX_STAMINA / 4
    player.stamina = min(MAX_STAMINA, player.stamina + amount)
  return True, None


def _haste(player, special: bool, _ball) -> tuple[bool, float | None]:
  if not special:
    player.haste_mag_timer = HASTE_BASIC_DURATION
    return True, None
  if player.haste_rift is None:
    player.haste_rift = [player.x, player.y]
    return True, HASTE_RIFT_DELAY
  warp_x, warp_y = player.x, player.y
  player.x, player.y = player.haste_rift
  player.haste_rift = None
  player.haste_warp_trail = [
      warp_x, warp_y, player.x, player.y, HASTE_WARP_TRAIL_DURATION
  ]
  player.vx = player.vy = 0.0
  player.dash_timer = 0.0
  player.haste_slash = [player.x, player.y, HASTE_SLASH_LIFETIME, False]
  return True, HASTE_SPECIAL_COOLDOWN


def _booom(player, special: bool, ball) -> tuple[bool, float | None]:
  if special:
    if player.booom_stacks == 0 or ball.booom_owner is not None:
      return False, None
    ball.booom_owner = player.pid
    ball.booom_side = player.side
    ball.booom_stacks = player.booom_stacks
    player.booom_stacks = 0
    player.booom_charge = 0.0
  else:
    ball.booom_basic_events.append(player.side)
  return True, None


_FIXED_SKILL_EFFECTS = {
    "Power": _power,
    "Rainbless": _rainbless,
    "Speed": _speed,
    "Giant": _giant,
    "Haste": _haste,
    "Booom": _booom,
}


def apply_fixed_skill(player, slot_idx: int, skill: str, ball) -> tuple[bool, float | None]:
  """Apply one character effect; return success and optional cooldown override."""
  effect = _FIXED_SKILL_EFFECTS.get(skill)
  if effect is None:
    # Preserve the old dispatcher behavior: an unknown slot value still used
    # the common cooldown path, although valid teams should never reach it.
    return True, None
  return effect(player, slot_idx == 2, ball)


def request_remote_skill(player, slot_idx: int, skill: str, ball) -> bool:
  """Handle Booom's second special press without entering generic activation."""
  if slot_idx != 2 or skill != "Booom" or ball.booom_owner != player.pid:
    return False
  if (
      not player.is_broken
      and player.slot_cooldowns[2] <= FIXED_COOLDOWNS[2] - BOOOM_REMOTE_DELAY
  ):
    ball.booom_remote_requested = True
  return True
