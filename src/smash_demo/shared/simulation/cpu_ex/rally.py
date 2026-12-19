from math import hypot

from smash_demo.shared.rules.player import BREAK_SPEED_MULTIPLIER, PLAYER_CASTLE_CORE_GAP
from .strategy import path
from .timing import haste_blocks_smash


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
  for t, x, y in path(b):
    if (x - p.x) * d < 0:
      break
    if t <= delay or abs(x - (p.x + dx)) > radius + 40:
      continue
    reach = (t - delay) * p.current_speed
    for offset in (0, -6, 6, -12, 12, -18, 18, -24, 24):
      front = (radius ** 2 - offset ** 2) ** 0.5
      px, py = x - d * front, y - offset
      if not g.field_top + p.radius <= py <= g.field_bottom - p.radius:
        continue
      if (limit - px) * d < p.core_radius or (px - home) * d < p.core_radius + PLAYER_CASTLE_CORE_GAP:
        continue
      if hypot(px - p.x, py - p.y) > reach:
        continue
      slope = offset / front
      distance = (e.x - x) * d
      if distance <= 0:
        continue
      raw = y + slope * distance
      low, high = g.field_top + b.radius, g.field_bottom - b.radius
      span = high - low
      crossing = high - abs((raw - low) % (2 * span) - span)
      flight = distance * radius / (front * max(1, b.normal_speed))
      castle = (abs(goal - x) - b.radius) * radius / (front * max(1, b.normal_speed))
      if armed:
        castle = min(castle, (castle + p.choice / 60) / 2)
        flight = min(flight, (flight + p.choice / 60) / 2)
      arrival = t + flight
      broken = arrival < e.break_timer
      future_y = e.y + e.vy * min(0.18, arrival)
      block = (e.core_radius if broken else e.radius) + b.radius
      speed = e.current_speed / BREAK_SPEED_MULTIPLIER if e.is_broken else e.current_speed
      recovery = max(0, arrival - max(0.20, e.break_timer))
      clearance = abs(crossing - future_y) * front / radius - block - recovery * speed
      # In a break, take the first safe, short route to the castle.
      urgency = 240 * (t + castle) if e.is_broken else 0
      score = (min(58 if broken else 160, clearance) - urgency - abs(offset) * 0.7 - 25 * (not low <= raw <= high)
               - 0.4 * abs(px - p.x - dx) - 60 * t)
      if best is None or score > best[0]:
        best = (score, px - p.x, py - p.y)
  return best[1:] if best else (dx, dy)


def rally(p, e, b, dx, dy):
  d = 1 if p.side == 1 else -1
  if e.dash_timer > 0:
    p.open_until = p.frame + 90
  opened = p.frame < p.open_until
  if (not p.is_broken and b.vx * d < -60 and not p.action and not p.dash_timer
      and (e.is_broken or p.sp >= 50 or p.stamina >= 25)):
    return attack_return(p, e, b, dx, dy)
  if p.is_broken or b.is_smashed or p.action == "save":
    return (dx, dy)
  ux = d * b.vx
  if ux > 0:
    t = (e.x - b.x) / b.vx
    if 0 < t < 1.4 and b.last_touch_pid == p.pid:
      target = fold(b.y + t * b.vy)
      gap = abs(target - e.y)
      left = e.stamina - e.stamina_cost(4 + 5 * (p.power_timer > t))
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
        left -= e.stamina_cost(9)
      if not p.action and left <= 0 and (p.stamina > 24) and (e.sp < 46) and (t > 0.2):
        dx = d * max(dx * d, 465 - 600 - (p.x - 600) * d)
    return (dx, dy)
  return (dx, dy)
