"""Visible ball samples for EX. Never pass the simulation ball to a planner."""
from collections import deque
from math import atan2, cos, hypot, sin
from types import SimpleNamespace

from smash_demo.shared.rules.ball import (
    BALL_BASE_SPEED, MIN_SPIN_TURN_RADIUS, SPIN_DELAY_DISTANCE, SPIN_RAMP_DISTANCE,
)


class BallView(SimpleNamespace):
  @property
  def is_smashed(self):
    return self.smash_owner is not None


class Perception:
  PERIOD = 1 / 20

  def __init__(self, period=None):
    if period is not None:
      self.PERIOD = period
    self.samples = deque(maxlen=5)
    self.elapsed = self.next_sample = 0.0
    self.hit = self.owner = None
    self.turn_until = self.direction = 0
    self.vx = self.vy = self.rate = 0.0
    self.normal_speed = BALL_BASE_SPEED
    self.observed_hit = -1
    self.smash_visible_at = 0.0

  def _sample(self, x, y, scale, smashed, near_wall):
    now = self.elapsed
    history = self.samples
    if history:
      t, px, py = history[-1]
      dt = now - t
      vx, vy = (x - px) / dt, (y - py) / dt
      speed = hypot(vx, vy)
      # Abrupt turns including wall rebounds invalidate the old arc.
      rebound = near_wall and (self.vx * vx < 0 or self.vy * vy < 0)
      if rebound or self.vx * vx + self.vy * vy < 0.80 * hypot(self.vx, self.vy) * speed:
        history.clear()
        self.rate = 0.0
      self.vx, self.vy = vx, vy
      self.observed_hit = self.hit
      if speed > 0:
        self.normal_speed = speed / (2 if smashed else 1)
    history.append((now, x, y))
    if len(history) < 5:
      return
    t0, x0, y0 = history[0]
    tm, xm, ym = history[2]
    ax, ay = xm - x0, ym - y0
    bx, by = x - xm, y - ym
    angle = atan2(ax * by - ay * bx, ax * bx + ay * by)
    # Ignore pixel-scale wobble and extrapolate the latest tangent.
    if abs(angle) < 0.037:
      angle = 0.0
    limit = hypot(bx, by) / ((now - tm) * MIN_SPIN_TURN_RADIUS * scale)
    self.rate = max(-limit, min(limit, 2 * angle / (now - t0)))
    turn = self.rate * (now - tm) / 2
    self.vx = (bx * cos(turn) - by * sin(turn)) / (now - tm)
    self.vy = (bx * sin(turn) + by * cos(turn)) / (now - tm)

  def observe(self, ball, enemy, dt=1/60):
    self.elapsed += dt
    x, y = round(ball.x), round(ball.y)
    if ball.hit_count != self.hit or self.owner != ball.smash_owner:
      self.samples.clear()
      self.vx = self.vy = self.rate = 0.0
      self.next_sample = self.elapsed
      self.hit = ball.hit_count
      self.owner = ball.smash_owner
      self.smash_visible_at = self.elapsed + (4 / 60 if self.owner == enemy.pid else 0)
    visible = self.elapsed + 1e-9 >= self.smash_visible_at
    if self.elapsed + 1e-9 >= self.next_sample and (not self.samples or visible):
      g = ball.geometry
      near_wall = min(x - g.field_left, g.field_right - x, y - g.field_top,
                      g.field_bottom - y) <= ball.radius + 35 * ball.scale
      self._sample(x, y, ball.scale, self.owner is not None, near_wall)
      self.next_sample += self.PERIOD
      if self.next_sample <= self.elapsed:
        self.next_sample = self.elapsed + self.PERIOD
    # The measured rate already includes any spin ramp. Project it as
    # instantaneous curvature, without consulting the real spin clock.
    # Own poison status is known to the caster; expose only per-owner counts,
    # not mutable damage schedules or hidden trajectory data.
    poison_ticks={}
    if any(ball.poison_until):
      for pending in ball.poison_pending.values():
        for owners in pending.values():
          for pid in owners:
            poison_ticks[pid]=poison_ticks.get(pid,0)+1
    return BallView(
        x=x, y=y, vx=self.vx, vy=self.vy, curve_rate=self.rate,
        spin_elapsed=0.0, spin_distance=SPIN_DELAY_DISTANCE + SPIN_RAMP_DISTANCE,
        normal_speed=self.normal_speed, scale=ball.scale, geometry=ball.geometry,
        radius=ball.radius, hit_count=self.observed_hit, last_touch_pid=ball.last_touch_pid,
        smash_owner=self.owner if visible else None, game_level=ball.game_level,
        progress=ball.progress, booom_owner=ball.booom_owner, booom_stacks=ball.booom_stacks,
        haste_boost=ball.haste_boost, haste_distance=ball.haste_distance,
        zone_hold_time=tuple(ball.zone_hold_time), poison_ticks_by_pid=poison_ticks,
    )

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
