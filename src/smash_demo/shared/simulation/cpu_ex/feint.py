from .rally import fold
from .corrosion import urgency as corrosion_urgency, escape_smash


def setup(p):
  p.trick = None
  p.streak = 0
  p.lastdir = 0
  p.seen11 = -1
  p.cool = 0
  p.cash = -1


def observe(p, e, b):
  d = 1 if p.side == 1 else -1
  if p.seen11 != b.hit_count:
    p.seen11 = b.hit_count
    if b.last_touch_pid == p.pid and b.vx * d > 0:
      sign = (b.vy > 30) - (b.vy < -30)
      p.streak = p.streak + 1 if sign == p.lastdir else 1
      p.lastdir = sign
    p.trick = None
  if e.dash_timer > 0:
    p.cash = p.frame + 72


def decide(p, e, b, dx, dy):
  f = p.frame
  d = 1 if p.side == 1 else -1
  if (p.is_broken or p.action or b.is_smashed or p.dash_timer
      or corrosion_urgency(b,p.side) or escape_smash(p,b,p.choice/60)):
    p.trick = None
    return (dx, dy)
  if d * b.vx > 0:
    if (
      b.last_touch_pid == p.pid
      and 3 in p.requests
      and (e.stamina > 23)
      and (not p.grim_active)
      and (p.sp < 85)
      and (f >= p.cash)
    ):
      eta = (e.x - b.x) / b.vx
      if (
        0.05 < eta - p.choice / 60 < 0.42
        and abs(fold(b.y + b.vy * eta) - e.y) < 55
        and (p.sp >= 50)
      ):
        p.requests.remove(3)
    return (dx, dy)
  if d * b.vx >= -100 or e.sp >= 50 or p.stamina < 26 or e.is_broken:
    p.trick = None
    return (dx, dy)
  t = (p.x + dx + 46 * d - b.x) / b.vx
  u = t - p.motor / 60
  if (
    not p.trick
    and f >= p.cool
    and (0.185 < u < 0.42)
    and (abs(dy) < 80)
    and (194 < p.y + dy < 506)
    and ((p.x + dx - 600) * d + 600 > 110)
  ):
    lure = p.lastdir if p.streak >= 2 and p.lastdir else 1 if e.y + e.vy * 0.15 > 350 else -1
    p.trick = [lure, f + round(t * 60), False]
    p.cool = f + 95
  if p.trick:
    lure, end, cut = p.trick
    if f > end or t < 0 or (b.x - p.x) * d < 35:
      p.trick = None
      return (dx, dy)
    if f + p.motor < end - 8 and (not cut):
      return (dx, dy - lure * 13)
    if not cut:
      p.trick[2] = True
    if 0 < t < 0.65:
      y = fold(b.y + t * b.vy)
      if abs(y - p.y - dy) < 48 and 165 < y < 535:
        reach = max(120, abs(e.x - p.x - dx) - 46)
        offset = max(10, min(24, (y - 350 + 184 * lure) * lure * 50 / reach))
        return (dx, y - p.y + lure * offset)
  return (dx, dy)
