"""Beginner profiles for the EX controller, in 60 Hz simulation ticks."""
from dataclasses import dataclass

from smash_demo.shared.rules.player import MAX_SP, STAMINA_COST_ON_HIT, SMASH_EXTRA_STAMINA_COST, PLAYER_CASTLE_CORE_GAP, PLAYER_RADIUS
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


PROFILES = {
  1: Difficulty(21, 30, 8, 6, 48, 155, .25, 78, 72, 0.),
  2: Difficulty(16, 21, 12, 5, 36, 210, .40, 60, 52, .48),
  3: Difficulty(12, 16, 16, 4, 24, 255, .60, 48, 42, .62),
}


def basic_plan(p, e, b, profile):
  """Imperfect positioning; mistakes persist for a flight, not each tick."""
  g = b.geometry
  d = 1 if p.side == 1 else -1
  home = g.field_left if d == 1 else g.field_right
  if b.vx == 0:
    # A hit is visible before its direction can be measured. Do not
    # generate an artificial reposition command during that interval.
    return p.target[0]-p.x, p.target[1]-p.y
  if p.beginner_flight != b.hit_count:
    p.beginner_flight = b.hit_count
    p.beginner_y_error = p.rng.uniform(-profile.aim_error, profile.aim_error)*p.scale
    p.beginner_x_error = p.rng.uniform(-profile.depth_error, profile.depth_error)*p.scale
  depth = profile.depth*p.scale + p.beginner_x_error
  if p.cpu_level == 3 and p.stamina < p.stamina_cost(18):
    depth *= .65
  incoming = b.vx*d < 0
  if not incoming:
    # Most beginners watch their return from where they hit it. Lv2 may
    # follow the ball a little; Lv3 only corrects an extreme position.
    if p.beginner_outgoing_goal is None:
      tx,ty = p.x,p.y
      if p.cpu_level == 2 and (b.x-p.x)*d < 180*p.scale:
        tx += d*30*p.scale
        ty += max(-30*p.scale,min(30*p.scale,(b.y-p.y)*.2))
      elif p.cpu_level == 3:
        if (p.x-home)*d > depth+60*p.scale:
          tx -= d*min(45*p.scale,(p.x-home)*d-depth)
        if abs(p.y-g.center_y) > 125*p.scale:
          ty += max(-35*p.scale,min(35*p.scale,g.center_y-p.y))
      p.beginner_outgoing_goal = tx,ty
    tx,ty = p.beginner_outgoing_goal
  else:
    if p.beginner_outgoing_goal is not None or p.beginner_incoming_x is None:
      p.beginner_outgoing_goal = None
      p.beginner_incoming_x = p.x
    # Lv1 mainly tracks vertically from its existing position. Higher
    # levels make progressively larger corrections to rough depth.
    correction = (0.25,0.60,1.0)[p.cpu_level-1]
    tx = p.beginner_incoming_x + (home+d*depth-p.beginner_incoming_x)*correction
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


def wants_smash(p, e, b):
  """Lv1-2 spend freely; Lv3 recognizes an obvious blocked shot."""
  if p.cpu_level < 3 or p.sp >= 2*MAX_SP or e.is_broken:
    return True
  if e.stamina <= e.stamina_cost(STAMINA_COST_ON_HIT+SMASH_EXTRA_STAMINA_COST):
    return True
  d = 1 if p.side == 1 else -1
  if (e.x-b.x)*d <= 0:
    return True
  if b.vx*d <= 0:
    return False
  # Simple linear estimate; no wall, spin, opponent movement, or
  # multi-skill damage calculation. Uncertain long shots are not hoarded.
  eta = (e.x-b.x)/b.vx
  if eta > .7:
    return True
  y = b.y + b.vy*eta
  return abs(y-e.y) > e.radius+b.radius+10*p.scale
