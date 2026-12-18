from math import hypot

from .timing import haste_blocks_smash


def fold(y):
  return 558 - abs((y - 142) % 832 - 416)


def rally(p, e, b, dx, dy):
  d = 1 if p.side == 1 else -1
  if e.dash_timer > 0:
    p.open_until = p.frame + 90
  opened = p.frame < p.open_until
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
  if p.action or ux >= -60 or p.stamina < 23 or (e.sp >= 50):
    return (dx, dy)
  t = (p.x + dx + d * 46 - b.x) / b.vx
  if not p.motor / 60 + 0.07 < t < 0.85 or (p.x + dx - 600) * d + 600 <= 106:
    return (dx, dy)
  y = p.y + dy
  dist = max(100, (e.x - p.x - dx) * d - 46)
  speed = max(b.normal_speed, 1)
  future = e.y + max(-65, min(65, e.vy * 0.17))
  dash = (
    "Speed" in e.slots[:2] and max(e.slot_cooldowns[:2]) <= t and (e.stamina > 10) and (not opened)
  )
  best = -1000000000.0
  for offset in (-24, -16, -9, 9, 16, 24):
    if not 145 < y - offset < 555:
      continue
    raw = y + dist * offset / 49
    aim = fold(raw)
    flight = hypot(dist, raw - y) / speed
    delta = abs(aim - future)
    margin = delta - e.radius - b.radius - e.current_speed * max(0, flight - 0.21)
    spent = dash and margin > 0
    left = e.stamina - e.stamina_cost(4 + 5 * (p.power_timer > t + flight) + 10 * spent)
    recovery = 0
    for slope, w in ((0, 0.5), (-0.32, 0.25), (0.32, 0.25)):
      reply = fold(aim + slope * dist)
      miss = max(0, abs(reply - y) - p.current_speed * max(0, 2 * flight - 0.24) - 48)
      finish = abs(aim - 350) + 160 - abs(reply - 350) * 0.25
      recovery += w * (0.32 * finish - 1.1 * miss)
    score = (
      delta
      + recovery
      + 60 * spent
      + 95 * (left <= 0)
      + max(0, margin) * (1.5 if not dash else 0.4)
      - 0.16 * abs(raw - y)
    )
    if score > best:
      best = score
      chosen = offset
  if best > -1000000000.0:
    return (dx, dy - chosen)
  return (dx, dy)
