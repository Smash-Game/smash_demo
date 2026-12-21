"""Singles planner. Local x increases towards enemy. No future simulator state."""

from math import hypot
from types import SimpleNamespace

from smash_demo.shared.rules.player import MAX_SP, PLAYER_BASE_SPEED, STAMINA_COST_ON_HIT, SMASH_EXTRA_STAMINA_COST
from ..abilities.haste import haste_blocks_smash
from smash_demo.shared.rules.skills import (
  DASH_DISTANCE,
  DASH_DURATION,
  DASH_SPEED_GROWTH_RATIO, POWER_EXTRA_STAMINA_DMG,
)
from smash_demo.shared.simulation.ball_motion import apply_ball_spin
from .perception import BallView
from .corrosion import urgency

PROFILES = {
  "Power": 410,
  "Giant": 460,
  "Speed": 380,
  "Haste": 280,
  "Rainbless": 245,
  "Grim Reaper": 355,
  "Shrine Maiden": 300,
  "Drinker": 310,
  "Booom": 425,
}


def path(b, *, rebound=False):
  # Each observed frame has a single trajectory per set of inputs. The
  # ordinary intercept, attacking return, and recovery can share it.
  # A hypothetical smash uses a copied view with different velocity/owner.
  if isinstance(b, BallView):
    key = (rebound,b.x,b.y,b.vx,b.vy,b.curve_rate,b.spin_elapsed,
           b.spin_distance,b.scale,b.is_smashed,b.radius)
    cache = getattr(b, "_path_cache", None)
    if cache is None:
      cache = b._path_cache = {}
    if key not in cache:
      cache[key] = tuple(_trace_path(b,rebound=rebound))
    return iter(cache[key])
  return _trace_path(b,rebound=rebound)


def _trace_path(b, *, rebound=False):
  g = b.geometry
  q = SimpleNamespace(
    **{
      k: getattr(b, k)
      for k in (
        "x",
        "y",
        "vx",
        "vy",
        "curve_rate",
        "spin_elapsed",
        "spin_distance",
        "scale",
        "is_smashed",
      )
    }
  )
  for i in range(1, 28):
    apply_ball_spin(q, 1 / 30)
    q.x += q.vx / 30
    q.y += q.vy / 30
    lo, hi = (g.field_top + b.radius, g.field_bottom - b.radius)
    if q.y < lo or q.y > hi:
      q.y = max(lo, min(q.y, hi))
      q.vy = -q.vy
    if not g.field_left + b.radius < q.x < g.field_right - b.radius:
      if not rebound:
        break
      q.x = max(g.field_left + b.radius, min(q.x, g.field_right - b.radius))
      q.vx = -q.vx
      q.curve_rate = 0.0
      if q.is_smashed:
        q.vx *= .5
        q.vy *= .5
        q.is_smashed = False
    yield (i / 30, q.x, q.y)


def spin_ready(p, b):
  """Only spend Speed on an offensive sweep with a usable smash stock."""
  return p.sp >= MAX_SP and not b.is_smashed and not haste_blocks_smash(p, b)


def plan(p, e, b, delay):
  g = b.geometry
  d = 1 if p.side == 1 else -1
  x = lambda v: (v - g.center_x) * d + g.center_x
  px, bx = (x(p.x), x(b.x))
  main = p.slots[2]
  st = p.stamina
  reserve = STAMINA_COST_ON_HIT + POWER_EXTRA_STAMINA_DMG * (e.power_timer > 0) + SMASH_EXTRA_STAMINA_COST * (b.is_smashed and b.smash_owner != p.pid)
  threat = e.sp >= 50 and (not e.is_broken)
  margin = st - e.stamina
  if st < reserve + 12 or margin < -14 or (threat and st < 31):
    p.push = False
  elif st > 30 and (margin > 4 or e.is_broken or (not threat)):
    p.push = True
  stand = PROFILES[main] + (52 if p.front else 0)
  if main == "Grim Reaper" and p.grim_active:
    stand += 65
  if main == "Haste" and p.haste_rift is None:
    stand = 185
  if main == "Drinker" and p.alcohol > 45:
    stand -= 70
  if main == "Rainbless" and p.heal_timer > 0:
    stand -= 50
  if main == "Shrine Maiden" and p.miko_timers[0] > 0:
    stand += 50
  stand = min(460, stand) if p.push else 175
  if threat:
    stand = max(130, stand - 75)
  incoming = b.vx * d < 0
  corrosion = urgency(b,p.side)
  if incoming and corrosion and st >= p.stamina_cost(reserve):
    # Meet the ball earlier, even for normally defensive mains.
    stand = max(stand,410+50*corrosion)
  elif not incoming and urgency(b,e.side) and not threat and st >= reserve+15:
    # Sustain pressure on the corroding enemy without sacrificing ST reserve.
    stand = max(stand,410)
  hypot(bx - px, b.y - p.y)
  if incoming and bx > px - 35:
    p.confirm += 1
  else:
    p.confirm = 0
  p.action = None
  p.aim = None
  aim_y = g.center_y + (b.y - g.center_y) * 0.35
  tx, ty = (stand, aim_y)
  v = p.current_speed
  if incoming and bx > px - 40 and (bx < 900 or b.is_smashed or b.curve_rate):
    points = list(path(b))
    intercept = None
    for t, wx, y in points:
      xx = x(wx) - 46
      if (
        90 <= xx <= min(473, max(stand, px + 35))
        and hypot(xx - px, y - p.y) <= max(0, t - delay) * v + 14
      ):
        intercept = (xx, y)
        break
    if intercept:
      tx, ty = intercept
    elif points:
      tx, ty = (105, points[-1][2])
    ready = p.confirm >= 2 or b.is_smashed or bx < 215
    if ready and (not p.dash_timer) and (not p.is_broken):
      boost = "Speed" == main
      dash = "Speed" in p.slots[:2]
      price = 0 if boost else 10
      launch = (
        DASH_DISTANCE / DASH_DURATION * (1 + DASH_SPEED_GROWTH_RATIO * (v / PLAYER_BASE_SPEED - 1))
      )
      fast = v * (1 if p.speed_timer else 2) if boost else launch
      if (dash or boost) and st > price + reserve + 2:
        for t, wx, y in points:
          u = t - delay
          if not 0 < u <= 0.29:
            continue
          xx = x(wx) - 44
          if not 88 < xx < 477:
            continue
          Y = y - p.y
          L = hypot(xx - px, Y)
          reach = fast * u if boost else fast * min(0.18, u) + v * max(0, u - 0.18)
          if not intercept and L <= reach + 14 and (L > v * u + 12):
            p.action = "save"
            p.aim = ((xx - px) * d, Y)
            tx, ty = (xx, y)
            break
        if (
          p.allow_spin and not corrosion and not e.is_broken
          and ((boost and p.speed_timer > 0) or spin_ready(p, b))
          and (not p.action)
          and (st > price + reserve + getattr(p, "spin_buffer", 13))
          and (not b.is_smashed)
          and (bx - px > 48)
          and (px < 437)
          and (abs(b.vy) < abs(b.vx) * 1.6)
        ):
          sign = -1 if e.y > g.center_y else 1
          if b.y < 195:
            sign = 1
          if b.y > 505:
            sign = -1
          for t, wx, y in points:
            u = t - delay
            if not 0.025 < u < 0.135:
              continue
            xx = x(wx) - 51
            if not 100 < xx < 466:
              continue
            yy = y - sign * 17
            L = hypot(xx - px, yy - p.y)
            if abs(L - fast * u) < 20 and xx - px > 18:
              p.action = "spin"
              p.aim = ((xx - px) * d, yy - p.y)
              tx, ty = (xx, yy)
              break
  elif bx < px - 25 and incoming:
    tx, ty = (92, b.y)
  if p.aim and main == "Speed" and (p.action == "spin"):
    return p.aim
  return ((tx - px) * d, ty - p.y)
