"""V2 offensive choices, V3 post-attack retreat. Preserve the emergency save."""

from .strategy import plan


def hybrid(p, e, b, delay):
  move = plan(p, e, b, delay)
  if p.is_broken or p.action == "save":
    return move
  d = 1 if p.side == 1 else -1
  if p.frame - p.last_attack < 24 and b.vx * d > 0 and (p.stamina < 24 or e.sp >= 50):
    return (600 - 330 * d - p.x, 350 - p.y)
  return move
