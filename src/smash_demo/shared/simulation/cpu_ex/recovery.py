"""Approach the castle side of a moving ball using only EX observations."""
from math import cos, sin, radians, hypot

from ...rules.player import (
    PLAYER_BASE_SPEED, PLAYER_CASTLE_CORE_GAP, PLAYER_RADIUS,
    SMASH_EXTRA_STAMINA_COST, STAMINA_COST_ON_HIT,
)
from ...rules.skills import (
    DASH_DISTANCE, DASH_DURATION, DASH_SPEED_GROWTH_RATIO, POWER_EXTRA_STAMINA_DMG,
)
from .strategy import path

# Sweep from a direct run to a lateral cut. The first clear heading
# approximates the tangent to the moving contact circle.
HEADINGS = tuple((cos(radians(a)), sin(radians(a))) for a in range(0, 91, 10))


def recover(p, b):
  d = 1 if p.side == 1 else -1
  gap = (b.x - p.x) * d
  radius = p.radius + b.radius
  route = p.recovery_route
  if p.is_broken or gap >= radius:
    p.recovery_route = None
    return None
  if p.dash_timer and route is None:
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
  if p.dash_timer:
    # Forecast the position at the end of the committed dash before steering.
    # Its fixed side survives the dash; the following command can then turn
    # towards the castle instead of continuing a stale lateral movement.
    travel = _dash_distance(p) * min(delay, p.dash_timer) / DASH_DURATION
    px = back + d * max(0, (p.x-back)*d + p.dash_direction[0]*travel*d)
    py = max(lo, min(hi, p.y+p.dash_direction[1]*travel))
  else:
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



def _dash_distance(p):
  return DASH_DISTANCE * p.scale * (
      1 + DASH_SPEED_GROWTH_RATIO * (p.current_speed / (PLAYER_BASE_SPEED * p.scale) - 1))


def blink_direction(p, e, b, delay=0, move=None):
  """A fixed-side detour blink; compare it against continuing on foot.

  At selection time the player is projected along its current recovery
  command until the skill delay. At execution time delay is zero and the
  direction is recomputed from the latest observation, never from queued aim.
  """
  if (p.recovery_route is None or p.is_broken or p.dash_timer
      or p.booom_flinch_timer > 0 or "Speed" not in p.slots[:2]
      or max(p.slot_cooldowns[:2]) > delay or hypot(b.vx, b.vy) < 1):
    return None
  cost = STAMINA_COST_ON_HIT
  if b.is_smashed and b.smash_owner != p.pid:
    cost += SMASH_EXTRA_STAMINA_COST
  if e.power_timer > 0:
    cost += POWER_EXTRA_STAMINA_DMG
  if p.stamina <= p.stamina_cost(10 + cost):
    return None

  d = 1 if p.side == 1 else -1
  sign, heading = p.recovery_route
  g = b.geometry
  radius = p.radius + b.radius
  margin = radius + 7 * p.scale
  speed = p.current_speed
  dash_distance = _dash_distance(p)
  home = g.field_left if d == 1 else g.field_right
  limit = g.left_move_limit if d == 1 else g.right_move_limit
  back = home + d * (p.core_radius + PLAYER_CASTLE_CORE_GAP * p.scale)
  front = limit - d * p.core_radius
  lo, hi = g.field_top + PLAYER_RADIUS * p.scale, g.field_bottom - PLAYER_RADIUS * p.scale

  def position(px, py, dx, dy):
    return (back + d * max(0, min((front-back)*d, (px+dx-back)*d)),
            max(lo, min(hi, py+dy)))

  px, py = p.x, p.y
  if move is not None and delay:
    # Movement also has latency: continue the active command until the new
    # recovery command arrives. Only then budget walking on the detour.
    lag = min(delay, p.motor/60)
    dx, dy = p.target[0]-px, p.target[1]-py
    travel = min(1, speed*lag/max(1, hypot(dx, dy)))
    px, py = position(px, py, dx*travel, dy*travel)
    dx, dy = move
    travel = min(1, speed*(delay-lag)/max(1, hypot(dx, dy)))
    px, py = position(px, py, dx*travel, dy*travel)

  # Interpolate the observed trajectory at the exact blink start/end.
  # Existing path() includes vertical walls, spin, and castle rebounds.
  samples = [(0, b.x, b.y)] + list(path(b, rebound=True))
  def ball_at(t):
    for (t0, x0, y0), (t1, x1, y1) in zip(samples, samples[1:]):
      if t <= t1:
        u = (t-t0)/(t1-t0)
        return x0+(x1-x0)*u, y0+(y1-y0)*u
    return samples[-1][1:]
  bx, by = ball_at(delay)
  if (bx-px)*d >= radius:
    return None  # Already recovered or likely to recover before input.
  steps = [(t, *ball_at(delay+t)) for t in
           (0, 1/30, 2/30, 3/30, 4/30, 5/30, DASH_DURATION)]

  def remaining(x, y, bx, by):
    # Once safely castle-side, the regular return planner takes over.
    gap = (bx-x)*d
    if gap >= radius:
      return 0
    lateral = max(0, margin - sign*(y-by))
    return max(0, margin-gap) + lateral

  def evaluate(index, travel):
    forward, lateral = HEADINGS[index]
    rx, ry = px-bx, py-by
    # Do not blink through the ball. Test the closest separation of the
    # relative motion segment, not just the endpoints.
    initial = hypot(rx, ry)
    if initial < radius:
      return None
    for t, x, y in steps[1:]:
      fraction = t/DASH_DURATION
      tx, ty = position(px, py, -d*forward*travel*fraction, sign*lateral*travel*fraction)
      dx, dy = tx-x-rx, ty-y-ry
      u = max(0, min(1, -(rx*dx+ry*dy)/max(1e-9, dx*dx+dy*dy)))
      if hypot(rx+u*dx, ry+u*dy) < radius:
        return None
      rx, ry = tx-x, ty-y
    return remaining(tx, ty, x, y)

  walk = evaluate(heading, speed*DASH_DURATION)
  # If walking is safe, require a meaningful improvement; if it is not,
  # compare against its nominal progress rather than spending on every miss.
  if walk is None:
    forward, lateral = HEADINGS[heading]
    wx, wy = position(px, py, -d*forward*speed*DASH_DURATION,
                     sign*lateral*speed*DASH_DURATION)
    walk = remaining(wx, wy, *steps[-1][1:])
  if walk == 0:
    return None
  best = None
  for index, (forward, lateral) in enumerate(HEADINGS):
    left = evaluate(index, dash_distance)
    if left is None or walk-left < min(walk, 15*p.scale):
      continue
    score = left + abs(index-heading)*2*p.scale
    if best is None or score < best[0]:
      best = score, (-d*forward, sign*lateral)
  return best[1] if best is not None else None
