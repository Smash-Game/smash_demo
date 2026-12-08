"""マウスカーソル位置から正規化移動ベクトルへの変換アダプター。"""
import math

from smash_demo.shared.rules import MOUSE_MAX_SPEED_MULTIPLIER

MOUSE_CONTROL_DISTANCE = 180.0


def mouse_move_input(player_pos, mouse_pos) -> tuple[float, float]:
  dx = mouse_pos[0] - player_pos[0]
  dy = mouse_pos[1] - player_pos[1]
  distance = math.hypot(dx, dy)
  if distance == 0:
    return (0.0, 0.0)
  strength = MOUSE_MAX_SPEED_MULTIPLIER * min(
      1.0, distance / MOUSE_CONTROL_DISTANCE
  )
  return (dx / distance * strength, dy / distance * strength)
