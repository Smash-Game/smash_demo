"""ローカルプレイヤーの先行予測移動とサーバー確認済み座標への描画スムージング。"""
import math
from smash_demo.shared.simulation.abilities.drinker import wobble_drift
from smash_demo.shared.rules.skills import DRINKER_ALCOHOL_DECAY, DRINKER_WOBBLE_RATE

from smash_demo.shared.rules import (
    MOUSE_MAX_SPEED_MULTIPLIER,
    PLAYER_CASTLE_CORE_GAP,
    PLAYER_RADIUS,
)


def predict_online_player(player, move, dt: float) -> None:
  if player.booom_flinch_timer > 0 or player.dash_timer > 0:
    return
  dx, dy = move
  length = math.hypot(dx, dy)
  if length > MOUSE_MAX_SPEED_MULTIPLIER:
    dx *= MOUSE_MAX_SPEED_MULTIPLIER / length
    dy *= MOUSE_MAX_SPEED_MULTIPLIER / length
  if getattr(player, "alcohol", 0.0) > 0:
    active_time = min(dt, player.alcohol / DRINKER_ALCOHOL_DECAY)
    player.alcohol = max(0.0, player.alcohol - DRINKER_ALCOHOL_DECAY * dt)
    player.drinker_phase = (player.drinker_phase + DRINKER_WOBBLE_RATE * active_time) % math.tau
  drift_x, drift_y = wobble_drift(player)
  dx += drift_x
  dy += drift_y
  player.x += dx * player.current_speed * dt
  player.y += dy * player.current_speed * dt
  geom = player.geometry
  base_radius = PLAYER_RADIUS * player.scale
  player.y = max(geom.field_top + base_radius, min(geom.field_bottom - base_radius, player.y))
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


def reconciled_draw_position(player, online_client, alpha: float = 0.5) -> tuple[float, float]:
  if (
      online_client is not None
      and online_client.role == "player"
      and online_client.pid in (1, 2)
      and player.pid == online_client.pid
      and hasattr(online_client, "server_confirmed_x")
  ):
    draw_x = online_client.server_confirmed_x + (
        player.x - online_client.server_confirmed_x
    ) * alpha
    draw_y = online_client.server_confirmed_y + (
        player.y - online_client.server_confirmed_y
    ) * alpha
    return draw_x, draw_y
  return player.x, player.y
