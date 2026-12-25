"""Beginner profiles for the EX controller, in 60 Hz simulation ticks."""
from dataclasses import dataclass

from smash_demo.shared.rules.player import PLAYER_CASTLE_CORE_GAP, PLAYER_RADIUS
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
  aim_error: int
  depth_error: int
  prediction: float
  chase: float


PROFILES = {
  1: Difficulty(21, 30, 8, 6, 48, 155, .25, 78, 72, 0., .75),
  2: Difficulty(16, 21, 12, 5, 36, 210, .40, 60, 52, .48, .55),
  3: Difficulty(12, 16, 16, 4, 24, 255, .60, 48, 42, .62, .35),
}


def basic_plan(p, e, b, profile):
  """Imperfect positioning; mistakes persist for a flight, not each tick."""
  g = b.geometry
  d = 1 if p.side == 1 else -1
  home = g.field_left if d == 1 else g.field_right
  if p.beginner_flight != b.hit_count:
    p.beginner_flight = b.hit_count
    p.beginner_y_error = p.rng.uniform(-profile.aim_error, profile.aim_error)*p.scale
    p.beginner_x_error = p.rng.uniform(-profile.depth_error, profile.depth_error)*p.scale
  depth = profile.depth*p.scale + p.beginner_x_error
  if p.cpu_level == 3 and p.stamina < p.stamina_cost(18):
    depth *= .65
  incoming = b.vx*d < 0
  if not incoming:
    # Less experienced players follow the ball instead of returning to a
    # precise ready position, sometimes leaving themselves too far forward.
    depth += profile.chase*90*p.scale
  tx = home + d*depth
  ty = g.center_y + (b.y-g.center_y)*profile.chase
  if incoming:
    ty = b.y
    if p.cpu_level == 2:
      # Partial straight-line anticipation; ignore walls and spin.
      contact = tx + d*(p.radius+b.radius)
      eta = max(0, min(.65, (contact-b.x)/b.vx))
      ty += b.vy*eta*profile.prediction
    elif p.cpu_level == 3:
      contact = tx + d*(p.radius+b.radius)
      predicted = b.y
      for _, x, y in path(b):
        predicted = y
        if (x-contact)*d <= 0:
          break
      ty += (predicted-b.y)*profile.prediction
    if p.cpu_level >= 2:
      offset = (4 if p.cpu_level == 2 else 9)*p.scale
      ty += offset if e.y >= g.center_y else -offset
  ty += p.beginner_y_error
  # Clamp the command itself, not just the player's eventual position,
  # so a persistent misread does not drive indefinitely into a wall.
  tx = home + d*max(p.core_radius+PLAYER_CASTLE_CORE_GAP*p.scale, min(abs(tx-home),
      abs((g.left_move_limit if d == 1 else g.right_move_limit)-home)-p.core_radius))
  ty = max(g.field_top+PLAYER_RADIUS*p.scale, min(g.field_bottom-PLAYER_RADIUS*p.scale, ty))
  return tx-p.x, ty-p.y
