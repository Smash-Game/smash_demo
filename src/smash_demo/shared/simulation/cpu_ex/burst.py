"""Validate delayed Speed main inputs against the latest visible flight."""
from math import hypot, sqrt
from .strategy import path, spin_ready
from .corrosion import urgency
from ...rules.player import STAMINA_COST_ON_HIT
from ...rules.skills import POWER_EXTRA_STAMINA_DMG
from ...rules.skills import SPEED_MULTIPLIER
from ...rules.player import PLAYER_CASTLE_CORE_GAP


def sweep(p, e, b, delay=0):
  """Find a fast run THROUGH an off-centre contact, not a stopping point.

  Preview from the movement already committed during input latency; rerun
  from the actual player position at activation. Both vertical directions
  are tested, so an open side is never chosen through a wall.
  """
  d = 1 if p.side == 1 else -1
  active = p.speed_timer > 0
  if (not p.allow_spin or p.is_broken or p.dash_timer or p.recovery_route
      or e.is_broken or b.is_smashed or b.vx*d >= -60*b.scale
      or (b.x-p.x)*d <= 0 or urgency(b,p.side)
      or (not active and (p.slot_cooldowns[2] > 0 or not spin_ready(p,b)))
      or p.stamina < p.stamina_cost(STAMINA_COST_ON_HIT +
          POWER_EXTRA_STAMINA_DMG*(e.power_timer > 0))+13):
    return None
  g = b.geometry
  radius = p.radius+b.radius
  home = g.field_left if d==1 else g.field_right
  limit = g.left_move_limit if d==1 else g.right_move_limit
  speed = p.current_speed * (1 if active else SPEED_MULTIPLIER)
  low, high = g.field_top+b.radius, g.field_bottom-b.radius
  span = high-low
  # Estimate only our own movement during the known reaction delay.
  px, py = p.x, p.y
  if delay:
    dx,dy = p.target[0]-px,p.target[1]-py
    length = hypot(dx,dy)
    if length:
      fraction = min(1,p.current_speed*delay/length)
      px,py = px+dx*fraction,py+dy*fraction
  r = radius-4*b.scale
  best = None
  def legal(x,y):
    return ((x-home)*d >= p.core_radius+PLAYER_CASTLE_CORE_GAP*p.scale
            and (limit-x)*d >= p.core_radius
            and g.field_top+p.radius <= y <= g.field_bottom-p.radius)
  for t,x,y in path(b):
    u=t-delay
    if u < .045:
      continue
    if u > .36 or (x-px)*d < 0:
      break
    distance=(e.x-x)*d
    if distance <= 0:
      continue
    # Small number of normals on both sides: no exhaustive rollouts.
    for offset in (-.52,-.30,.30,.52):
      ny=offset
      nx=d*sqrt(1-ny*ny)
      cx,cy=x-nx*r,y-ny*r
      if not legal(cx,cy):
        continue
      dx,dy=cx-px,cy-py
      length=hypot(dx,dy)
      if length < 25*b.scale or abs(length-speed*u)>max(14*b.scale,speed/45):
        continue
      vx,vy=dx/length,dy/length
      tangent=-vx*ny+vy*nx
      if abs(tangent)<.48 or vx*nx+vy*ny < -.25:
        continue
      # The goal extends past the contact so speed isn't killed there.
      follow=38*b.scale
      tx,ty=cx+vx*follow,cy+vy*follow
      if not legal(tx,ty):
        continue
      raw=y+ny/abs(nx)*distance
      crossing=high-abs((raw-low)%(2*span)-span)
      arrival=t+distance/max(1,2*b.normal_speed*abs(nx))
      ey=e.y+e.vy*min(.18,arrival)
      gap=abs(crossing-ey)-e.radius-b.radius
      # Prefer open angles, large tangential velocity and short precise
      # sweeps. Modest wall penalties avoid blindly picking extreme angles.
      score=.55*gap+105*b.scale*abs(tangent)-.6*abs(length-speed*u)-40*u
      score-=15*b.scale*(not low<=raw<=high)
      if best is None or score>best[0]:
        best=score,tx,ty,t
  return best[1:] if best else None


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
  if action == 'spin':
    return sweep(p,e,b)
  best = None
  for t,x,y in path(b):
    if (x-p.x)*d < 0 and t < .05:
      return None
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
