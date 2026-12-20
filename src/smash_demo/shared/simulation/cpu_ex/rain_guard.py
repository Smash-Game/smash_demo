"""Evaluate survivable castle hits using EX's sampled ball view."""
from math import ceil
from ...rules.skills import (POWER_MAIN_ATK_MULTIPLIER, BASIC_POWER_ATK_BONUS, HASTE_MAG_BONUS,
    HASTE_DAMAGE_BONUS, GRIM_SUB_ATK_BONUS, RAINBLESS_SHIELD_CAP)
from ...rules.ball import BALL_BASE_DAMAGE
from ...rules.player import MAX_SP
from ...rules.modes import BASIC_HEAL_AMOUNT
from ..abilities.haste import haste_strength, haste_blocks_smash

def threats(p, e, b, horizon=0):
  atk, mag = e.current_atk, e.current_mag
  power = e.slots[2] == 'Power' and (e.power_timer > 0 or e.slot_cooldowns[2] <= horizon)
  multiplier = POWER_MAIN_ATK_MULTIPLIER if power else 1
  if power and not e.power_timer:
    atk *= multiplier
  boosts = [0]
  if max(e.slot_cooldowns[:2]) <= horizon:
    for i, skill in enumerate(e.slots[:2]):
      if not e.has_basic_uses(i):
        continue
      if skill == 'Power' and not e.basic_power_timer:
        boosts.append(BASIC_POWER_ATK_BONUS)
      if skill == 'Grim Reaper' and not e.grim_sub_timer:
        boosts.append(GRIM_SUB_ATK_BONUS * multiplier)
      if skill == 'Haste' and not e.haste_mag_timer and (horizon or not b.is_smashed):
        boosts.append(-HASTE_MAG_BONUS)
  base = BALL_BASE_DAMAGE + b.game_level
  factor = 1 if horizon else 1 + HASTE_DAMAGE_BONUS * haste_strength(b)
  def hit(a):
    return base + max(0, a - p.current_def)
  damages = [ceil(hit(e.current_atk)*factor), ceil(hit(atk+max(boosts))*factor)]
  if (e.sp >= MAX_SP if horizon else (b.smash_owner == e.pid or (e.sp >= MAX_SP and not b.is_smashed and not haste_blocks_smash(e,b)))):
    for v in [hit(e.current_atk)*1.5 + 2*mag] + [
        hit(atk+max(0,x))*1.5 + 2*(mag-min(0,x)) for x in boosts]:
      damages.append(ceil(v*factor))
  return damages

def plan(hp, cap, damages):
  healed = min(cap, hp + BASIC_HEAL_AMOUNT)
  covered = min(cap, healed + RAINBLESS_SHIELD_CAP)
  if any(healed <= dmg < covered for dmg in damages):
    return 'shield'
  if max(damages) >= hp:
    return 'heal'
  return 'safe'

def two_cast_window(hp, cap, peak):
  # The first shield expires before the shared cooldown finishes.
  single = min(cap, hp + BASIC_HEAL_AMOUNT + RAINBLESS_SHIELD_CAP)
  double = min(cap, hp + 2 * BASIC_HEAL_AMOUNT + RAINBLESS_SHIELD_CAP)
  return single <= peak < double
