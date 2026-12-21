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


# The decision can be made before the actual pass, without removing the
# simulation's normal motor/skill delays.
EARLY_PASS_HORIZON = .42
STEER_HORIZON = .30


def _bounds(p, b):
  d = 1 if p.side == 1 else -1
  g = b.geometry
  home = g.field_left if d == 1 else g.field_right
  back = home + d * (p.core_radius + PLAYER_CASTLE_CORE_GAP*p.scale)
  front = (g.left_move_limit if d == 1 else g.right_move_limit) - d*p.core_radius
  lo = g.field_top + PLAYER_RADIUS*p.scale
  hi = g.field_bottom - PLAYER_RADIUS*p.scale
  return d, back, front, lo, hi


def _clamp_position(x, y, bounds):
  d, back, front, lo, hi = bounds
  return (back + d*max(0, min((front-back)*d, (x-back)*d)),
          max(lo, min(hi, y)))


def _project_player(p, t, bounds):
  """Continue committed input until the next motor command can execute."""
  if p.dash_timer:
    travel = _dash_distance(p)*min(t,p.dash_timer)/DASH_DURATION
    return _clamp_position(p.x+p.dash_direction[0]*travel,
                           p.y+p.dash_direction[1]*travel, bounds)
  dx, dy = p.target[0]-p.x, p.target[1]-p.y
  u = min(1, p.current_speed*t/max(1e-9,hypot(dx,dy)))
  return _clamp_position(p.x+dx*u,p.y+dy*u,bounds)


def _direct_contact(p, b, points, bounds, delay):
  """Can we still return the incoming ball on its front (castle) side?"""
  d, back, front, lo, hi = bounds
  radius = p.radius+b.radius
  px, py = _project_player(p,delay,bounds)
  speed = p.current_speed
  for t, x, y in points:
    if t > EARLY_PASS_HORIZON:
      break
    # Once the ball passes our original x, use the detour, not a late chase.
    if (x-p.x)*d < 0:
      break
    if t <= delay:
      tx, ty = _project_player(p,t,bounds)
      if (x-tx)*d >= 0 and hypot(x-tx,y-ty) <= radius:
        return True
      continue
    reach = speed*(t-delay)
    # Several possible normals on the front of the aura, including
    # off-centre returns and the actual (clamped) vertical field limits.
    for offset in (0, -.5, .5, -.8, .8):
      oy = offset*radius*.9
      ox = (radius*.9)**2-oy**2
      tx, ty = _clamp_position(x-d*ox**.5, y+oy, bounds)
      if (x-tx)*d >= 0 and hypot(x-tx,y-ty) <= radius and hypot(tx-px,ty-py) <= reach:
        return True
  return False


def _will_pass(p, b, points, bounds, delay):
  d = bounds[0]
  gap = (b.x-p.x)*d
  if gap < 0 or b.vx*d >= 0:
    return False
  # Only commit when the observed trajectory predicts a real near-term miss.
  # The sampled path includes walls and spin, unlike a linear Y extrapolation.
  if not any(t <= EARLY_PASS_HORIZON and (x-p.x)*d <= 0
             for t,x,y in points):
    return False
  return not _direct_contact(p,b,points,bounds,delay)



def _retreat_intercept(p, b, bounds, delay):
  """When the ball is still ahead, run to a deeper return, not away from Y."""
  d, back, front, lo, hi = bounds
  px, py = _project_player(p,delay,bounds)
  radius = p.radius+b.radius
  best = None
  speed = p.current_speed
  # Before the castle rebound, search for a reachable contact from behind
  # the ball. If none fits, minimize the remaining distance to that contact.
  for t,x,y in path(b):
    if t <= delay:
      continue
    for offset in (0,-.5,.5):
      oy = offset*radius
      ox = ((radius*.93)**2-oy**2)**.5
      tx,ty = _clamp_position(x-d*ox,y+oy,bounds)
      if (tx-p.x)*d >= 0 or (x-tx)*d < 0 or hypot(x-tx,y-ty) > radius:
        continue
      reach = speed*(t-delay)
      missing = max(0,hypot(tx-px,ty-py)-reach)
      score = missing + speed*.10*t
      if best is None or score < best[0]:
        best = score,tx,ty
  if best:
    return best[1]-p.x,best[2]-p.y
  return None

def _detour_sides(p, b, bounds, px, points, delay, preferred):
  """A path is infeasible if the player centre cannot fit past the aura."""
  _, _, _, lo, hi = bounds
  radius = p.radius+b.radius
  # Consider the ball now and while the player can be crossing its x.
  # A wall side must have a whole contact radius of usable centre space.
  ys = [b.y]
  near = radius+p.current_speed*STEER_HORIZON
  ys += [y for t,x,y in points if delay <= t <= delay+STEER_HORIZON
         and abs(x-px) <= near]
  room = {-1: min(y-lo for y in ys), 1: min(hi-y for y in ys)}
  legal = [s for s in (preferred,-preferred) if room[s] >= radius+7*p.scale]
  if legal:
    return legal, room
  # A fast vertical rebound can make *both* sides temporarily restricted;
  # choose the larger corridor instead of stopping at a clipped target.
  if room[preferred] > 0 and room[preferred] >= room[-preferred]-12*p.scale:
    return [preferred],room
  return [max((preferred,-preferred),key=lambda s:room[s])],room


def recover(p, b):
  bounds = _bounds(p,b)
  d, back, front, lo, hi = bounds
  gap = (b.x-p.x)*d
  radius = p.radius+b.radius
  route = p.recovery_route
  if p.is_broken:
    p.recovery_route = None
    p.recovery_early = False
    return None
  if route and gap < 0:
    p.recovery_early = False
  if route and gap >= radius and not getattr(p,"recovery_early",False):
    p.recovery_route = None
    return None
  if p.dash_timer and route is None:
    return None
  delay = p.motor/60
  # Avoid trajectory work during ordinary rallies far in front of us.
  if gap >= radius and (b.vx*d >= 0 or gap > max(0,-b.vx*d)*EARLY_PASS_HORIZON+radius):
    p.recovery_route = None
    p.recovery_early = False
    return None
  points = list(path(b,rebound=True))
  early = _will_pass(p,b,points,bounds,delay)
  if gap >= radius and not early:
    p.recovery_route = None
    p.recovery_early = False
    return None
  if route is None and gap >= 0 and not early:
    return None
  if route is None:
    p.recovery_early = early and gap >= 0

  speed = p.current_speed
  px, py = _project_player(p,delay,bounds)
  samples = []
  last = (b.x,b.y)
  for t,x,y in points:
    if t <= delay:
      last = (x,y)
    elif t <= delay+STEER_HORIZON:
      samples.append((speed*(t-delay),x,y))
  if not samples:
    return None

  preferred = route[0] if route else (1 if py >= samples[0][2] else -1)
  signs,_room = _detour_sides(p,b,bounds,px,points,delay,preferred)
  # Keep the chosen side unless the field/ball path makes it impossible.
  # This avoids oscillation as the observed ball jitters or rebounds.
  if route and route[0] in signs:
    signs = [route[0]]
  if gap >= 0 and p.recovery_early and b.vx*d < 0:
    # A deeper front-side contact need not go around the ball at all.
    # Once the ball actually passes us, use the swept detour below.
    approach = _retreat_intercept(p,b,bounds,delay)
    if approach is not None:
      p.recovery_route = signs[0],0
      return approach
  margin = radius+7*p.scale
  best = None
  for sign in signs:
    for index,(forward,lateral) in enumerate(HEADINGS):
      rx,ry = px-last[0],py-last[1]
      clearance = hypot(rx,ry)
      clear_time = None
      tx,ty = px,py
      for travel,x,y in samples:
        tx,ty = _clamp_position(px-d*forward*travel,
                                 py+sign*lateral*travel,bounds)
        ux,uy = tx-x-rx,ty-y-ry
        u = max(0,min(1,-(rx*ux+ry*uy)/max(1e-9,ux*ux+uy*uy)))
        # Check the swept segment even if its endpoint reaches the safe
        # side: do not take a shortcut through the ball.
        clearance = min(clearance,hypot(rx+u*ux,ry+u*uy))
        rx,ry = tx-x,ty-y
        if (x-tx)*d >= radius:
          clear_time = travel/speed if speed else STEER_HORIZON
          break

      progress = (px-tx)*d
      separation = sign*(ty-y)
      remaining = max(0,margin-(x-tx)*d)+max(0,margin-separation)
      # Safe directions beat risky ones. Among them prefer finishing the
      # detour early, or making real castle-side progress right away.
      # Penalize wall-clipped motion even when the ball alone moves away.
      unsafe = max(0,radius-clearance)
      clipped = max(0,travel-hypot(tx-px,ty-py))
      score = (-(remaining if clear_time is None else 0)
               + .28*progress - 4*unsafe - .4*clipped
               - (clear_time if clear_time is not None else STEER_HORIZON+.10)*speed
               - .7*index)
      if route and route[0] == sign:
        score -= .8*abs(index-route[1])
      if best is None or score > best[0]:
        best = score,sign,index
  _,sign,index = best
  # No forced index-rate limit: the correct tangent may change sharply
  # at a rebound. The side lock supplies stability, not a delayed turn.
  p.recovery_route = sign,index
  forward,lateral = HEADINGS[index]
  length = speed*.24
  tx,ty = _clamp_position(px-d*forward*length,py+sign*lateral*length,bounds)
  # Queue a concrete castleward target; never turn back towards the enemy
  # because a stale projected target happens to lie on the other side.
  return min(0,(tx-p.x)*d)*d, sign*max(0,(ty-p.y)*sign)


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
  sides,room = _detour_sides(p,b,_bounds(p,b),px,samples[1:],delay,sign)
  if sign not in sides or room[sign] < radius:
    return None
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
