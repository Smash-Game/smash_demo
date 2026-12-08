"""BallのSmash所有者・威力状態の遷移。"""
import math


def is_smashed(ball) -> bool:
  return ball.smash_owner is not None


def activate_smash(ball, owner_pid, mag=0) -> None:
  if not is_smashed(ball):
    ball.vx *= 2.0
    ball.vy *= 2.0
  ball.smash_owner = owner_pid
  ball.smash_mag_bonus = mag
  ball.last_touch_pid = owner_pid


def clear_smash(ball) -> None:
  ball.domain_smash_owner = None
  if is_smashed(ball):
    speed = math.hypot(ball.vx, ball.vy)
    if speed > 0:
      ball.vx = (ball.vx / speed) * ball.normal_speed
      ball.vy = (ball.vy / speed) * ball.normal_speed
    ball.smash_owner = None
    ball.smash_mag_bonus = 0
