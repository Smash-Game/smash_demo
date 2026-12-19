"""Return-local speed bonus, independent of signed spin and level growth."""
from smash_demo.shared.rules.ball import (
    RUB_FULL_SPEED, RUB_MAX_MULTIPLIER, RUB_TRANSITION_SECONDS,
    RUB_MIN_SIDE_RATIO, RUB_FULL_SIDE_RATIO,
)


def smoothstep(value):
  u = max(0.0, min(1.0, value))
  return u * u * (3 - 2 * u)


def rub_multiplier(intensity):
  # Clip only the peak so ordinary sweeps retain their original speed.
  return min(RUB_MAX_MULTIPLIER, 1.0 + 0.5 * smoothstep(intensity / RUB_FULL_SPEED))


class RubSpeed:
  def __init__(self):
    self.multiplier = self.start = self.target = 1.0
    self.elapsed = RUB_TRANSITION_SECONDS
    self.owner = None
    self.peak = {}

  def _aim(self, target):
    if self.target != target:
      self.start = self.multiplier
      self.target = target
      self.elapsed = 0.0

  def cancel(self):
    self.owner = None
    self.peak.clear()
    self._aim(1.0)

  def sample(self, pid, tangent, speed, depth, scale):
    """Score a single sweep relative to the contact normal, never its duration."""
    if speed <= 0:
      return
    ratio = abs(tangent) / speed
    lateral = smoothstep((ratio - RUB_MIN_SIDE_RATIO) / (RUB_FULL_SIDE_RATIO - RUB_MIN_SIDE_RATIO))
    intensity = abs(tangent) / scale * lateral * smoothstep(depth)
    if intensity > self.peak.get(pid, 0.0):
      self.peak[pid] = intensity

  def hit(self, pid):
    # Include any rubbing during the pre-hit aura contact delay.
    intensity = self.peak.get(pid, 0.0)
    self.cancel()
    self.owner = pid
    self.peak[pid] = intensity

  def release(self, pid):
    intensity = self.peak.pop(pid, 0.0)
    if pid == self.owner:
      self._aim(rub_multiplier(intensity))
      self.owner = None

  def advance(self, dt):
    if self.elapsed < RUB_TRANSITION_SECONDS:
      self.elapsed = min(RUB_TRANSITION_SECONDS, self.elapsed + dt)
      blend = smoothstep(self.elapsed / RUB_TRANSITION_SECONDS)
      self.multiplier = self.start + (self.target - self.start) * blend
