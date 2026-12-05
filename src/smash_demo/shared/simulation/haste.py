"""Haste スキルの斬撃サイズ・寿命減衰・曲面反射・ステアリング計算。"""
import math

from smash_demo.shared.rules.constants import (
    HASTE_SLASH_ANGLE_RATIO,
    HASTE_SLASH_CENTER_PEAK,
    HASTE_SLASH_CURVE,
    HASTE_SLASH_END_STRENGTH,
    HASTE_SLASH_GROWTH_TIME,
    HASTE_SLASH_HALF_HEIGHT,
    HASTE_SLASH_INITIAL_SIZE,
    HASTE_SLASH_LIFETIME,
    HASTE_SLASH_MIN_STEER_STRENGTH,
    HASTE_SLASH_TIP_OFFSET,
)


def haste_slash_size(remaining: float) -> float:
  progress = max(0.0, min(1.0, (HASTE_SLASH_LIFETIME - remaining) / HASTE_SLASH_GROWTH_TIME))
  return HASTE_SLASH_INITIAL_SIZE + (1.0 - HASTE_SLASH_INITIAL_SIZE) * progress


def haste_slash_effect_factor(remaining: float) -> float:
  remaining_fraction = max(0.0, min(1.0, remaining / HASTE_SLASH_LIFETIME))
  return HASTE_SLASH_END_STRENGTH + (1.0 - HASTE_SLASH_END_STRENGTH) * remaining_fraction


def haste_steer_velocity(vx: float, vy: float, direction: int, strength: float) -> tuple[float, float]:
  """Compress ball spread toward the opponent castle while preserving speed."""
  speed = math.hypot(vx, vy)
  if speed == 0:
    return vx, vy
  amount = max(0.0, min(1.0, strength))
  if amount == 0:
    return vx, vy
  angle = math.atan2(vy, abs(vx))
  angle *= 1.0 - (1.0 - HASTE_SLASH_ANGLE_RATIO) * amount
  return direction * speed * math.cos(angle), speed * math.sin(angle)


def haste_slash_steer_strength(contact_strength: float) -> float:
  edge_fraction = max(0.0, min(1.0, (1.0 - contact_strength) / 0.75))
  return 1.0 - (1.0 - HASTE_SLASH_MIN_STEER_STRENGTH) * edge_fraction


def haste_reflect_velocity(
    vx: float,
    vy: float,
    ball_y: float,
    slash_y: float,
    direction: int,
    scale: float = 1.0,
) -> tuple[float, float]:
  """Reflect the ball against the local normal of the slash's curved edge."""
  half_height = HASTE_SLASH_HALF_HEIGHT * scale
  fraction = max(-1.0, min(1.0, (ball_y - slash_y) / half_height))
  normal_x = HASTE_SLASH_HALF_HEIGHT
  normal_y = 2.0 * direction * HASTE_SLASH_CURVE * fraction
  normal_length = math.hypot(normal_x, normal_y)
  normal_x /= normal_length
  normal_y /= normal_length
  inward = vx * normal_x + vy * normal_y
  return vx - 2.0 * inward * normal_x, vy - 2.0 * inward * normal_y


def haste_slash_contact(
    ball_x: float,
    ball_y: float,
    ball_radius: float,
    start_x: float,
    end_x: float,
    slash_y: float,
    direction: int,
    scale: float = 1.0,
) -> float:
  """Return the hit strength for a moving curved slash, or zero on a miss."""
  half_height = HASTE_SLASH_HALF_HEIGHT * scale
  offset = abs(ball_y - slash_y)
  if offset > half_height + ball_radius:
    return 0.0
  fraction = min(1.0, offset / half_height)
  curve = direction * scale * (
      HASTE_SLASH_TIP_OFFSET - HASTE_SLASH_CURVE * fraction * fraction
  )
  left, right = sorted((start_x + curve, end_x + curve))
  if left - ball_radius <= ball_x <= right + ball_radius:
    falloff = max(
        0.0, (fraction - HASTE_SLASH_CENTER_PEAK) / (1.0 - HASTE_SLASH_CENTER_PEAK)
    )
    return 1.0 - 0.75 * falloff
  return 0.0
