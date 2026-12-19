"""Return-local speed bonus, independent of signed spin and level growth."""
from smash_demo.shared.rules.ball import (
    RUB_FULL_DISTANCE, RUB_MAX_MULTIPLIER, RUB_TRANSITION_SECONDS,
)


def smoothstep(value):
  u = max(0.0, min(1.0, value))
  return u * u * (3 - 2 * u)


def rub_multiplier(distance):
  return 1.0 + (RUB_MAX_MULTIPLIER - 1.0) * smoothstep(distance / RUB_FULL_DISTANCE)


class RubSpeed:
  def __init__(self):
    self.multiplier = self.start = self.target = 1.0
    self.elapsed = RUB_TRANSITION_SECONDS
    self.owner = None
    self.travel = {}

  def _aim(self, target):
    if self.target != target:
      self.start = self.multiplier
      self.target = target
      self.elapsed = 0.0

  def cancel(self):
    self.owner = None
    self.travel.clear()
    self._aim(1.0)

  def hit(self, pid):
    # Include any rubbing during the pre-hit aura contact delay.
    distance = self.travel.get(pid, 0.0)
    self.cancel()
    self.owner = pid
    self.travel[pid] = distance

  def release(self, pid):
    distance = self.travel.pop(pid, 0.0)
    if pid == self.owner:
      self._aim(rub_multiplier(distance))
      self.owner = None

  def advance(self, dt):
    if self.elapsed < RUB_TRANSITION_SECONDS:
      self.elapsed = min(RUB_TRANSITION_SECONDS, self.elapsed + dt)
      blend = smoothstep(self.elapsed / RUB_TRANSITION_SECONDS)
      self.multiplier = self.start + (self.target - self.start) * blend
