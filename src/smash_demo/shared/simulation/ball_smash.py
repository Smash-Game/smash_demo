"""BallのSmash所有者・威力状態の遷移。"""
import math
from smash_demo.shared.rules.player import BASE_MAG


def is_smashed(ball) -> bool:
  return ball.smash_owner is not None


def activate_smash(ball, owner_pid, mag=BASE_MAG) -> None:
  if not is_smashed(ball):
    ball.vx *= 2.0
    ball.vy *= 2.0
  ball.smash_owner = owner_pid
  ball.smash_mag_bonus = max(0, mag) - BASE_MAG
  ball.last_touch_pid = owner_pid


def clear_smash(ball) -> None:
  if is_smashed(ball):
    speed = math.hypot(ball.vx, ball.vy)
    if speed > 0:
      ball.vx = (ball.vx / speed) * ball.flight_speed
      ball.vy = (ball.vy / speed) * ball.flight_speed
    ball.smash_owner = None
    ball.smash_mag_bonus = 0

