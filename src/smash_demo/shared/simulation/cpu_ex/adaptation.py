from math import hypot

from .anticipate import anticipate
from .rally import fold


def setup(p):
  p.samples = []
  p.seen = -1
  p.fits = [[0.0, 0.0, 0.0] for i in range(3)]
  p.shifts = p.total = 0
  p.safety = 0


def observe(p, e, b):
  if b.hit_count == p.seen:
    return
  p.seen = b.hit_count
  if b.last_touch_pid == e.pid and abs(b.vx) > 50 and (b.vx * (1 if p.side == 1 else -1) < 0):
    found = set()
    angles = []
    for f, angle, y, base, x in reversed(p.samples):
      lag = p.frame - f
      if lag > 22:
        break
      j = 0 if lag <= 5 else 1 if lag <= 11 else 2
      if j in found:
        continue
      found.add(j)
      gap = max(0, abs(b.x - x) - p.radius - b.radius)
      truth = fold(b.y + gap * b.vy / abs(b.vx))
      improve = max(-1, min(1, (abs(base - truth) - abs(y - truth)) / 95))
      if abs(angle) > 0.12 and abs(b.vy) > 0.12 * hypot(b.vx, b.vy):
        angles.append(angle)
        ok = float(angle * b.vy > 0)
        n, c, g = p.fits[j]
        p.fits[j] = [0.93 * n + 1, 0.93 * c + ok, 0.93 * g + improve]
        if not ok and j > 0:
          p.safety = p.frame + 90
    if len(angles) > 1:
      p.total = p.total * 0.92 + 1
      p.shifts = p.shifts * 0.92 + int(min(angles) * max(angles) < 0)
  p.samples.clear()


def adjust(p, e, b, dx, dy):
  x, y = anticipate(p, e, b, dx, dy)
  if (x, y) == (dx, dy):
    return (dx, dy)
  angle = p.read9[2]
  p.samples.append((p.frame, angle, y + p.y, dy + p.y, p.x))
  if len(p.samples) > 10:
    p.samples.pop(0)
  eta = (abs(e.x - b.x) - e.radius - b.radius) / max(1, abs(b.vx))
  j = 0 if eta < 0.09 else 1 if eta < 0.19 else 2
  n, c, g = p.fits[j]
  N, C, _G = map(sum, zip(*p.fits[1:]))
  reliability = (C + 3.2) / (N + 4)
  local = (c + 3 * reliability) / (n + 3)
  shift = p.shifts / (p.total + 4)
  weight = max(0, min(1, (reliability - 0.8) * 6 + (local - 0.85) * 2 + g / (n + 3) - shift * 1.7))
  if p.frame < p.safety:
    weight *= 0.18
  if weight < 0.15:
    return (dx, dy)
  return (dx + (x - dx) * weight, dy + (y - dy) * weight)
