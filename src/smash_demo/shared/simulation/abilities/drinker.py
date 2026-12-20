"""Drinkerの酒瓶、酔い、シールド、千鳥足。"""
import math

from smash_demo.shared.simulation.player_stamina import break_duration
from smash_demo.shared.rules.skills import (
    DRINKER_ALCOHOL_DECAY, DRINKER_ALCOHOL_MAX, DRINKER_ALCOHOL_PER_BOTTLE,
    DRINKER_BOTTLE_INTERVAL, DRINKER_DAMAGE_PER_SECOND, DRINKER_DAMAGE_THRESHOLD,
    DRINKER_BREAK_RECOVERY_HEAL,
    DRINKER_MAX_BOTTLES, DRINKER_SHIELD_AMOUNT, DRINKER_SHIELD_DURATION,
    DRINKER_WATER_HEAL, DRINKER_WATER_STAMINA,
    DRINKER_WOBBLE_SPEED_RATIO, DRINKER_WOBBLE_RATE,
)


def apply_drinker_skill(player, special, _ball):
  if not special:
    player.stamina = min(player.max_stamina, player.stamina + DRINKER_WATER_STAMINA)
    player.restore_hp(DRINKER_WATER_HEAL)
    return True, None
  if player.drinker_bottles <= 0:
    return False, None
  player.drinker_bottles -= 1
  player.alcohol = min(DRINKER_ALCOHOL_MAX, player.alcohol + DRINKER_ALCOHOL_PER_BOTTLE)
  player.add_shield(DRINKER_SHIELD_AMOUNT, DRINKER_SHIELD_DURATION)
  if player.alcohol >= DRINKER_ALCOHOL_MAX:
    player.stamina = 0.0
    player.break_timer = break_duration(_ball)
  return True, 0.0


def advance_drinker(player, dt):
  if player.fixed_team and player.fixed_team[2] == "Drinker":
    if player.drinker_bottles < DRINKER_MAX_BOTTLES:
      player.drinker_charge += dt
      while player.drinker_charge >= DRINKER_BOTTLE_INTERVAL and player.drinker_bottles < DRINKER_MAX_BOTTLES:
        player.drinker_charge -= DRINKER_BOTTLE_INTERVAL
        player.drinker_bottles += 1
      if player.drinker_bottles == DRINKER_MAX_BOTTLES:
        player.drinker_charge = 0.0
  if player.alcohol > 0:
    effect_dt = min(dt, player.break_timer) if player.is_broken and player.fixed_team and player.fixed_team[2] == "Drinker" else dt
    active_time = min(effect_dt, player.alcohol / DRINKER_ALCOHOL_DECAY)
    damage_time = min(effect_dt, max(0.0, player.alcohol - DRINKER_DAMAGE_THRESHOLD) / DRINKER_ALCOHOL_DECAY)
    before = player.hp
    player.hp = max(0.0, player.hp - DRINKER_DAMAGE_PER_SECOND * damage_time)
    from smash_demo.shared.simulation.abilities.grim_reaper import record_hp_loss
    record_hp_loss(player, before - player.hp)
    player.alcohol = max(0.0, player.alcohol - DRINKER_ALCOHOL_DECAY * effect_dt)
    player.drinker_phase = (player.drinker_phase + DRINKER_WOBBLE_RATE * active_time) % math.tau


def finish_drinker_break(player):
  if not player.fixed_team or player.fixed_team[2] != "Drinker":
    return
  player.alcohol = 0.0
  player.drinker_phase = 0.0
  if player.hp > 0:
    player.restore_hp(DRINKER_BREAK_RECOVERY_HEAL)


def wobble_drift(player):
  """Return the additive movement vector caused by the player's alcohol level."""
  strength = DRINKER_WOBBLE_SPEED_RATIO * getattr(player, "alcohol", 0.0) / DRINKER_ALCOHOL_MAX
  if strength <= 0:
    return 0.0, 0.0
  return strength * math.sin(player.drinker_phase), strength * math.cos(player.drinker_phase)

