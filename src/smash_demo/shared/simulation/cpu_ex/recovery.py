"""Route around a missed ball, leaving the castle rebound clear."""
from math import hypot
from ...rules.player import PLAYER_CASTLE_CORE_GAP, PLAYER_RADIUS
from .strategy import path


def recover(p, b):
  d = 1 if p.side == 1 else -1
  g = b.geometry
  home = g.field_left if d == 1 else g.field_right
  gap = (b.x - p.x) * d
  if p.is_broken or p.dash_timer or not b.vx:
    return None
  edge = (b.x - home) * d - b.radius
  radius = p.radius + b.radius
  delay = p.motor / 60
  if gap >= 0:
    if b.vx*d >= 0 or gap > abs(b.vx)*delay or p.action == "save":
      return None
    crossing = b.y + b.vy * gap / abs(b.vx)
    if abs(crossing - p.y) < radius + 6:
      return None
  if b.vx * d > 0 and edge > 150 * p.scale:
    return None
  lo = g.field_top + PLAYER_RADIUS * p.scale
  hi = g.field_bottom - PLAYER_RADIUS * p.scale
  # Keep lateral clearance until the player is on the castle side.
  if b.vx * d < 0 and edge > radius:
    for t, x, y in path(b):
      if t <= delay:
        continue
      tx = x - d * radius
      if (tx - home) * d < p.core_radius + PLAYER_CASTLE_CORE_GAP * p.scale:
        break
      if hypot(tx - p.x, y - p.y) > (t - delay) * p.current_speed:
        continue
      for sign in ((1, -1) if p.y >= b.y else (-1, 1)):
        lane = (max(b.y, y) if sign > 0 else min(b.y, y)) + sign * (radius + 8)
        if not lo <= lane <= hi:
          continue
        turn = p.y if (p.y-lane)*sign >= 0 else lane
        distance = abs(turn-p.y) + abs(tx-p.x) + abs(turn-y)
        if distance <= (t-delay)*p.current_speed:
          if abs(turn-p.y) > 3:
            return 0, turn-p.y
          return tx-p.x, 0
  if edge > 150 * p.scale:
    return (0, 0) if gap < 0 else None
  # Fold the projected return through the top and bottom walls.
  travel = (edge + (p.x-home)*d - b.radius if b.vx*d < 0 else -gap)
  h = g.field_bottom - g.field_top - 2*b.radius
  top = g.field_top + b.radius
  y = top+h-abs((b.y + b.vy*min(.65, max(0, travel)/abs(b.vx))-top) % (2*h)-h)
  safe = radius + 16*p.scale
  options = [v for v in (y-safe, y+safe) if lo <= v <= hi]
  if not options:
    return None
  target = min(options, key=lambda v: abs(v-p.y))
  if abs(p.y-y) >= safe:
    return 0, 0
  return 0, target-p.y
