"""Validate delayed Speed main inputs against the latest visible flight."""
from math import hypot
from .strategy import path, spin_ready
from ...rules.skills import SPEED_MULTIPLIER
from ...rules.player import PLAYER_CASTLE_CORE_GAP


def target(p, e, b, action):
  d = 1 if p.side == 1 else -1
  if (action not in ('save', 'spin') or b.vx*d >= 0 or (b.x-p.x)*d <= 0
      or p.is_broken or p.speed_timer or p.slot_cooldowns[2] > 0 or p.recovery_route):
    return None
  g = b.geometry
  home = g.field_left if d == 1 else g.field_right
  limit = g.left_move_limit if d == 1 else g.right_move_limit
  v = p.current_speed
  reach = p.radius + b.radius
  if action == 'spin' and (not spin_ready(p,b) or e.is_broken or p.stamina < 18):
    return None
  best = None
  for t,x,y in path(b):
    if (x-p.x)*d < 0 and t < .05:
      return None
    if action == 'spin':
      if t > .17:
        break
      # Approach off centre, sweeping across the ball toward open space.
      side = 1 if e.y >= g.center_y else -1
      tx, ty = x-d*(reach-10), y+side*23
      if not g.field_top+p.radius <= ty <= g.field_bottom-p.radius:
        continue
      if (tx-p.x)*d < 6 or (limit-tx)*d < p.core_radius:
        continue
      if abs(ty-p.y) < 14 or hypot(tx-p.x,ty-p.y) > v*SPEED_MULTIPLIER*t+5:
        continue
      return tx, ty, t
    if (x-home)*d < p.core_radius+PLAYER_CASTLE_CORE_GAP*p.scale:
      break
    tx = x-d*min(reach*.62,(x-home)*d-p.core_radius-PLAYER_CASTLE_CORE_GAP*p.scale)
    tx = min(tx, limit-p.core_radius) if d==1 else max(tx,limit+p.core_radius)
    if (x-tx)*d > reach:
      continue
    if hypot(tx-p.x,y-p.y) <= v*t+12:
      return None
    if best is None and t <= .4 and hypot(tx-p.x,y-p.y) <= v*SPEED_MULTIPLIER*t:
      best = tx, y, t
  return best
