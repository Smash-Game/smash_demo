"""Procedural, presentation-only energy effects for a match."""
import math


class WindTrailTracker:
  """Keep short-lived display positions for active Speed main skills."""

  def __init__(self):
    self.trails = {}
    self.active_ids = set()

  def update(self, players, positions, elapsed):
    current_ids = {player.pid for player in players}
    self.trails = {pid: trail for pid, trail in self.trails.items() if pid in current_ids}
    active_ids = set()
    for player, (x, y) in zip(players, positions):
      trail = [point for point in self.trails.get(player.pid, [])
               if 0 <= elapsed - point[0] < 0.7]
      active = bool(player.fixed_team and player.fixed_team[2] == 'Speed'
                    and player.speed_timer > 0)
      if active:
        active_ids.add(player.pid)
        if player.pid not in self.active_ids:
          trail = []
        if not trail:
          trail.append((elapsed, x, y))
        else:
          dt = elapsed - trail[-1][0]
          distance = math.hypot(x - trail[-1][1], y - trail[-1][2])
          if distance > 180 * player.scale:
            trail = [(elapsed, x, y)]
          elif dt >= 0.025 and distance >= 2 * player.scale:
            trail.append((elapsed, x, y))
      self.trails[player.pid] = trail
    self.active_ids = active_ids


def draw_wind_trails(pg, screen, geom, tracker, elapsed):
  """Draw fading mint-colored strands along the observed movement path."""
  if not any(len(trail) >= 2 for trail in tracker.trails.values()):
    return
  layer = pg.Surface((geom.width, geom.height), pg.SRCALPHA)
  for trail in tracker.trails.values():
    for previous, current in zip(trail, trail[1:]):
      age = max(0.0, elapsed - current[0])
      fade = max(0.0, 1.0 - age / 0.7)
      dx, dy = current[1] - previous[1], current[2] - previous[2]
      length = math.hypot(dx, dy)
      if length < 0.01:
        continue
      nx, ny = -dy / length, dx / length
      for offset, alpha, width in ((-9, 75, 1), (0, 55, 3), (9, 75, 1)):
        start = (round(previous[1] + nx * offset), round(previous[2] + ny * offset))
        end = (round(current[1] + nx * offset), round(current[2] + ny * offset))
        pg.draw.line(layer, (155, 245, 200, round(alpha * fade)), start, end, width)
  screen.blit(layer, (0, 0))


class HitImpactTracker:
  """Keep presentation-only hit flashes based on observed player snapshots."""

  def __init__(self):
    self.previous = {}
    self.flashes = []

  def update(self, ball, players, positions, elapsed):
    self.flashes = [flash for flash in self.flashes if 0 <= elapsed - flash[3] < 0.28]
    for player, (px, py) in zip(players, positions):
      previous = self.previous.get(player.pid)
      cooldown = player.hit_cooldown_timer
      dx, dy = ball.x - px, ball.y - py
      distance = math.hypot(dx, dy)
      near_ball = distance <= ball.radius + player.radius + 45 * player.scale
      if (previous is not None and cooldown > previous[1] + 0.005
          and ball.last_touch_pid == player.pid and near_ball):
        spent = max(0.0, previous[0] - player.stamina)
        if spent > 0:
          nx, ny = (dx / distance, dy / distance) if distance > 0.01 else (1.0, 0.0)
          self.flashes.append((px + nx * player.radius, py + ny * player.radius,
                               min(spent, 30.0), elapsed, player.scale))
      self.previous[player.pid] = (player.stamina, cooldown)


def draw_spark_burst(pg, layer, center, radius, progress, count, color):
  """Draw short ballistic sparks with varied speed, cooling and gravity."""
  progress = max(0.0, min(1.0, progress))
  for index in range(count):
    jitter = math.sin(index * 12.989 + 4.2)
    angle = index * math.tau / count + jitter * 0.18
    speed = radius * (0.48 + 0.38 * (0.5 + 0.5 * math.sin(index * 7.13)))
    distance = speed * progress
    gravity = radius * 0.25 * progress * progress
    x = center[0] + math.cos(angle) * distance
    y = center[1] + math.sin(angle) * distance + gravity
    vx, vy = math.cos(angle), math.sin(angle) + 0.5 * progress
    length = (2.0 + radius * 0.12) * (1.0 - progress * 0.7)
    alpha = round(225 * (1.0 - progress) ** 1.4)
    start = (round(x), round(y))
    end = (round(x - vx * length), round(y - vy * length))
    pg.draw.line(layer, (*color, alpha), start, end, 1)
    pg.draw.circle(layer, (255, 235, 190, alpha), start, 1)


def draw_hit_impacts(pg, screen, tracker, elapsed):
  """Draw a brief expanding flash at a registered ball hit."""
  for x, y, spent, started, scale in tracker.flashes:
    progress = max(0.0, min(1.0, (elapsed - started) / 0.28))
    strength = min(1.0, spent / 18.0)
    fade = 1.0 - progress
    color = (255, 140, 85) if strength >= 0.6 else (150, 215, 255)
    radius = (12 + 27 * strength) * scale
    _glow(pg, screen, (x, y), radius * (1.1 + progress), color, fade * 0.8)
    margin = max(8, round(radius * 2.2))
    layer = pg.Surface((margin * 2 + 1, margin * 2 + 1), pg.SRCALPHA)
    ring = max(1, round(radius * (0.2 + progress)))
    pg.draw.circle(layer, (*color, round(220 * fade)), (margin, margin), ring,
                   max(1, round((1 + 2 * strength) * scale)))
    draw_spark_burst(pg, layer, (margin, margin), radius * 1.6,
                     progress, 5 + round(strength * 7), color)
    if progress < 0.3:
      pg.draw.circle(layer, (255, 245, 225, round(230 * (1 - progress / 0.3))),
                     (margin, margin), max(1, round(radius * 0.3)))
    screen.blit(layer, (round(x - margin), round(y - margin)))


def _glow(pg, surface, center, radius, color, strength=1.0):
  """Layer translucent circles to give energy a soft falloff."""
  radius = max(2, round(radius))
  size = radius * 2 + 2
  layer = pg.Surface((size, size), pg.SRCALPHA)
  middle = (radius + 1, radius + 1)
  for fraction, alpha in ((1.0, 12), (0.78, 18), (0.55, 28), (0.32, 42)):
    pg.draw.circle(layer, (*color, round(alpha * strength)), middle,
                   max(1, round(radius * fraction)))
  surface.blit(layer, (round(center[0] - middle[0]), round(center[1] - middle[1])))


def draw_ball_energy(pg, screen, ball, elapsed):
  if not ball.is_smashed:
    return
  _glow(pg, screen, (ball.x, ball.y), ball.radius * 2.4, (125, 25, 215),
        0.85 + 0.15 * math.sin(elapsed * 5))
  _glow(pg, screen, (ball.x, ball.y), ball.radius * 1.55, (185, 45, 205), 0.65)


def draw_haste_ball_energy(pg, screen, ball, elapsed):
  """Show the fading Haste boost without changing the ball's hit area."""
  strength = max(0.0, min(1.0, ball.haste_strength()))
  if strength <= 0:
    return
  perfect = ball.haste_boost >= 0.999
  color = (255, 210, 95) if perfect else (185, 115, 255)
  _glow(pg, screen, (ball.x, ball.y), ball.radius * 1.65, color, 0.35 + 0.4 * strength)
  margin = max(4, round(ball.radius * 1.8 + 6))
  layer = pg.Surface((margin * 2 + 1, margin * 2 + 1), pg.SRCALPHA)
  orbit = ball.radius + 8
  for index in range(3):
    start = elapsed * 2.0 + index * math.tau / 3
    points = [(round(margin + orbit * math.cos(start + step * 0.12)),
               round(margin + orbit * math.sin(start + step * 0.12)))
              for step in range(8)]
    pg.draw.lines(layer, (*color, round(75 + strength * 120)), False, points, 2)
    pg.draw.circle(layer, (245, 230, 255, round(100 + strength * 120)),
                   points[-1], max(1, round(ball.radius * 0.045)))
  screen.blit(layer, (round(ball.x - margin), round(ball.y - margin)))


def draw_smash_lightning(pg, screen, ball, elapsed):
  """Draw smooth, tilted bands of violet and magenta around the core."""
  if not ball.is_smashed:
    return
  radius = ball.radius
  margin = max(4, round(radius * 2.2))
  layer = pg.Surface((margin * 2 + 1, margin * 2 + 1), pg.SRCALPHA)
  for orbit in range(2):
    tilt = (-0.55 if orbit == 0 else 0.65)
    start = elapsed * (1.1 if orbit == 0 else -0.85) + orbit * math.pi
    points = []
    for step in range(25):
      angle = start + step * 0.095
      x = radius * 1.35 * math.cos(angle)
      y = radius * 0.52 * math.sin(angle)
      points.append((round(margin + x * math.cos(tilt) - y * math.sin(tilt)),
                     round(margin + x * math.sin(tilt) + y * math.cos(tilt))))
    color = (180, 65, 230) if orbit == 0 else (110, 80, 220)
    pg.draw.lines(layer, (*color, 55), False, points, 6)
    pg.draw.lines(layer, (*color, 150), False, points, 2)
    pg.draw.lines(layer, (225, 175, 245, 195), False, points[5:20], 1)
  screen.blit(layer, (round(ball.x - margin), round(ball.y - margin)))


def draw_contact_sparks(pg, screen, ball, players, elapsed, positions, online=False):
  """Show brief sparks when a player's aura slides across the ball."""
  for player, (px, py) in zip(players, positions):
    dx, dy = ball.x - px, ball.y - py
    distance = math.hypot(dx, dy)
    contact_radius = player.core_radius if player.domain_timer > 0 else player.radius
    if distance < 0.01 or distance >= ball.radius + contact_radius:
      continue
    # Online snapshots do not include in_aura. Use the displayed overlap there;
    # local matches can additionally confirm the simulation contact state.
    if not online and not ball.in_aura.get(player.pid, False):
      continue
    if player.is_broken:
      continue
    nx, ny = dx / distance, dy / distance
    tangent_speed = player.vx * -ny + player.vy * nx
    intensity = min(1.0, abs(tangent_speed) / (600.0 * player.scale))
    if abs(tangent_speed) < 15 * player.scale:
      continue
    brightness = 0.55 + 0.45 * intensity
    # Position at the edge of the ball facing the player, and eject sparks
    # along the relative direction of the sliding contact.
    contact_x = ball.x - nx * ball.radius
    contact_y = ball.y - ny * ball.radius
    sign = 1 if tangent_speed > 0 else -1
    tx, ty = -ny * sign, nx * sign
    margin = max(12, round(90 * player.scale))
    layer = pg.Surface((margin * 2 + 1, margin * 2 + 1), pg.SRCALPHA)
    for index in range(5 + round(15 * intensity)):
      phase = (elapsed * (2.5 + index * 0.22) + index * 0.31) % 1.0
      spread = math.sin(index * 8.7) * (0.5 + 0.6 * intensity)
      travel = (4 + (20 + 45 * intensity) * phase) * player.scale
      sx = margin + (tx + nx * spread) * travel
      sy = margin + (ty + ny * spread) * travel + 8 * phase * phase * player.scale
      length = (4 + (5 + 9 * intensity) * (1 - phase)) * player.scale
      end = (round(sx - tx * length), round(sy - ty * length))
      alpha = round(240 * brightness * (1 - phase * 0.7))
      color = (255, round(165 + 70 * intensity), round(55 + 145 * intensity), alpha)
      pg.draw.line(layer, color,
                   (round(sx), round(sy)), end, max(1, round(2 * player.scale)))
      pg.draw.circle(layer, (255, 245, 205, alpha),
                     (round(sx), round(sy)), max(1, round(1.5 * player.scale)))
    pg.draw.circle(layer, (255, 235, 180, round(230 * brightness)),
                   (margin, margin), max(2, round(3 * player.scale)))
    screen.blit(layer, (round(contact_x - margin), round(contact_y - margin)))


def draw_spin_wake(pg, screen, ball, elapsed):
  """Draw rotating arcs whose direction and speed follow the spin."""
  if not ball.curve_rate:
    return
  direction = 1 if ball.curve_rate > 0 else -1
  intensity = min(1.0, abs(ball.curve_rate) / 0.9)
  margin = max(12, round(ball.radius * 1.8 + 8))
  layer = pg.Surface((margin * 2 + 1, margin * 2 + 1), pg.SRCALPHA)
  phase = direction * ball.spin_elapsed * (3.0 + intensity * 9.0)
  orbit = ball.radius * 1.18
  for strand in range(3):
    head = phase + strand * math.tau / 3
    for segment in range(12):
      angle1 = head - direction * (12 - segment) * 0.09
      angle2 = head - direction * (11 - segment) * 0.09
      start = (round(margin + orbit * math.cos(angle1)),
               round(margin + orbit * math.sin(angle1)))
      end = (round(margin + orbit * math.cos(angle2)),
             round(margin + orbit * math.sin(angle2)))
      alpha = round((45 + segment * 16) * (0.55 + intensity * 0.45))
      pg.draw.line(layer, (115, 220, 255, alpha), start, end,
                   max(1, round(ball.radius * (0.04 + intensity * 0.04))))
    tip = (round(margin + orbit * math.cos(head)),
           round(margin + orbit * math.sin(head)))
    pg.draw.circle(layer, (225, 250, 255, 220), tip,
                   max(1, round(ball.radius * (0.04 + intensity * 0.04))))
  screen.blit(layer, (round(ball.x - margin), round(ball.y - margin)))


def draw_player_energy(pg, screen, player, position, elapsed):
  effects = []
  power_main = bool(player.fixed_team and player.fixed_team[2] == 'Power'
                    and player.power_timer > 0)
  if (player.power_timer > 0 or player.basic_power_timer > 0) and not power_main:
    effects.append((255, 100, 55))
  if player.haste_mag_timer > 0:
    effects.append((190, 120, 255))
  speed_main = bool(player.fixed_team and player.fixed_team[2] == 'Speed')
  if (player.speed_timer > 0 and not speed_main) or player.dash_timer > 0:
    effects.append((105, 235, 165))
  if player.heal_timer > 0 or player.shield_amount > 0:
    effects.append((105, 255, 205))
  if player.giant_timer > 0:
    effects.append((195, 145, 255))
  if player.booom_debuff_timer > 0:
    effects.append((255, 135, 55))
  if not effects:
    return
  radius = player.radius
  margin = round(radius + 38 * player.scale)
  layer = pg.Surface((margin * 2 + 1, margin * 2 + 1), pg.SRCALPHA)
  for index, color in enumerate(effects):
    _glow(pg, screen, position, radius + 35 * player.scale, color, 0.48)
    orbit = radius + (8 + index * 5) * player.scale
    pygame_alpha = round(65 + 20 * math.sin(elapsed * 3 + index))
    pg.draw.circle(layer, (*color, pygame_alpha), (margin, margin),
                   round(orbit), max(1, round(player.scale)))
  if player.shield_amount > 0:
    pg.draw.circle(layer, (155, 255, 230, 120), (margin, margin),
                   round(radius + 6 * player.scale), max(1, round(2 * player.scale)))
  screen.blit(layer, (round(position[0] - margin), round(position[1] - margin)))


def impact_style(damage):
  """Return color, radius and ray count for actual HP damage."""
  strength = min(1.0, max(0.0, damage) / 120.0)
  if damage >= 100:
    color = (255, 95, 195)
  elif damage >= 60:
    color = (255, 125, 65)
  elif damage >= 35:
    color = (255, 210, 105)
  else:
    color = (125, 210, 255)
  return color, 24 + 65 * strength, 6 + round(14 * strength)


def draw_impact_energy(pg, screen, ball):
  for x, y, damage, age in ball.damage_popups:
    progress = min(1.0, max(0.0, age / 0.45))
    if progress >= 1:
      continue
    color, max_radius, count = impact_style(damage)
    # Damage popups are inset from the wall; place the flash on the castle.
    geom = ball.geometry
    wall_x = geom.field_left if x < geom.center_x else geom.field_right
    fade = 1 - progress
    _glow(pg, screen, (wall_x, y), max_radius * (0.9 + 0.5 * progress), color, fade)
    radius = round(max_radius * (0.12 + 0.7 * progress))
    margin = math.ceil(max_radius * 1.2) + 4
    layer = pg.Surface((margin * 2 + 1, margin * 2 + 1), pg.SRCALPHA)
    pg.draw.circle(layer, (*color, round(200 * fade)),
                   (margin, margin), max(1, radius), min(4, max(1, round(1 + damage / 55))))
    if progress < 0.3:
      pg.draw.circle(layer, (255, 245, 235, round(190 * (1 - progress / 0.3))),
                     (margin, margin), max(1, round(max_radius * (0.18 - progress * 0.35))))
    draw_spark_burst(pg, layer, (margin, margin), max_radius, progress, count, color)
    screen.blit(layer, (round(wall_x - margin), round(y - margin)))
