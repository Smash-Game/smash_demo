"""Playerの状態効果、シールド、スキルタイマーの進行。"""

from smash_demo.shared.rules.player import (
    CORROSION_FLASH_DURATION,
    PLAYER_RADIUS,
)
from smash_demo.shared.rules.skills import GIANT_AURA_MULTIPLIER, RAINBLESS_MAIN_HEAL
from smash_demo.shared.simulation.abilities.booom import advance_booom_charge
from smash_demo.shared.simulation.abilities.drinker import advance_drinker
from smash_demo.shared.simulation.abilities.miko import advance_miko
from smash_demo.shared.simulation.abilities.grim_reaper import advance_grim_timer
from smash_demo.shared.simulation.abilities.poisoner import advance_poison_player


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
  player.grim_sub_timer = max(0.0, player.grim_sub_timer - dt)
  advance_grim_timer(player, dt)
  advance_poison_player(player, dt)
  if player.haste_warp_trail is not None:
    player.haste_warp_trail[4] = max(0.0, player.haste_warp_trail[4] - dt)
    if player.haste_warp_trail[4] <= 0:
      player.haste_warp_trail = None
  player.giant_timer = max(0.0, player.giant_timer - dt)
  player.radius = max(
      1, round(PLAYER_RADIUS * player.scale * (GIANT_AURA_MULTIPLIER if player.giant_timer > 0 else 1))
  )
  if player.heal_timer > 0:
    heal_dt = min(dt, player.heal_timer)
    player.restore_hp(RAINBLESS_MAIN_HEAL * heal_dt / 5.0)
    player.heal_timer = max(0.0, player.heal_timer - dt)

  old_special_cooldown = player.slot_cooldowns[2]
  player.slot_cooldowns = [max(0.0, cooldown - dt) for cooldown in player.slot_cooldowns]
  advance_booom_charge(player, dt, old_special_cooldown)
  advance_drinker(player, dt)
  advance_miko(player, dt)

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

