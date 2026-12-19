"""Per-match, imperfect estimates for planning only. One sample per 60 Hz tick."""
from copy import copy
from math import cos, sin

from smash_demo.shared.rules.ball import SPIN_DELAY_DISTANCE


class Perception:
  def __init__(self, rng):
    self.rng = rng
    self.hit = None
    self.owner = None
    self.spin_ticks = 0
    self.smash_ticks = 0
    self.age = 0
    self.turn_until = 0
    self.direction = 0

  def observe(self, ball, enemy):
    # Keep a correlated error for the flight, not fresh jitter every frame.
    view = copy(ball)
    if self.hit != ball.hit_count:
      self.hit = ball.hit_count
      self.age = self.spin_ticks = 0
      self.angle = self.rng.uniform(-0.047, 0.047)
      self.speed = self.rng.uniform(-0.04, 0.04)
      self.spin = self.rng.uniform(0.82, 1.18)
    confidence_error = max(0.22, 1 - self.age / 16)
    self.age += 1
    angle = self.angle * confidence_error
    scale = 1 + self.speed * confidence_error
    if ball.smash_owner == enemy.pid:
      if self.owner != enemy.pid:
        self.smash_ticks = 4
      if self.smash_ticks:
        self.smash_ticks -= 1
        view.smash_owner = None
        scale *= 0.5
    self.owner = ball.smash_owner
    view.vx = scale * (ball.vx * cos(angle) - ball.vy * sin(angle))
    view.vy = scale * (ball.vy * cos(angle) + ball.vx * sin(angle))
    view.x, view.y = round(ball.x / 3) * 3, round(ball.y / 3) * 3
    if ball.curve_rate and ball.spin_distance > SPIN_DELAY_DISTANCE:
      self.spin_ticks += 1
    else:
      self.spin_ticks = 0
    view.curve_rate *= self.spin * min(1, max(0, self.spin_ticks - 4) / 6)
    view.spin_distance = round(ball.spin_distance / 12) * 12 if view.curve_rate else 0
    return view

  def movement_delay(self, frame, dy):
    # Only charge a reversal when a substantial vertical commitment changes.
    if abs(dy) > 32:
      direction = 1 if dy > 0 else -1
      if self.direction and direction != self.direction:
        self.turn_until = frame + 3
      self.direction = direction
    elif abs(dy) < 6:
      self.direction = 0
    return max(0, self.turn_until - frame)
