"""Playerの状態効果、シールド、スキルタイマーの進行。"""

from smash_demo.shared.rules.player import (
    CORROSION_FLASH_DURATION,
    PLAYER_RADIUS,
)
from smash_demo.shared.rules.skills import (
    BOOOM_MAX_STACKS,
    BOOOM_STACK_INTERVAL,
    HEAL_AMOUNT,
)


def advance_player_timers(player, dt):
  """Advance timed Player effects and return delay/flinch values for this tick."""
  player.corrosion_flash = max(0.0, player.corrosion_flash - dt)
  if not player.doubles:
    player.update_shields(dt)
  if player.hit_cooldown_timer > 0:
    player.hit_cooldown_timer = max(0.0, player.hit_cooldown_timer - dt)
  if player.power_timer > 0:
    player.power_timer = max(0.0, player.power_timer - dt)
  if player.speed_timer > 0:
    player.speed_timer = max(0.0, player.speed_timer - dt)
  player.basic_power_timer = max(0.0, player.basic_power_timer - dt)
  player.haste_mag_timer = max(0.0, player.haste_mag_timer - dt)
  if player.haste_warp_trail is not None:
    player.haste_warp_trail[4] = max(0.0, player.haste_warp_trail[4] - dt)
    if player.haste_warp_trail[4] <= 0:
      player.haste_warp_trail = None
  player.giant_timer = max(0.0, player.giant_timer - dt)
  player.radius = max(
      1, round(PLAYER_RADIUS * player.scale * (3 if player.giant_timer > 0 else 1))
  )
  if player.heal_timer > 0:
    heal_dt = min(dt, player.heal_timer)
    player.restore_hp(HEAL_AMOUNT * heal_dt / 5.0)
    player.heal_timer = max(0.0, player.heal_timer - dt)

  old_special_cooldown = player.slot_cooldowns[2]
  player.slot_cooldowns = [max(0.0, cooldown - dt) for cooldown in player.slot_cooldowns]
  if (
      player.fixed_team
      and player.fixed_team[2] == "Booom"
      and player.booom_stacks < BOOOM_MAX_STACKS
  ):
    if old_special_cooldown > 0 and player.slot_cooldowns[2] == 0:
      player.booom_stacks = max(1, player.booom_stacks)
    player.booom_charge += max(0.0, dt - old_special_cooldown)
    while (
        player.booom_charge >= BOOOM_STACK_INTERVAL
        and player.booom_stacks < BOOOM_MAX_STACKS
    ):
      player.booom_charge -= BOOOM_STACK_INTERVAL
      player.booom_stacks += 1
    if player.booom_stacks == BOOOM_MAX_STACKS:
      player.booom_charge = 0.0

  player.booom_debuff_timer = max(0.0, player.booom_debuff_timer - dt)
  forced_delay = player.booom_forced_delay
  player.booom_forced_delay = max(0.0, forced_delay - dt)
  flinch = player.booom_flinch_timer
  player.booom_flinch_timer = max(0.0, flinch - dt)
  if player.skill_cooldown > 0:
    player.skill_cooldown = max(0.0, player.skill_cooldown - dt)
  if player.sp_flash_timer > 0:
    player.sp_flash_timer = max(0.0, player.sp_flash_timer - dt)
  return forced_delay, flinch
