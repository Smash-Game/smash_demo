"""Playerのノックバック、ダッシュ、移動、フィールド制限。"""
import math
from smash_demo.shared.simulation.abilities.drinker import wobble_drift

from smash_demo.shared.rules.player import (
    MOUSE_MAX_SPEED_MULTIPLIER,
    PLAYER_BASE_SPEED,
    PLAYER_CASTLE_CORE_GAP,
    PLAYER_RADIUS,
)
from smash_demo.shared.rules.skills import (
    DASH_DISTANCE,
    DASH_DURATION,
    DASH_SPEED_GROWTH_RATIO,
)


def apply_player_movement(
    player, dt, dx, dy, move_override, flinch, old_position
) -> None:
  """Apply already-decided movement input and update Player velocity."""
  old_x, old_y = old_position
  geom = player.geometry

  player.x += player.booom_knockback_x
  player.y += player.booom_knockback_y
  player.booom_knockback_x = player.booom_knockback_y = 0.0

  if player.is_broken or flinch > 0:
    player.dash_timer = 0.0
  movement_dt = max(0.0, dt - flinch)
  dash_dt = min(movement_dt, player.dash_timer)
  if dash_dt > 0:
    speed_ratio = player.current_speed / (PLAYER_BASE_SPEED * player.scale)
    dash_distance = DASH_DISTANCE * player.scale * (
        1.0 + DASH_SPEED_GROWTH_RATIO * (speed_ratio - 1.0)
    )
    dash_speed = dash_distance / DASH_DURATION
    player.x += player.dash_direction[0] * dash_speed * dash_dt
    player.y += player.dash_direction[1] * dash_speed * dash_dt
    player.dash_timer = max(0.0, player.dash_timer - dash_dt)

  if dash_dt == 0 and (dx != 0 or dy != 0):
    length = math.hypot(dx, dy)
    max_length = MOUSE_MAX_SPEED_MULTIPLIER if move_override is not None else 1.0
    if length > max_length:
      dx *= max_length / length
      dy *= max_length / length
    player.x += dx * player.current_speed * movement_dt
    player.y += dy * player.current_speed * movement_dt

  drift_x, drift_y = wobble_drift(player)
  player.x += drift_x * player.current_speed * movement_dt
  player.y += drift_y * player.current_speed * movement_dt

  base_radius = PLAYER_RADIUS * player.scale
  player.y = max(
      geom.field_top + base_radius,
      min(geom.field_bottom - base_radius, player.y),
  )
  if player.side == 1:
    player.x = max(
        geom.field_left + player.core_radius + PLAYER_CASTLE_CORE_GAP * player.scale,
        min(geom.left_move_limit - player.core_radius, player.x),
    )
  else:
    player.x = max(
        geom.right_move_limit + player.core_radius,
        min(
            geom.field_right - player.core_radius - PLAYER_CASTLE_CORE_GAP * player.scale,
            player.x,
        ),
    )
  player.vx = (player.x - old_x) / dt if dt else 0.0
  player.vy = (player.y - old_y) / dt if dt else 0.0
