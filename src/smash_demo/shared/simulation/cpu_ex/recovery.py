"""Approach the castle side of a moving ball using only EX observations."""
from math import cos, sin, radians, hypot

from ...rules.player import PLAYER_CASTLE_CORE_GAP, PLAYER_RADIUS
from .strategy import path

# Sweep from a direct run to a lateral cut. The first clear heading
# approximates the tangent to the moving contact circle.
HEADINGS = tuple((cos(radians(a)), sin(radians(a))) for a in range(0, 91, 10))


def recover(p, b):
  d = 1 if p.side == 1 else -1
  gap = (b.x - p.x) * d
  radius = p.radius + b.radius
  route = p.recovery_route
  if p.is_broken or p.dash_timer or gap >= radius:
    p.recovery_route = None
    return None
  g = b.geometry
  home = g.field_left if d == 1 else g.field_right
  delay = p.motor / 60
  if route is None:
    if gap >= 0:
      if b.vx*d >= 0 or gap > abs(b.vx)*delay or p.action == "save":
        return None
      if abs(b.y + b.vy*gap/abs(b.vx) - p.y) < radius + 6:
        return None
    elif b.vx*d > 0 and (b.x-home)*d > 150*p.scale + b.radius:
      return None

  lo = g.field_top + PLAYER_RADIUS * p.scale
  hi = g.field_bottom - PLAYER_RADIUS * p.scale
  back = home + d * (p.core_radius + PLAYER_CASTLE_CORE_GAP * p.scale)
  speed = p.current_speed
  # Approximate travel under the existing command before the new input arrives.
  dx, dy = p.target[0]-p.x, p.target[1]-p.y
  ratio = min(1, speed*delay/max(1, hypot(dx, dy)))
  px, py = p.x + ratio*dx, p.y + ratio*dy
  samples = []
  last = (b.x, b.y)
  for t, x, y in path(b, rebound=True):
    if t <= delay:
      last = (x, y)
    else:
      samples.append((speed*(t-delay), x, y))
  if not samples:
    return None
  preferred = 1 if py >= samples[0][2] else -1
  signs = (route[0],) if route else (preferred, -preferred)
  margin = radius + 7*p.scale
  # Earliest reachable position one contact radius on the home side.
  intercept = next(((x-d*radius, y) for reach, x, y in samples
                    if (x-back)*d >= radius and hypot(x-d*radius-px, y-py) <= reach), None)
  best = None
  for sign in signs:
    for index, (forward, lateral) in enumerate(HEADINGS):
      clearance = margin
      rx, ry = px-last[0], py-last[1]
      for travel, x, y in samples:
        # A short steering horizon lets us turn toward the normal intercept
        # once past the tangent instead of committing to a straight dash.
        if travel > speed*.35:
          break
        tx = back + d*max(0, (px-back)*d - forward*travel)
        ty = max(lo, min(hi, py + sign*lateral*travel))
        # Closest point on the relative motion segment, including fast smashes.
        ux, uy = tx-x-rx, ty-y-ry
        u = max(0, min(1, -(rx*ux+ry*uy)/max(1e-9, ux*ux+uy*uy)))
        clearance = min(clearance, hypot(rx+u*ux, ry+u*uy))
        rx, ry = tx-x, ty-y
        if (x-tx)*d >= margin:
          break
      score = clearance - index * .8
      if intercept:
        lead = min(speed*.24, hypot(intercept[0]-px, intercept[1]-py))
        score -= .035*hypot(px-d*forward*lead-intercept[0], py+sign*lateral*lead-intercept[1])
      if clearance < margin:
        # If contact is already inevitable, favour separation on the next step.
        score += .25 * min(margin, hypot(rx, ry))
      if route:
        score -= abs(index-route[1]) * .6
      if best is None or score > best[0]:
        best = score, sign, index
      if clearance >= margin:
        break
  _, sign, index = best
  if route:
    index = max(route[1]-2, min(route[1]+2, index))
  p.recovery_route = sign, index
  forward, lateral = HEADINGS[index]
  length = speed*.24
  tx = back + d*max(0, (px-back)*d - forward*length)
  ty = max(lo, min(hi, py + sign*lateral*length))
  return min(0, (tx-p.x)*d)*d, sign*max(0, (ty-p.y)*sign)
