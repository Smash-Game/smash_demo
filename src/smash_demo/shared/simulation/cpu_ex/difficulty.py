"""Beginner profiles for the EX controller, in 60 Hz simulation ticks."""
from dataclasses import dataclass

from .strategy import path


@dataclass(frozen=True)
class Difficulty:
  motor: int
  choice: int
  hz: int
  decision: int
  skill_interval: int
  depth: int
  contact_tangent: float


PROFILES = {
  1: Difficulty(21, 30, 8, 6, 48, 155, .25),
  2: Difficulty(16, 21, 12, 5, 36, 210, .40),
  3: Difficulty(12, 16, 16, 4, 24, 255, .60),
}


def basic_plan(p, e, b, profile):
  """A stable defensive position and a single predicted contact height."""
  g = b.geometry
  d = 1 if p.side == 1 else -1
  home = g.field_left if d == 1 else g.field_right
  depth = profile.depth * p.scale
  if p.cpu_level == 3 and p.stamina < p.stamina_cost(18):
    depth *= .65
  tx = home + d * depth
  ty = g.center_y + (b.y - g.center_y) * .25
  if b.vx*d < 0:
    contact = tx + d * (p.radius + b.radius)
    ty = b.y
    for _, x, y in path(b):
      ty = y
      if (x-contact)*d <= 0:
        break
    # A small ordinary offset, not the EX high-speed sweep.
    if p.cpu_level >= 2:
      offset = (4 if p.cpu_level == 2 else 9) * p.scale
      ty += offset if e.y >= g.center_y else -offset
  return tx-p.x, ty-p.y
