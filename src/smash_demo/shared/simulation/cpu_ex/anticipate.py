"""Read an approaching opponent contact using visible state, singles."""

from math import sqrt

from .rally import fold


def anticipate(p, e, b, dx, dy):
  d = 1 if p.side == 1 else -1
  speed = d * b.vx
  if speed < 75 or p.is_broken or e.is_broken or p.action or p.dash_timer:
    return (dx, dy)
  x = d * (e.x - b.x)
  y = e.y - b.y
  R = e.radius + b.radius
  if x <= 0 or x > R + 0.36 * (speed + e.current_speed) or x * x + y * y <= R * R:
    return (dx, dy)
  slope, _ = p.habits.predict(e)
  choices = []
  vx = e.vx * d
  vy = e.vy
  steer = max(-e.current_speed, min(e.current_speed, (b.vy * max(0, (x - R) / speed) - y) * 7))
  for u, v, w in [
    (vx, vy, 4),
    (0.45 * vx, 0.45 * vy, 2),
    (0.6 * vx, steer, 2),
    (vx, vy - 105, 1),
    (vx, vy + 105, 1),
  ]:
    a = speed - u
    h = b.vy - v
    dot = x * a + y * h
    norm = a * a + h * h
    discr = dot * dot - norm * (x * x + y * y - R * R)
    if discr <= 0 or dot <= 0:
      continue
    t = (dot - sqrt(discr)) / norm
    if t > 0.36:
      continue
    cy = b.y + b.vy * t
    if not 142 < cy < 558:
      continue
    nx = (x - a * t) / R
    ny = (h * t - y) / R
    if nx < 0.26:
      continue
    gap = max(35, d * (b.x - p.x) + speed * t - p.radius - b.radius)
    spin = max(-0.85, min(0.85, (v * nx + u * ny) * 0.0016))
    offset = spin * max(0, gap - 160) ** 2 / (2 * max(1, b.normal_speed))
    target = fold(cy + gap * ny / nx + offset)
    choices.append((w, target, ny, t))
  if not choices:
    return (dx, dy)
  total = sum(q[0] for q in choices)
  mean, angle, eta = [sum(q[0] * q[i] for q in choices) / total for i in (1, 2, 3)]
  spread = sum((w * abs(z - mean) for w, z, _, _ in choices)) / total
  trust = total / 10 * max(0, 1 - spread / 145) * (1 - 0.85 * eta)
  if b.curve_rate:
    trust *= 0.75
  if angle * slope < -0.035:
    trust *= 0.84
  if trust < 0.22:
    return (dx, dy)
  p.read9 = (b.hit_count, p.frame, angle, trust)
  if trust > 0.68 and p.stamina >= 32 and (e.sp < 50):
    mean += 14 if e.y > 350 else -14
    dx += d * min(25, max(0, 455 - 600 - (p.x - 600) * d))
  gain = min(0.91, trust * 1.16)
  return (dx, dy + (mean - p.y - dy) * gain)
