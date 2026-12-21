"""Post-Speed decision. No lookahead into RNG, queued input or future simulation."""

from math import hypot
from smash_demo.shared.rules.player import STAMINA_COST_ON_HIT, SMASH_EXTRA_STAMINA_COST
from smash_demo.shared.rules.skills import POWER_EXTRA_STAMINA_DMG

from ..player_stamina import regen_ratio
from .strategy import path, plan


def estimate(e, p, b, lag):
  """First plausible contact, remaining ST, post-hit SP. None means no near interception."""
  d = 1 if e.side == 1 else -1
  g = b.geometry
  dash = "Speed" in e.slots[:2] and max(e.slot_cooldowns[:2]) <= 0
  fallback = None
  for t, x, y in path(b):
    if t < e.break_timer:
      # A broken core still reflects the ball, without spending stamina.
      if hypot(x - e.x, y - e.y) <= e.core_radius + b.radius:
        return (t, e.stamina, e.sp)
      continue
    if t < e.booom_flinch_timer:
      continue
    if (x - g.center_x) * d > -108 + e.radius + b.radius:
      continue
    distance = hypot(x - e.x, y - e.y) - b.radius - e.radius
    travel = max(0, t - max(lag, e.break_timer, e.booom_flinch_timer))
    reach = travel * e.current_speed + min(e.dash_timer, t) * 380
    cost = 0
    if distance > reach:
      if not dash or distance > reach + min(0.18, travel) * 380:
        continue
      cost = 10
    st = (
      e.max_stamina
      if e.is_broken
      else min(e.max_stamina, e.stamina + max(0, t - e.stamina_regen_delay) * e.max_stamina * regen_ratio(b.progress))
    )
    if cost and st <= cost:
      continue
    hit = STAMINA_COST_ON_HIT + POWER_EXTRA_STAMINA_DMG * (p.power_timer > t) + SMASH_EXTRA_STAMINA_COST * (b.smash_owner == p.pid)
    if e.giant_timer > t:
      hit *= 0.80
    candidate = (t, st - cost - hit, e.sp + min(hit, st - cost))
    if not cost:
      return candidate
    if fallback is None:
      fallback = candidate
  return fallback


def policy(p, e, contact):
  if p.stamina <= 8:
    return "cover"
  if contact is None:
    if e.break_timer > 0.9 or (e.stamina < 9 and e.sp < 40 and (p.stamina >= 16)):
      return "press"
    return "cover"
  _t, left, sp = contact
  if left <= 0:
    return "hold"
  if sp >= 50 or (left >= 12 and p.stamina < 24):
    return "cover"
  if left < 9 and p.stamina > left + 8 and (p.stamina >= 16):
    return "press"
  return "hold"


def counter(p, e, b, lag):
  base = plan(p, e, b, lag)
  d = 1 if p.side == 1 else -1
  if p.is_broken or p.action == "save" or p.frame - p.last_attack >= 24 or (b.vx * d <= 0):
    return base
  if p.stamina >= 24 and e.sp < 50:
    return base
  state = (p.last_attack, b.smash_owner, e.is_broken, e.sp >= 50, p.stamina <= 8)
  if getattr(p, "risk_state", None) != state or p.frame >= p.refresh:
    p.risk_state = state
    p.refresh = p.frame + 4
    p.response = policy(p, e, estimate(e, p, b, lag))
  if p.response == "cover":
    return (600 - 330 * d - p.x, 350 - p.y)
  if p.response == "hold":
    return (600 - 235 * d - p.x, 350 - p.y)
  return (600 - 150 * d - p.x, 350 + 0.28 * (b.y - 350) - p.y)
