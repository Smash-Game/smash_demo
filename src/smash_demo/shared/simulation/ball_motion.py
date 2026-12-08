"""Ballの速度正規化、曲線スピン、衝突サブステップ計算。"""
import math

from smash_demo.shared.rules.ball import (
    MIN_SPIN_TURN_RADIUS,
    SPIN_DELAY,
    SPIN_RAMP_DURATION,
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
  start_time = ball.spin_elapsed
  ball.spin_elapsed += step_dt
  active_dt = max(0.0, ball.spin_elapsed - max(start_time, SPIN_DELAY))
  start_strength = min(
      1.0, max(0.0, (start_time - SPIN_DELAY) / SPIN_RAMP_DURATION)
  )
  end_strength = min(
      1.0, max(0.0, (ball.spin_elapsed - SPIN_DELAY) / SPIN_RAMP_DURATION)
  )
  max_turn_rate = math.hypot(ball.vx, ball.vy) / (
      MIN_SPIN_TURN_RADIUS * ball.scale
  )
  turn_rate = max(-max_turn_rate, min(max_turn_rate, ball.curve_rate))
  angle = turn_rate * (start_strength + end_strength) * 0.5 * active_dt
  cosine, sine = math.cos(angle), math.sin(angle)
  ball.vx, ball.vy = (
      ball.vx * cosine - ball.vy * sine,
      ball.vx * sine + ball.vy * cosine,
  )
