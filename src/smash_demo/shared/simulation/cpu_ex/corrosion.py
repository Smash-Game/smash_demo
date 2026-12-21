"""Corrosion-aware tactics using the observed ball and zone timer."""
from ...rules.player import (
    CORROSION_HOLD_SECONDS, CORROSION_INITIAL, CORROSION_PER_SECOND, MAX_SP,
)
from ..abilities.haste import haste_blocks_smash


def zone_state(b, side):
  d = 1 if side == 1 else -1
  g = b.geometry
  edge = g.left_move_limit if side == 1 else g.right_move_limit
  home = g.field_left if side == 1 else g.field_right
  distance = (edge-b.x)*d
  if distance < 0 or (b.x-home)*d < 0:
    return 0.0,0.0,d
  return getattr(b,"zone_hold_time",(0.0,0.0))[side-1],distance,d


def urgency(b, side):
  """Start responding up to two seconds before the first cap loss."""
  held,distance,d = zone_state(b,side)
  if held <= CORROSION_HOLD_SECONDS-2:
    return 0.0
  if b.vx*d > 0 and held+distance/(b.vx*d) < CORROSION_HOLD_SECONDS:
    return 0.0  # The current return already safely exits the zone.
  return min(1.0,(held-(CORROSION_HOLD_SECONDS-2))/2)


def cap_loss(held, travel):
  return (
      (CORROSION_INITIAL if held < CORROSION_HOLD_SECONDS <= held+travel else 0)
      + CORROSION_PER_SECOND * (
          max(0.0,held+travel-CORROSION_HOLD_SECONDS)
          - max(0.0,held-CORROSION_HOLD_SECONDS)
      )
  )


def escape_smash(p,b,delay):
  """Spend SP defensively when a faster outgoing ball saves real max HP."""
  if (p.sp < MAX_SP or p.is_broken or b.is_smashed
      or b.last_touch_pid != p.pid or haste_blocks_smash(p,b)):
    return False
  held,distance,d = zone_state(b,p.side)
  speed = b.vx*d
  if not held or speed <= 0:
    return False
  eta = distance/speed
  if eta <= delay:
    return False
  normal = cap_loss(held,eta)
  boosted = cap_loss(held,delay+(eta-delay)*.5)
  return normal-boosted >= 4 or (normal >= p.max_hp > boosted)
