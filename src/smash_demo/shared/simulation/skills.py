"""固定スキルおよびカードスキルの発動・山札ドロー処理。"""
import math
import random

from smash_demo.shared.rules.modes import (
    BASIC_HEAL_AMOUNT,
    DOUBLES_BASIC_STAMINA_RECOVERY,
)
from smash_demo.shared.rules.player import (
    MAX_SP,
    MAX_STAMINA,
)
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
    HEAL_AMOUNT,
    POWER_DURATION,
    SKILL_COOLDOWN,
    SMASH_COOLDOWN,
    SPEED_DURATION,
)



def draw_card(player) -> str:
  if player.deck:
    idx = random.randrange(len(player.deck))
    return player.deck.pop(idx)
  return "heal"


def _execute_fixed_skill(player, slot_idx: int, skill: str, ball) -> None:
  if player.is_broken or player.slot_cooldowns[slot_idx] > 0:
    return
  if slot_idx < 2 and not player.has_basic_uses(slot_idx):
    return
  special = slot_idx == 2
  if skill == "Power":
    if special:
      player.power_timer = POWER_DURATION
    else:
      player.basic_power_timer = 4.0
  elif skill == "Rainbless":
    if special:
      player.heal_timer = 5.0
    else:
      player.restore_hp(BASIC_HEAL_AMOUNT)
      player.add_shield(BASIC_HEAL_AMOUNT, BASIC_HEAL_SHIELD_DURATION)
  elif skill == "Speed":
    if special:
      player.speed_timer = SPEED_DURATION
    else:
      dx, dy = player.move_input
      length = math.hypot(dx, dy)
      if length < 0.1 or player.stamina <= player.stamina_cost(10):
        return
      player.dash_direction = (dx / length, dy / length)
      player.dash_timer = DASH_DURATION
      player.consume_stamina(10)
  elif skill == "Giant":
    if special:
      player.giant_timer = 4.0
    else:
      amount = DOUBLES_BASIC_STAMINA_RECOVERY if player.doubles else MAX_STAMINA / 4
      player.stamina = min(MAX_STAMINA, player.stamina + amount)
  elif skill == "Haste":
    if not special:
      player.haste_mag_timer = HASTE_BASIC_DURATION
    elif player.haste_rift is None:
      player.haste_rift = [player.x, player.y]
      player.slot_cooldowns[2] = HASTE_RIFT_DELAY
      return
    else:
      warp_x, warp_y = player.x, player.y
      player.x, player.y = player.haste_rift
      player.haste_rift = None
      player.haste_warp_trail = [
          warp_x, warp_y, player.x, player.y, HASTE_WARP_TRAIL_DURATION
      ]
      player.vx = player.vy = 0.0
      player.dash_timer = 0.0
      player.haste_slash = [player.x, player.y, HASTE_SLASH_LIFETIME, False]
      player.slot_cooldowns[2] = HASTE_SPECIAL_COOLDOWN
      return
  elif skill == "Booom":
    if special:
      if player.booom_stacks == 0 or ball.booom_owner is not None:
        return
      ball.booom_owner = player.pid
      ball.booom_side = player.side
      ball.booom_stacks = player.booom_stacks
      player.booom_stacks = 0
      player.booom_charge = 0.0
    else:
      ball.booom_basic_events.append(player.side)
  if special:
    player.slot_cooldowns[2] = FIXED_COOLDOWNS[2]
  else:
    if skill != "Speed":
      player.basic_uses[slot_idx] -= 1
    player.slot_cooldowns[0] = player.slot_cooldowns[1] = FIXED_COOLDOWNS[slot_idx]


def execute_skill(player, slot_idx: int, ball) -> None:
  """Execute either a fixed-character skill or a card skill for slot_idx."""
  if player.booom_flinch_timer > 0 or slot_idx < 0 or slot_idx >= 4:
    return

  skill = player.slots[slot_idx]
  if skill is None:
    return

  if player.fixed_team and slot_idx < 3:
    if slot_idx == 2 and skill == "Booom" and ball.booom_owner == player.pid:
      if not player.is_broken and player.slot_cooldowns[2] <= FIXED_COOLDOWNS[2] - BOOOM_REMOTE_DELAY:
        ball.booom_remote_requested = True
      return
    _execute_fixed_skill(player, slot_idx, skill, ball)
    return

  if skill != "Smash Ball" and player.skill_cooldown > 0:
    return

  if player.is_broken and skill != "speed":
    return

  if skill == "Smash Ball" and (player.sp < MAX_SP or ball.is_smashed):
    return

  if skill == "heal":
    player.restore_hp(HEAL_AMOUNT)
    player.deck.extend(["heal", "power"])
    cd = SKILL_COOLDOWN
  elif skill == "power":
    player.power_timer = POWER_DURATION
    player.deck.extend(["power", "speed"])
    cd = SKILL_COOLDOWN
  elif skill == "speed":
    player.break_timer = 0.0
    player.stamina = MAX_STAMINA
    player.speed_timer = SPEED_DURATION
    player.deck.extend(["heal", "speed"])
    cd = SKILL_COOLDOWN
  elif skill == "Smash Ball":
    ball.activate_smash(player.pid, player.current_mag)
    player.sp -= MAX_SP
    player.sp_flash_timer = 0.0
    cd = SMASH_COOLDOWN
  else:
    return

  if skill != "Smash Ball":
    player.slots[slot_idx] = draw_card(player)
  player.skill_cooldown = max(player.skill_cooldown, cd)
