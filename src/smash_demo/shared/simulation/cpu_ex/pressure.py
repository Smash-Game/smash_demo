def pressure(p, e, b, dx, dy):
  d = 1 if p.side == 1 else -1
  if p.action or p.is_broken or b.is_smashed or (p.stamina < 23) or (e.sp >= 50):
    return (dx, dy)
  if b.vx * d < -60 and (b.x - p.x) * d > 50 and ((p.x + dx - 600) * d + 600 > 106):
    eta = (b.x - p.x - dx - 46 * d) / -b.vx
    if p.motor / 60 + 0.07 < eta < 0.85:
      y = p.y + dy
      future = e.y + max(-65, min(65, e.vy * 0.17))
      sign = 1 if future < 350 else -1
      if y < 205:
        sign = 1
      if y > 495:
        sign = -1
      return (dx, dy - sign * 19)
  if (
    b.vx * d > 0 and p.stamina >= 32 and (e.stamina < 23 or e.is_broken) and ((e.x - b.x) * d > 100)
  ):
    dx = d * max(dx * d, 458 - (p.x - 600) * d - 600)
  return (dx, dy)
