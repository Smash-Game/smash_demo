"""城際ゾーンにおける腐食時間の蓄積とPlayerへの適用。"""
import math

from smash_demo.shared.rules.player import (
    CORROSION_HOLD_SECONDS,
    CORROSION_INITIAL,
    CORROSION_PER_SECOND,
)


def advance_zone_corrosion(ball, dt, p1, p2) -> None:
  """Advance zone hold timers and apply any resulting corrosion damage."""
  geom = ball.geometry
  in_zone = (
      geom.field_left <= ball.x <= geom.left_move_limit,
      geom.right_move_limit <= ball.x <= geom.field_right,
  )
  for index, player in enumerate((p1, p2)):
    if not in_zone[index]:
      ball.zone_hold_time[index] = 0.0
      continue
    previous = ball.zone_hold_time[index]
    current = previous + dt
    ball.zone_hold_time[index] = current
    crossed = previous < CORROSION_HOLD_SECONDS <= current
    before = max(0.0, previous - CORROSION_HOLD_SECONDS)
    after = max(0.0, current - CORROSION_HOLD_SECONDS)
    amount = (
        (CORROSION_INITIAL if crossed else 0.0)
        + (after - before) * CORROSION_PER_SECOND
    )
    pulse = crossed or math.floor(after + 1e-9) > math.floor(before + 1e-9)
    if amount > 0:
      player.apply_corrosion(amount, flash=pulse)
