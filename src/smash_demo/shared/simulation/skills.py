"""固定スキルおよびカードスキルの発動・山札ドロー処理。"""
import random

from smash_demo.shared.simulation.abilities import (
    apply_fixed_skill,
    request_remote_skill,
)
from smash_demo.shared.rules.player import (
    MAX_SP,
    MAX_STAMINA,
)
from smash_demo.shared.rules.skills import (
    FIXED_COOLDOWNS,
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
  activated, cooldown_override = apply_fixed_skill(player, slot_idx, skill, ball)
  if not activated:
    return
  if special:
    player.slot_cooldowns[2] = (
        cooldown_override if cooldown_override is not None else FIXED_COOLDOWNS[2]
    )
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
    if request_remote_skill(player, slot_idx, skill, ball):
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
