from math import hypot

from smash_demo.shared.rules.player import BREAK_SPEED_MULTIPLIER, PLAYER_CASTLE_CORE_GAP, STAMINA_COST_ON_HIT, SMASH_EXTRA_STAMINA_COST
from smash_demo.shared.rules.skills import POWER_EXTRA_STAMINA_DMG
from .strategy import path
from .timing import haste_blocks_smash
from .corrosion import urgency as corrosion_urgency


def fold(y):
  return 558 - abs((y - 142) % 832 - 416)


def attack_return(p, e, b, dx, dy):
  """Choose a reachable contact normal. Never steer the physical ball."""
  d = 1 if p.side == 1 else -1
  radius = p.radius + b.radius
  delay = p.motor / 60
  g = b.geometry
  best = None
  limit = g.left_move_limit if d == 1 else g.right_move_limit
  home = g.field_left if d == 1 else g.field_right
  goal = g.field_right if d == 1 else g.field_left
  armed = p.sp >= 50 and not haste_blocks_smash(p, b)
  speed = p.current_speed
  enemy_broken = e.is_broken
  enemy_speed = e.current_speed / BREAK_SPEED_MULTIPLIER if enemy_broken else e.current_speed
  enemy_break = e.break_timer
  recovery_start = max(.20,enemy_break)
  low,high = g.field_top+b.radius,g.field_bottom-b.radius
  span = high-low
  normal_speed = max(1,b.normal_speed)
  normals = [(offset,(radius**2-offset**2)**.5) for offset in (0,-6,6,-12,12,-18,18,-24,24)]
  base_x = p.x+dx
  corrosion = corrosion_urgency(b,p.side)
  prior = getattr(p,"return_goal",None)
  for t, x, y in path(b):
    if (x - p.x) * d < 0:
      break
    if t <= delay or abs(x - base_x) > radius + 40:
      continue
    reach = (t - delay) * speed
    distance = (e.x-x)*d
    if distance <= 0:
      continue
    for offset,front in normals:
      px, py = x - d * front, y - offset
      if not g.field_top + p.radius <= py <= g.field_bottom - p.radius:
        continue
      if (limit - px) * d < p.core_radius or (px - home) * d < p.core_radius + PLAYER_CASTLE_CORE_GAP:
        continue
      if hypot(px - p.x, py - p.y) > reach:
        continue
      slope = offset / front
      raw = y + slope * distance
      crossing = high - abs((raw - low) % (2 * span) - span)
      flight = distance * radius / (front * normal_speed)
      castle = (abs(goal - x) - b.radius) * radius / (front * normal_speed)
      if armed:
        castle = min(castle, (castle + p.choice / 60) / 2)
        flight = min(flight, (flight + p.choice / 60) / 2)
      arrival = t + flight
      broken = arrival < enemy_break
      future_y = e.y + e.vy * min(0.18, arrival)
      block = (e.core_radius if broken else e.radius) + b.radius
      recovery = max(0, arrival - recovery_start)
      clearance = abs(crossing - future_y) * front / radius - block - recovery * enemy_speed
      # In a break, take the first safe, short route to the castle.
      urgency = 240 * (t + castle) if enemy_broken else 0
      score = (min(58 if broken else 160, clearance) - urgency - abs(offset) * 0.7 - 25 * (not low <= raw <= high)
               - 0.4 * abs(px - p.x - dx) - 60 * t)
      if corrosion:
        # Account for the time to get the ball across the zone boundary,
        # not only the quality of the attack at the far castle.
        exit_eta = t+max(0,(limit-x)*d)*radius/(front*normal_speed)
        score -= 200*corrosion*exit_eta
      if prior is not None:
        # Nearly equal lines should not flip between different hit points.
        score -= min(35,.30*hypot(px-prior[0],py-prior[1]))
      if best is None or score > best[0]:
        best = (score, px - p.x, py - p.y)
  p.return_goal = (p.x+best[1],p.y+best[2]) if best else None
  return best[1:] if best else (dx, dy)


def _valid_return_goal(p,b,goal):
  """Validate the committed point using current observations, not old aim."""
  gx,gy = goal
  d = 1 if p.side == 1 else -1
  radius = p.radius+b.radius
  distance = hypot(gx-p.x,gy-p.y)
  delay = p.motor/60
  speed = p.current_speed
  if (b.x-gx)*d < 0:
    return False
  for t,x,y in path(b):
    if (x-gx)*d < 0:
      break
    if (hypot(x-gx,y-gy) <= radius+5*p.scale
        and distance <= max(0,t-delay)*speed+10*p.scale):
      return True
  return False


def committed_return(p,e,b,dx,dy):
  # A full search every third tick is sufficient between ordinary
  # observations. Re-evaluate immediately if the goal becomes invalid,
  # a new flight arrives or the defender changes state.
  state = (b.hit_count,b.smash_owner,b.last_touch_pid,e.is_broken,
           p.sp>=50,p.is_broken,p.radius,e.radius,p.speed_timer>0,e.speed_timer>0,
           b.vx>0,corrosion_urgency(b,p.side)>.5)
  motion = (b.vx,b.vy,b.curve_rate)
  old_motion = getattr(p,"return_motion",motion)
  sudden = (abs(motion[0]-old_motion[0])>80*b.scale
            or abs(motion[1]-old_motion[1])>80*b.scale
            or abs(motion[2]-old_motion[2])>.25)
  goal = getattr(p,"return_goal",None)
  same = getattr(p,"return_state",None)==state and not sudden
  valid = same and goal is not None and _valid_return_goal(p,b,goal)
  if same and p.frame < getattr(p,"return_refresh",-1) and (goal is None or valid):
    return (goal[0]-p.x,goal[1]-p.y) if goal is not None else (dx,dy)
  p.return_state = state
  p.return_motion = motion
  p.return_refresh = p.frame+3
  p.return_goal = goal if valid else None
  move = attack_return(p,e,b,dx,dy)
  if p.return_goal is None and valid:
    p.return_goal = goal
    return goal[0]-p.x,goal[1]-p.y
  return move


def rally(p, e, b, dx, dy):
  d = 1 if p.side == 1 else -1
  if e.dash_timer > 0:
    p.open_until = p.frame + 90
  opened = p.frame < p.open_until
  if (not p.is_broken and b.vx * d < -60 and not p.action and not p.dash_timer
      and (e.is_broken or p.sp >= 50 or p.stamina >= 25)):
    return committed_return(p, e, b, dx, dy)
  p.return_goal = None
  p.return_state = None
  if p.is_broken or b.is_smashed or p.action == "save":
    return (dx, dy)
  ux = d * b.vx
  if ux > 0:
    t = (e.x - b.x) / b.vx
    if 0 < t < 1.4 and b.last_touch_pid == p.pid:
      target = fold(b.y + t * b.vy)
      gap = abs(target - e.y)
      left = e.stamina - e.stamina_cost(STAMINA_COST_ON_HIT + POWER_EXTRA_STAMINA_DMG * (p.power_timer > t))
      can = p.sp >= 50 and (not haste_blocks_smash(p, b))
      if (
        can
        and 3 not in p.requests
        and (0.04 < t - p.choice / 60 < 0.46)
        and (opened or left <= 10 or gap > 85 or (p.frame - p.last_attack < 36))
        and (142 < b.y + t * b.vy < 558)
      ):
        p.requests.append(3)
      if 3 in p.requests and t > p.choice / 60:
        left -= e.stamina_cost(SMASH_EXTRA_STAMINA_COST)
      if not p.action and left <= 0 and (p.stamina > 24) and (e.sp < 46) and (t > 0.2):
        dx = d * max(dx * d, 465 - 600 - (p.x - 600) * d)
    return (dx, dy)
  return (dx, dy)
