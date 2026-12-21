"""V2 offensive choices, V3 post-attack retreat. Preserve the emergency save."""

from .strategy import plan
from .burst import sweep


def hybrid(p, e, b, delay):
  move = plan(p, e, b, delay)
  if p.is_broken or p.action == "save":
    return move
  d = 1 if p.side == 1 else -1
  if p.frame - p.last_attack < 24 and b.vx * d > 0 and (p.stamina < 24 or e.sp >= 50):
    return (600 - 330 * d - p.x, 350 - p.y)
  # Preserve the committed sweep; the skill press owns its follow-through.
  if p.frame <= p.burst_until and p.burst_kind == "spin" and b.vx*d < 0:
    p.action = "spin"
    return p.burst_target[0]-p.x, p.burst_target[1]-p.y
  if p.confirm >= 2 and b.vx*d < 0:
    candidate = sweep(p,e,b,delay if p.speed_timer else p.choice/60)
    if candidate is not None:
      tx,ty,_ = candidate
      p.action = "spin"
      p.aim = (tx-p.x,ty-p.y)
      # Until the delayed cast is validated, keep approaching normally.
      if p.speed_timer:
        return p.aim
  return move
