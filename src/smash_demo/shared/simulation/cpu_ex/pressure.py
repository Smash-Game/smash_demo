def pressure(p, e, b, dx, dy):
  d = 1 if p.side == 1 else -1
  if p.action or p.is_broken or b.is_smashed or (p.stamina < 23):
    return (dx, dy)
  if (
    b.vx * d > 0 and p.stamina >= 32 and (e.stamina < 23 or e.is_broken or (p.sp >= 50 and e.sp < 50)) and ((e.x - b.x) * d > 100)
  ):
    dx = d * max(dx * d, 458 - (p.x - 600) * d - 600)
  return (dx, dy)
