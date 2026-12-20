"""Choose damage subs from visible trajectories and the expected impact."""
from math import ceil, hypot

from smash_demo.shared.rules.player import MAX_SP
from smash_demo.shared.rules.skills import (
    BASIC_POWER_ATK_BONUS, BOOOM_BLAST_RADIUS_PER_STACK, BOOOM_CASTLE_MAX_ATK_MULTIPLIER,
    BOOOM_MAX_STACK_BLAST_MULTIPLIER, BOOOM_MAX_STACKS, BOOOM_STACK_EFFECT_RATIO,
)
from ..abilities.haste import haste_blocks_smash, haste_strength
from ...rules.ball import BALL_BASE_DAMAGE
from ...rules.skills import GRIM_SUB_ATK_BONUS, HASTE_DAMAGE_BONUS, POWER_MAIN_ATK_MULTIPLIER
from .strategy import path

DAMAGE_SUBS = ("Power", "Grim Reaper", "Haste")


def blast_radius(stacks, scale):
  radius = BOOOM_BLAST_RADIUS_PER_STACK * BOOOM_MAX_STACKS * BOOOM_STACK_EFFECT_RATIO[stacks] * scale
  return radius * (BOOOM_MAX_STACK_BLAST_MULTIPLIER if stacks == BOOOM_MAX_STACKS else 1)


def blast_power(p, e, b, gap, stacks, bonus=BASIC_POWER_ATK_BONUS):
  if not stacks or gap > blast_radius(stacks, b.scale):
    return False
  factor = BOOOM_CASTLE_MAX_ATK_MULTIPLIER * BOOOM_STACK_EFFECT_RATIO[stacks]
  hp = e.hp + e.shield_amount
  return ceil(p.current_atk * factor) < hp <= ceil((p.current_atk + bonus) * factor)


def grim_lethal(p, e, b, smash):
  """Only spend at full health if the extra ATK crosses the effective HP threshold."""
  def estimate(atk):
    damage = BALL_BASE_DAMAGE + b.game_level + max(0, atk - e.current_def)
    if smash or (b.is_smashed and b.smash_owner == p.pid):
      damage = damage * 1.5 + 2 * max(0, p.current_mag)
    return ceil(damage * (1 + HASTE_DAMAGE_BONUS * haste_strength(b)))
  return estimate(p.current_atk) < e.hp + e.shield_amount <= estimate(p.current_atk + GRIM_SUB_ATK_BONUS * (POWER_MAIN_ATK_MULTIPLIER if p.power_timer > 0 else 1))


def damage_score(p, e, b, skill, delay, smash, bomb):
  """Re-evaluate at input time with delay=0, before any smash snapshots MAG."""
  d = 1 if p.side == 1 else -1
  ux = b.vx * d
  if ux <= 0 or p.is_broken or p.booom_flinch_timer > 0:
    return 0
  g = b.geometry
  goal = g.field_right if d == 1 else g.field_left
  gap = (goal - b.x) * d
  eta = (gap - b.radius) / ux
  if eta <= delay or eta > delay + 1.2:
    return 0
  smash = smash and p.sp >= MAX_SP and not b.is_smashed and not haste_blocks_smash(p, b)
  if skill == "Haste" and not smash:
    return 0
  remote = bomb and b.booom_owner == p.pid
  stacks = b.booom_stacks if b.booom_owner == p.pid else p.booom_stacks if bomb else 0
  if skill == "Grim Reaper":
    if p.grim_sub_timer > 0:
      return 0
    if remote and blast_power(p,e,b,gap - ux * delay,stacks,GRIM_SUB_ATK_BONUS):
      return 135
    if p.hp >= p.max_hp and not grim_lethal(p,e,b,smash):
      return 0
  if skill == "Power" and remote and blast_power(p, e, b, gap - ux * delay, stacks):
    return 135
  if b.last_touch_pid != p.pid:
    return 0
  # Reject a likely block, even when the smash is useful to break stamina.
  passed = (b.x - e.x) * d > e.radius + b.radius
  if not passed:
    for t, x, y in path(b):
      arrival = t - max(0, t - delay) * 0.5 if smash else t
      radius = b.radius + (e.core_radius if arrival < e.break_timer else e.radius)
      ex = e.x + e.vx * min(arrival, 0.12)
      ey = e.y + e.vy * min(arrival, 0.12)
      if hypot(x - ex, y - ey) <= radius + 5:
        if (skill == "Power" and not remote and arrival > delay
            and blast_power(p, e, b, (goal - x) * d, stacks)):
          return 135
        return 0
      if (x - ex) * d > radius:
        passed = True
        break
  if not passed and eta > 0.9:
    return 0
  if not smash and eta > delay + 0.38:
    return 0
  if skill == "Haste":
    return 100
  if skill == "Grim Reaper":
    return 135 if grim_lethal(p,e,b,smash) else (96 if p.max_hp - p.hp > 5 else 54)
  return 90
