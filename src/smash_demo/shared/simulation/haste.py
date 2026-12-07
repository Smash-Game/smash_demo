"""Haste斬撃の状態進行、接触、曲面反射、ステアリング計算。"""
import math

from smash_demo.shared.rules.skills import (
    HASTE_BOOST_DISTANCE,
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
    HASTE_SLASH_SPEED,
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


def haste_strength(ball) -> float:
  return ball.haste_boost * max(
      0.0, 1.0 - ball.haste_distance / (HASTE_BOOST_DISTANCE * ball.scale)
  )


def apply_haste_slash(ball, strength, owner_pid) -> None:
  ball.haste_boost = strength
  ball.haste_distance = 0.0
  ball.last_touch_pid = owner_pid


def clear_haste_boost(ball) -> None:
  if ball.haste_boost <= 0:
    return
  ball.haste_boost = 0.0
  ball.haste_distance = 0.0
  speed = math.hypot(ball.vx, ball.vy)
  if speed:
    target = ball.normal_speed * (2.0 if ball.is_smashed else 1.0)
    ball.vx *= target / speed
    ball.vy *= target / speed


def advance_haste_slashes(
    ball,
    players,
    step_dt: float,
    reflect_velocity=None,
    steer_velocity=None,
) -> bool:
  """Advance Haste slash state and apply any hit during one Ball substep."""
  if reflect_velocity is None:
    reflect_velocity = haste_reflect_velocity
  if steer_velocity is None:
    steer_velocity = haste_steer_velocity

  adjust_haste_speed = bool(ball.haste_boost)
  if ball.haste_boost:
    ball.haste_distance += math.hypot(ball.vx, ball.vy) * step_dt
    if ball.haste_distance >= HASTE_BOOST_DISTANCE * ball.scale:
      ball.haste_boost = 0.0
  for player in players:
    if player.haste_slash is None:
      continue
    slash_x, slash_y, remaining = player.haste_slash[:3]
    already_hit = len(player.haste_slash) > 3 and player.haste_slash[3]
    active_dt = min(step_dt, remaining)
    direction = 1 if player.side == 1 else -1
    next_x = slash_x + direction * HASTE_SLASH_SPEED * player.scale * active_dt
    slash_scale = player.scale * haste_slash_size(remaining - active_dt)
    strength = (
        0.0
        if already_hit
        else haste_slash_contact(
            ball.x,
            ball.y,
            ball.radius,
            slash_x,
            next_x,
            slash_y,
            direction,
            slash_scale,
        )
    )
    if strength:
      effect_strength = strength * haste_slash_effect_factor(remaining - active_dt)
      ball.apply_haste_slash(effect_strength, player.pid)
      if ball.vx * direction <= 0:
        ball.vx, ball.vy = reflect_velocity(
            ball.vx, ball.vy, ball.y, slash_y, direction, slash_scale
        )
      ball.vx, ball.vy = steer_velocity(
          ball.vx, ball.vy, direction, haste_slash_steer_strength(strength)
      )
      ball.spin_elapsed = 0.0
      adjust_haste_speed = True
      already_hit = True
    remaining -= active_dt
    player.haste_slash = (
        [next_x, slash_y, remaining, already_hit] if remaining > 0 else None
    )
  return adjust_haste_speed
