"""Ballの速度正規化、曲線スピン、衝突サブステップ計算。"""
import math

from smash_demo.shared.rules.ball import (
    MIN_SPIN_TURN_RADIUS,
    SPIN_DELAY_DISTANCE,
    SPIN_RAMP_DISTANCE,
)
from smash_demo.shared.rules.skills import HASTE_SPEED_BONUS


def normalize_ball_speed(ball, normal_speed: float) -> float:
  """Apply the current smash and Haste speed multipliers to Ball velocity."""
  speed = math.hypot(ball.vx, ball.vy)
  target_speed = (
      normal_speed
      * (2.0 if ball.is_smashed else 1.0)
      * (1.0 + HASTE_SPEED_BONUS * ball.haste_strength())
  )
  if speed:
    ball.vx *= target_speed / speed
    ball.vy *= target_speed / speed
  return target_speed


def calculate_ball_substeps(ball, players, dt, normal_speed, target_speed):
  """Choose the existing adaptive collision step count and duration."""
  collision_speed = target_speed
  if any(
      player.haste_slash is not None
      and (len(player.haste_slash) < 4 or not player.haste_slash[3])
      for player in players
  ):
    collision_speed = max(
        collision_speed,
        normal_speed
        * (2.0 if ball.is_smashed else 1.0)
        * (1.0 + HASTE_SPEED_BONUS),
    )
  relative_speed = collision_speed + max(
      math.hypot(player.vx, player.vy) for player in players
  )
  steps = max(1, math.ceil(relative_speed * dt / (ball.radius / 2)))
  return steps, dt / steps


def apply_ball_spin(ball, step_dt: float) -> None:
  """Advance spin timing and curve the Ball velocity for one substep."""
  if not ball.curve_rate:
    return
  ball.spin_elapsed += step_dt
  speed = math.hypot(ball.vx, ball.vy)
  distance = speed * step_dt / ball.scale / (2.0 if ball.is_smashed else 1.0)
  if distance <= 0:
    return
  start_distance = ball.spin_distance
  ball.spin_distance += distance

  def integrated_strength(position):
    ramp_distance = max(0.0, position - SPIN_DELAY_DISTANCE)
    if ramp_distance < SPIN_RAMP_DISTANCE:
      return ramp_distance * ramp_distance / (2.0 * SPIN_RAMP_DISTANCE)
    return ramp_distance - SPIN_RAMP_DISTANCE / 2.0

  average_strength = (
      integrated_strength(ball.spin_distance) - integrated_strength(start_distance)
  ) / distance
  max_turn_rate = speed / (
      MIN_SPIN_TURN_RADIUS * ball.scale
  )
  # Preserve curvature per unit distance. EX projects its measured turn rate.
  rub = getattr(ball, "rub_speed", None)
  rate = ball.curve_rate * rub.multiplier if rub else ball.curve_rate
  turn_rate = max(-max_turn_rate, min(max_turn_rate, rate))
  angle = turn_rate * average_strength * step_dt
  cosine, sine = math.cos(angle), math.sin(angle)
  ball.vx, ball.vy = (
      ball.vx * cosine - ball.vy * sine,
      ball.vx * sine + ball.vy * cosine,
  )

