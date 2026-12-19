"""Procedural, presentation-only energy effects for a match."""
import math
from functools import lru_cache

from smash_demo.client.presentation.theme import GRAY, SKILL_COLORS
from smash_demo.shared.rules.player import PLAYER_CORE_RADIUS, PLAYER_RADIUS
from smash_demo.shared.rules.skills import BOOOM_BLAST_DURATION, DRINKER_ALCOHOL_MAX, GIANT_AURA_MULTIPLIER
from smash_demo.shared.simulation.abilities.grim_reaper import blood_level

NEUTRAL_GEM_LIGHT = (185, 195, 210)
SMASH_LIGHT_COLOR = (190, 105, 245)


def visual_effect_fade(remaining, style):
  """Fade presentation effects near their end without changing their timers."""
  duration = {'Power': 0.9, 'Rainbless': 0.8, 'Speed': 1.4,
              'Giant': 0.65, 'Haste': 0.35, 'HasteSlash': 0.05, 'Booom': 0.25,
              'Drinker': 0.7}.get(style, 0.5)
  amount = max(0.0, min(1.0, remaining / duration))
  return amount * amount * (3 - 2 * amount)


def _draw_drifting_wind(pg, screen, center, size, color, progress, origins, strength, distance_scale):
  """Long, fine strands drift up and right, with softly tapered ends."""
  margin = max(12, round(size * (1.4 + distance_scale)))
  layer = pg.Surface((margin * 2 + 1, margin * 2 + 1), pg.SRCALPHA)
  envelope = min(1.0, progress * 8) * (1 - progress) ** 1.25 * strength
  for i in range(9):
    if origins:
      sx, sy = origins[(i * 7) % len(origins)]
      ox, oy = (sx / 64 - 0.5) * size, (sy / 64 - 0.5) * size
    else:
      angle = i * 2.399963
      ox, oy = math.cos(angle) * size * 0.34, math.sin(angle) * size * 0.34
    travel = size * progress * (0.68 + 0.055 * (i % 5)) * distance_scale
    x = margin + ox + travel
    y = margin + oy - travel * 0.82
    length = size * (0.25 + (i % 4) * 0.045) * (0.75 + 0.25 * progress)
    points = []
    for j in range(13):
      t = j / 12
      wave = math.sin(t * math.pi * 2 + i * 1.7 + progress * 3) * size * 0.026
      points.append((round(x - length * (1 - t)),
                     round(y + length * 0.52 * (1 - t) + wave)))
    for j in range(12):
      alpha = round(220 * envelope * math.sin(math.pi * (j + 0.5) / 12))
      pg.draw.line(layer, (*color, alpha), points[j], points[j + 1], max(1, round(size / 55)))
  screen.blit(layer, (round(center[0] - margin), round(center[1] - margin)))


def draw_dissolving_energy(pg, screen, center, size, style, color, progress, origins=None,
                           strength=1.0, distance_scale=1.0):
  """Let the last light leave its source as element-shaped, rising fragments."""
  progress = max(0.0, min(1.0, progress))
  if progress <= 0 or progress >= 1 or strength <= 0:
    return
  fire = style in ('Power', 'power', 'Booom')
  water = style in ('Rainbless', 'heal', 'Drinker')
  wind = style in ('Speed', 'speed')
  if not (fire or water or wind):
    return
  if wind:
    _draw_drifting_wind(pg, screen, center, size, color, progress, origins, strength, distance_scale)
    return
  radius = max(8, round(size * (1.0 + 0.6 * distance_scale)))
  layer = pg.Surface((radius * 2 + 1, radius * 2 + 1), pg.SRCALPHA)
  base_alpha = math.sin(math.pi * progress) * (1 - progress * 0.45) * strength
  for i in range(16):
    if origins:
      sx, sy = origins[(i * 7) % len(origins)]
      ox, oy = (sx / 64 - 0.5) * size, (sy / 64 - 0.5) * size
    else:
      angle = i * 2.399963
      spread = size * (0.18 + 0.22 * ((i * 7) % 11) / 10)
      ox, oy = math.cos(angle) * spread, math.sin(angle) * spread
    drift = progress * size * (0.24 + (i % 5) * 0.065) * distance_scale
    wobble = math.sin(i * 2.3 + progress * 5) * size * 0.035 * progress
    x = round(radius + ox + drift + wobble)
    y = round(radius + oy - drift * (1.05 + (i % 3) * 0.15))
    alpha = round(190 * base_alpha * (0.65 + (i % 4) * 0.1))
    particle_size = max(1, round(size * (0.025 + (i % 3) * 0.008) * (1 - progress * 0.4)))
    if fire:
      hot = (255, 155 + (i % 3) * 25, 45)
      pg.draw.line(layer, (*color, alpha // 2), (x - particle_size, y + particle_size * 3),
                   (x, y), max(1, particle_size * 2))
      pg.draw.circle(layer, (*hot, alpha), (x, y), particle_size)
    elif water:
      pg.draw.circle(layer, (*color, alpha), (x, y), particle_size + 1, 1)
      pg.draw.circle(layer, (205, 245, 255, alpha // 2), (x, y), 1)
    else:
      length = max(3, round(size * (0.07 + i % 3 * 0.025)))
      pg.draw.line(layer, (*color, alpha), (x - length, y + length // 2),
                   (x, y), max(1, particle_size))
  screen.blit(layer, (round(center[0] - radius), round(center[1] - radius)))


def gem_light_color(player):
  """Choose the equipped main skill's light, independent of player or side."""
  team = getattr(player, "fixed_team", None)
  return SKILL_COLORS.get(team[2], NEUTRAL_GEM_LIGHT) if team and len(team) > 2 else NEUTRAL_GEM_LIGHT


def _mix_color(color, target, amount):
  return tuple(round(value * (1 - amount) + other * amount)
               for value, other in zip(color, target))


def _nebula_density(x, y):
  """Layer curved, irregular clouds rather than a straight luminous stripe."""
  along = 0.78 * x - 0.63 * y
  across = 0.63 * x + 0.78 * y
  bend = across + 0.18 * math.sin(3.7 * along + 0.7 * math.sin(4 * across))
  arm = math.exp(-((bend / 0.32) ** 2))
  folds = 0.5 + 0.5 * math.sin(12 * along + 7 * across + 1.4 * math.sin(5 * along))
  haze = 0.5 + 0.5 * math.sin(6 * x - 8 * y + 0.8 * math.sin(9 * y))
  return min(1.0, 0.12 + 0.62 * arm * (0.30 + 0.70 * folds) + 0.22 * haze)


def _slime_pixels(size=128):
  """Create dark, translucent galactic matter; the core supplies its color."""
  pixels = bytearray(size * size * 4)
  for y in range(size):
    ny = (y + 0.5) * 2 / size - 1
    for x in range(size):
      nx = (x + 0.5) * 2 / size - 1
      distance = math.hypot(nx, ny)
      if distance >= 1:
        continue
      edge = max(0.0, min(1.0, (1 - distance) * size / 2))
      depth = math.sqrt(max(0.0, 1 - distance * distance))
      rim = math.exp(-((distance - 0.91) / 0.055) ** 2)
      nebula = _nebula_density(nx, ny)
      highlight = math.exp(-(((nx + 0.36) / 0.28) ** 2
                             + ((ny + 0.53) / 0.12) ** 2))
      brightness = 4 + 5 * depth + 7 * rim + 20 * nebula + 12 * highlight
      offset = (y * size + x) * 4
      value = max(0, min(255, round(brightness)))
      pixels[offset:offset + 3] = bytes((value, value, value))
      pixels[offset + 3] = round(edge * min(135, 52 + 37 * depth + 20 * rim + 12 * nebula))
  return bytes(pixels)


@lru_cache(maxsize=1)
def _slime_body_texture(pg):
  size = 128
  return pg.image.frombuffer(_slime_pixels(size), (size, size), "RGBA").copy()


@lru_cache(maxsize=64)
def _slime_body(pg, radius):
  diameter = radius * 2 + 2
  body = pg.transform.smoothscale(_slime_body_texture(pg), (diameter, diameter))
  pg.draw.circle(body, (160, 160, 160, 50),
                 (radius + 1, radius + 1), radius, 1)
  return body


@lru_cache(maxsize=32)
def _dark_slime_body(pg, radius):
  """Deepen the unlit material while keeping the same translucent texture."""
  diameter = radius * 2 + 2
  body = pg.Surface((diameter, diameter), pg.SRCALPHA)
  pg.draw.circle(body, (0, 0, 0, 35), (radius + 1, radius + 1), radius)
  body.blit(_slime_body(pg, radius), (0, 0))
  return body


def prepare_slime_textures(pg):
  """Build common textures before the match loop."""
  _slime_body_texture(pg)
  _gem_halo_falloff()
  for color in (NEUTRAL_GEM_LIGHT, GRAY):
    _gem_texture(pg, color, color != GRAY, 0)
  for radius in (PLAYER_RADIUS, round(PLAYER_RADIUS * GIANT_AURA_MULTIPLIER)):
    _scattered_light(pg, radius, PLAYER_CORE_RADIUS, NEUTRAL_GEM_LIGHT)


def draw_slime_aura(pg, screen, player, position, elapsed):
  """Draw translucent jelly within the actual circular aura boundary."""
  radius = max(1, round(player.radius))
  center = (radius + 1, radius + 1)
  body = _slime_body(pg, radius)
  screen.blit(body, (round(position[0] - center[0]), round(position[1] - center[1])))


def _received_light(position, sources):
  """Return the strongest nearby light and its smooth distance attenuation."""
  best_color, best_strength = (0, 0, 0), 0.0
  for x, y, source_radius, color, strength in sources:
    distance = math.hypot(x - position[0], y - position[1])
    proximity = max(0.0, min(1.0, (source_radius + 110 - distance) / 110))
    amount = strength * proximity * proximity * (3 - 2 * proximity)
    if amount > best_strength:
      best_color, best_strength = color, amount
  return best_color, min(1.0, best_strength)


def draw_slime_surface(pg, screen, player, position, elapsed, lights=()):
  """Cover the core with a translucent top surface, as seen from above."""
  radius = max(1, round(player.radius))
  center = (radius + 1, radius + 1)
  size = radius * 2 + 2
  color = GRAY if player.is_broken else gem_light_color(player)
  reflected = ((145, 145, 145) if player.is_broken
               else _mix_color(color, (245, 245, 245), 0.42))
  sheen = pg.Surface((size, size), pg.SRCALPHA)
  pg.draw.circle(sheen, (145, 145, 145, 10), center, radius)
  # Bubbles drift at different speeds and depths rather than in a rigid ring.
  for index in range(6):
    direction = -1 if index % 2 else 1
    angle = (direction * elapsed * (0.10 + index * 0.025)
             + index * 2.39996 + player.pid)
    distance = radius * (0.62 + 0.035 * index + 0.025 * math.sin(elapsed * 0.8 + index))
    bubble = (round(center[0] + math.cos(angle) * distance),
              round(center[1] + math.sin(angle) * distance))
    bubble_radius = max(1, round(radius * (0.025 + index * 0.004)))
    world_pos = (position[0] + bubble[0] - center[0], position[1] + bubble[1] - center[1])
    light_color, amount = _received_light(world_pos, lights) if not player.is_broken else ((0, 0, 0), 0)
    bubble_color = _mix_color(reflected, light_color, amount * 0.7)
    pg.draw.circle(sheen, (*bubble_color, round(24 + 105 * amount)), bubble, bubble_radius, 1)
  for index in range(6):
    angle = index * 2.39996 + player.pid * 0.8 + 0.08 * math.sin(elapsed * 0.5 + index)
    distance = radius * (0.59 + 0.052 * index)
    star = (round(center[0] + math.cos(angle) * distance),
            round(center[1] + math.sin(angle) * distance))
    world_pos = (position[0] + star[0] - center[0], position[1] + star[1] - center[1])
    light_color, amount = _received_light(world_pos, lights) if not player.is_broken else ((0, 0, 0), 0)
    alpha = round(10 + 22 * (0.5 + 0.5 * math.sin(elapsed * (0.8 + index * 0.07) + index * 2)) + 100 * amount)
    pg.draw.circle(sheen, (*_mix_color(reflected, light_color, amount * 0.7), alpha), star, 1)
  if not player.is_broken:
    # Short curved glints read as light scattering inside the transparent skin.
    glint_color = (*reflected, 20)
    for side in (-1, 1):
      points = []
      for step in range(8):
        angle = side * 0.7 + step * 0.10 + 0.08 * math.sin(elapsed * 0.9)
        points.append((round(center[0] + radius * 0.83 * math.cos(angle)),
                       round(center[1] + radius * 0.83 * math.sin(angle))))
      pg.draw.lines(sheen, glint_color, False, points, 1)
  pg.draw.circle(sheen, (*reflected, 125 if not player.is_broken else 110), center, radius, 1)
  screen.blit(sheen, (round(position[0] - center[0]), round(position[1] - center[1])))


def _scattered_light_pixels(color, core_ratio, size=96):
  """Color the translucent nebula only with light emitted by its core."""
  pixels = bytearray(size * size * 4)
  dust = ((-0.72, -0.18), (-0.50, 0.54), (-0.18, -0.72),
          (0.30, -0.67), (0.59, 0.32), (0.15, 0.71))
  for y in range(size):
    ny = (y + 0.5) * 2 / size - 1
    for x in range(size):
      nx = (x + 0.5) * 2 / size - 1
      distance = math.hypot(nx, ny)
      if distance >= 1:
        continue
      edge = min(1.0, (1 - distance) * size / 2)
      illumination = 0.15 + 0.85 / (1 + (distance / core_ratio) ** 1.35)
      density = 0.18 + 1.10 * _nebula_density(nx, ny)
      sparkle = 0.0
      for star_x, star_y in dust:
        dx, dy = nx - star_x, ny - star_y
        if abs(dx) < 0.055 and abs(dy) < 0.055:
          sparkle = max(sparkle, math.exp(-(dx * dx + dy * dy) / 0.0008))
      offset = (y * size + x) * 4
      pixels[offset:offset + 3] = bytes(_mix_color(color, (225, 225, 225), 0.16))
      pixels[offset + 3] = min(255, round(edge * (
          (10 + 200 * illumination) * density + 180 * illumination * sparkle)))
  return bytes(pixels)


@lru_cache(maxsize=64)
def _scattered_light(pg, radius, core_radius, color):
  size = 96
  ratio = max(0.01, min(1.0, core_radius / radius))
  pixels = _scattered_light_pixels(color, ratio, size)
  texture = pg.image.frombuffer(pixels, (size, size), "RGBA").copy()
  diameter = radius * 2 + 2
  return pg.transform.smoothscale(texture, (diameter, diameter))


@lru_cache(maxsize=1)
def _gem_halo_falloff():
  """Reuse the color-independent light falloff for every halo."""
  size = 96
  falloff = []
  for y in range(size):
    ny = (y + 0.5) * 2 / size - 1
    for x in range(size):
      nx = (x + 0.5) * 2 / size - 1
      distance = math.hypot(nx, ny)
      if distance >= 1:
        continue
      falloff.append(((y * size + x) * 4, 90 * (1 - distance) ** 1.25))
  return tuple(falloff)


@lru_cache(maxsize=128)
def _gem_halo_texture(pg, color, intensity):
  size = 96
  pixels = bytearray(size * size * 4)
  light_color = bytes(_mix_color(color, (235, 235, 235), 0.55))
  for offset, strength in _gem_halo_falloff():
    pixels[offset:offset + 3] = light_color
    pixels[offset + 3] = min(255, round(strength * intensity / 8))
  return pg.image.frombuffer(bytes(pixels), (size, size), "RGBA").copy()


@lru_cache(maxsize=128)
def _gem_halo(pg, radius, color, intensity):
  """Cache a soft pool of light for one radius, color and pulse level."""
  diameter = radius * 2 + 2
  return pg.transform.smoothscale(_gem_halo_texture(pg, color, intensity), (diameter, diameter))


@lru_cache(maxsize=16)
def _ball_inner_light(pg, radius, color, strong=False):
  """A soft light suspended inside the ball's translucent material."""
  size = 64
  pixels = bytearray(size * size * 4)
  core_width = 0.42 if strong else 0.30
  core_strength, haze_strength = (200, 50) if strong else (175, 42)
  for y in range(size):
    ny = (y + 0.5) * 2 / size - 1
    for x in range(size):
      nx = (x + 0.5) * 2 / size - 1
      distance = math.hypot(nx, ny)
      if distance >= 1:
        continue
      core = math.exp(-((nx / core_width) ** 2 + (ny / core_width) ** 2))
      haze = math.exp(-((nx / 0.68) ** 2 + (ny / 0.68) ** 2))
      edge = min(1.0, (1 - distance) * size / 2)
      offset = (y * size + x) * 4
      pixels[offset:offset + 4] = bytes((*color, round(edge * (core_strength * core + haze_strength * haze))))
  texture = pg.image.frombuffer(bytes(pixels), (size, size), "RGBA").copy()
  return pg.transform.smoothscale(texture, (radius * 2 + 2, radius * 2 + 2))


def draw_slime_ball(pg, screen, ball, position, elapsed, lights=()):
  """Render the ball as translucent galactic matter lit from within."""
  radius = max(1, round(ball.radius))
  color = SMASH_LIGHT_COLOR if ball.is_smashed else (245, 247, 255)
  halo_radius = max(1, round(radius * 1.55))
  halo = _gem_halo(pg, halo_radius, color, 4)
  screen.blit(halo, (position[0] - halo_radius - 1, position[1] - halo_radius - 1))
  origin = (position[0] - radius - 1, position[1] - radius - 1)
  body = _dark_slime_body(pg, radius) if ball.is_smashed else _slime_body(pg, radius)
  screen.blit(body, origin)
  scattered = _scattered_light(pg, radius, max(1, round(radius * 0.28)), color)
  scattered.set_alpha(180 if ball.is_smashed else 120)
  screen.blit(scattered, origin)
  screen.blit(_ball_inner_light(pg, radius, color, ball.is_smashed), origin)
  _draw_light_reflections(pg, screen, radius, position, lights)
  sheen = pg.Surface((radius * 2 + 2, radius * 2 + 2), pg.SRCALPHA)
  center = radius + 1
  for index in range(5):
    angle = index * 2.39996 + 0.08 * elapsed * (-1 if index % 2 else 1)
    distance = radius * (0.58 + 0.065 * index)
    spot = (round(center + distance * math.cos(angle)), round(center + distance * math.sin(angle)))
    world_pos = (position[0] + spot[0] - center, position[1] + spot[1] - center)
    reflected, amount = _received_light(world_pos, lights)
    spot_color = _mix_color(color, reflected, amount * 0.7)
    pg.draw.circle(sheen, (*spot_color, round(35 + 90 * amount)), spot, max(1, round(radius * 0.035)), 1)
  pg.draw.circle(sheen, (*_mix_color(color, (245, 245, 255), 0.45), 150),
                 (center, center), radius, 1)
  screen.blit(sheen, origin)


def draw_gem_light(pg, screen, player, position, elapsed, activity=0.0):
  """Light the surrounding jelly from the core without extending its range."""
  if player.is_broken:
    return
  aura_radius = max(1, round(player.radius))
  color = gem_light_color(player)
  scattered = _scattered_light(pg, aura_radius, max(1, round(player.core_radius)), color)
  scattered.set_alpha(min(255, round(165 + 120 * activity + 9 * math.sin(elapsed * 0.65 + player.pid))))
  screen.blit(scattered, (round(position[0] - aura_radius - 1),
                          round(position[1] - aura_radius - 1)))
  radius = min(max(1, aura_radius - 1), max(1, round(player.core_radius * (1.7 + 0.8 * activity))))
  intensity = 7 + round(9 * activity + 0.5 + 0.5 * math.sin(elapsed * 1.8 + player.pid))
  halo = _gem_halo(pg, radius, color, intensity)
  screen.blit(halo, (round(position[0] - radius - 1), round(position[1] - radius - 1)))


def draw_gem_spill(pg, screen, player, position, elapsed, activity=0.0):
  """Let a restrained, core-colored glow fall beyond the aura's edge."""
  if player.is_broken:
    return
  radius = max(1, round(player.core_radius * (3.5 + 1.5 * activity)))
  intensity = 7 + round(9 * activity + 0.5 + 0.5 * math.sin(elapsed * 1.2 + player.pid))
  glow = _gem_halo(pg, radius, gem_light_color(player), intensity)
  screen.blit(glow, (round(position[0] - radius - 1), round(position[1] - radius - 1)))


def _orb_pixels(color, luminous=True, size=96, activity=0.0):
  """Create a deep translucent orb with light suspended beneath its surface."""
  pixels = bytearray(size * size * 4)
  for y in range(size):
    ny = (y + 0.5) * 2 / size - 1
    for x in range(size):
      nx = (x + 0.5) * 2 / size - 1
      distance = math.hypot(nx, ny)
      if distance >= 1:
        continue
      edge = min(1.0, (1 - distance) * size / 2)
      depth = math.sqrt(1 - distance * distance)
      width = 0.21 + 0.25 * activity
      light = math.exp(-(((nx - 0.12) / width) ** 2 + ((ny - 0.20) / (width * 1.12)) ** 2))
      reflection = math.exp(-(((nx + 0.34) / 0.22) ** 2 + ((ny + 0.43) / 0.09) ** 2))
      rim = math.exp(-((distance - 0.91) / 0.055) ** 2)
      inner_haze = math.exp(-(((nx + 0.15) / 0.55) ** 2 + ((ny - 0.10) / 0.32) ** 2))
      inner_light = ((0.76 + 0.85 * activity) * light + (0.10 + 0.24 * activity) * inner_haze
                     if luminous else 0.05 * light)
      offset = (y * size + x) * 4
      for index, component in enumerate(color):
        glass = ((13, 15, 20)[index] + (0.15 * component if luminous else 0)) * (0.5 + 0.5 * depth) + 28 * rim
        value = glass + component * inner_light
        value += (225, 235, 255)[index] * 0.28 * reflection
        pixels[offset + index] = max(0, min(255, round(value)))
      pixels[offset + 3] = round(edge * (145 + 70 * depth))
  return bytes(pixels)


@lru_cache(maxsize=64)
def _gem_texture(pg, color, luminous, level=0):
  size = 96
  return pg.image.frombuffer(_orb_pixels(color, luminous, size, level / 4), (size, size), "RGBA").copy()


@lru_cache(maxsize=128)
def _gem_body(pg, radius, color, luminous, level=0):
  diameter = radius * 2 + 2
  return pg.transform.smoothscale(_gem_texture(pg, color, luminous, level), (diameter, diameter))


def draw_gem_core(pg, screen, player, position, elapsed, activity=0.0):
  """Render a luminous orb while preserving optional custom player images."""
  radius = max(1, round(player.core_radius))
  x, y = position
  color = GRAY if player.is_broken else gem_light_color(player)
  if player.img:
    screen.blit(player.img, player.img.get_rect(center=position))
  else:
    gem = _gem_body(pg, radius, tuple(color), not player.is_broken, round(activity * 4))
    screen.blit(gem, (x - radius - 1, y - radius - 1))


def environment_light_sources(ball, players):
  """Collect lights from visible objects outside the player cores."""
  color = (210, 225, 245)
  strength = 0.18
  if ball.is_smashed:
    color, strength = SMASH_LIGHT_COLOR, 1.0
  elif ball.haste_strength() > 0:
    color, strength = SKILL_COLORS["Haste"], 0.85
  elif ball.booom_owner is not None:
    color, strength = SKILL_COLORS["Booom"], 0.85
  elif any(p.power_timer > 0 or p.basic_power_timer > 0 for p in players):
    color, strength = (255, 140, 55), 0.8
  sources = [(ball.x, ball.y, ball.radius, color, strength)]
  if ball.booom_blast is not None:
    x, y, radius, remaining = ball.booom_blast
    sources.append((x, y, radius, (255, 160, 65), min(1.0, max(0.0, remaining * 3))))
  for player in players:
    if player.is_broken:
      continue
    for attr in ("haste_rift", "haste_slash"):
      effect = getattr(player, attr, None)
      if effect is not None:
        sources.append((effect[0], effect[1], player.radius, SKILL_COLORS["Haste"], 0.9))
  return sources


def ball_reflection_sources(environment_lights, players, positions, activity):
  """Use external lights and player cores, excluding the ball's own light."""
  sources = list(environment_lights[1:])
  for player, position in zip(players, positions):
    if not player.is_broken:
      sources.append((position[0], position[1], player.core_radius,
                      gem_light_color(player), min(1.0, 0.35 + 0.8 * activity.get(player.pid, 0.0))))
  return sources


@lru_cache(maxsize=32)
def _environment_reflection(pg, radius):
  """A softly textured reflection facing right, rotated toward each light."""
  size = 64
  pixels = bytearray(size * size * 4)
  for y in range(size):
    ny = (y + 0.5) * 2 / size - 1
    for x in range(size):
      nx = (x + 0.5) * 2 / size - 1
      distance = math.hypot(nx, ny)
      if distance >= 1:
        continue
      facing = 0.18 + 0.82 * max(0.0, (nx + 0.12) / 1.12) ** 1.35
      edge = min(1.0, (1 - distance) * size / 2)
      rim = math.exp(-((distance - 0.84) / 0.13) ** 2)
      detail = 0.4 + 0.65 * _nebula_density(nx, ny) + 0.5 * rim
      offset = (y * size + x) * 4
      pixels[offset:offset + 4] = bytes((255, 255, 255, min(255, round(185 * facing * edge * detail))))
  texture = pg.image.frombuffer(bytes(pixels), (size, size), "RGBA").copy()
  return pg.transform.smoothscale(texture, (radius * 2 + 2, radius * 2 + 2))


def draw_environment_reflections(pg, screen, player, position, sources):
  """Reflect nearby lights on the side of the translucent aura facing them."""
  if not sources or player.is_broken:
    return
  _draw_light_reflections(pg, screen, max(1, round(player.radius)), position, sources)


def _draw_light_reflections(pg, screen, radius, position, sources):
  """Share the same directional material response between aura and ball."""
  for x, y, source_radius, color, strength in sources:
    dx, dy = x - position[0], y - position[1]
    distance = math.hypot(dx, dy)
    reach = radius + source_radius + 110
    proximity = max(0.0, min(1.0, (reach - distance) / 110))
    opacity = round(255 * strength * proximity * proximity * (3 - 2 * proximity))
    if opacity <= 0:
      continue
    reflection = _environment_reflection(pg, radius).copy()
    reflection.fill((*color, 255), special_flags=pg.BLEND_RGBA_MULT)
    if distance > 0.001:
      reflection = pg.transform.rotate(reflection, -math.degrees(math.atan2(dy, dx)))
    reflection.set_alpha(min(255, opacity))
    screen.blit(reflection, reflection.get_rect(center=(round(position[0]), round(position[1]))))


def draw_slime_player(pg, screen, player, position, elapsed, lights=(), activity=0.0):
  """Layer the core between the lower and upper surfaces of the aura."""
  draw_gem_spill(pg, screen, player, position, elapsed, activity)
  draw_slime_aura(pg, screen, player, position, elapsed)
  draw_gem_light(pg, screen, player, position, elapsed, activity)
  draw_gem_core(pg, screen, player, position, elapsed, activity)
  draw_environment_reflections(pg, screen, player, position, lights)
  core_light = () if player.is_broken else ((position[0], position[1], player.core_radius,
                                            gem_light_color(player), min(1.0, 0.27 + 0.85 * activity)),)
  draw_slime_surface(pg, screen, player, position, elapsed, (*lights, *core_light))


def draw_alcohol_bubbles(pg, screen, player, position, elapsed):
  """Let amber bubbles rise through the aura as alcohol accumulates."""
  strength = max(0.0, min(1.0, getattr(player, 'alcohol', 0.0) / DRINKER_ALCOHOL_MAX))
  if strength <= 0:
    return
  radius = max(1, player.radius)
  margin = max(4, round(radius * 1.5 + 6 * player.scale))
  bubbles = pg.Surface((margin * 2 + 1, margin * 2 + 1), pg.SRCALPHA)
  density = 44 * strength + 40 * strength * strength
  core_radius = getattr(player, 'core_radius', 0)
  pid = getattr(player, 'pid', 1)
  for index in range(math.ceil(density)):
    amount = min(1.0, density - index)
    phase = (elapsed * (0.4 + index % 5 * 0.025)
             + index * 0.618034 + pid * 0.13) % 1.0
    column = math.sin(index * 2.39996 + pid) * radius * 0.72
    x = column + math.sin(elapsed * 1.2 + index * 1.7) * radius * 0.045
    y = radius * (0.78 - 2.16 * phase)
    distance = math.hypot(x, y)
    core_clearance = max(0.0, min(1.0, (distance - core_radius * 0.8) / max(1, core_radius * 0.4)))
    fade = math.sin(math.pi * phase) * amount * core_clearance
    alpha = round((110 + 110 * strength) * fade)
    if alpha <= 0:
      continue
    bubble_radius = max(1, round(player.scale * (1.1 + (index % 4) * 0.35) * (0.85 + 0.5 * strength)))
    center = (round(margin + x), round(margin + y))
    pg.draw.circle(bubbles, (235, 170, 65, alpha), center, bubble_radius, 1)
    if bubble_radius > 1:
      glint = (center[0] - max(1, bubble_radius // 2), center[1] - max(1, bubble_radius // 2))
      pg.draw.circle(bubbles, (255, 235, 170, round(alpha * 0.75)), glint, 1)
  screen.blit(bubbles, (round(position[0] - margin), round(position[1] - margin)))


class GemActivityTracker:
  """Infer short activation flashes from existing, locally displayed match state."""

  def __init__(self):
    self.previous = {}
    self.flash_started = {}
    self.sub_flashes = {}

  def update(self, players, elapsed):
    active_ids = {player.pid for player in players}
    self.previous = {pid: value for pid, value in self.previous.items() if pid in active_ids}
    self.flash_started = {pid: value for pid, value in self.flash_started.items() if pid in active_ids}
    self.sub_flashes = {pid: value for pid, value in self.sub_flashes.items() if pid in active_ids}
    result = {}
    for player in players:
      cooldowns = (getattr(player, "skill_cooldown", 0), *getattr(player, "slot_cooldowns", ()))
      uses = tuple(getattr(player, "basic_uses", ()))
      state = (cooldowns, getattr(player, "sp", 0), getattr(player, "drinker_bottles", 0), uses)
      previous = self.previous.get(player.pid)
      team = getattr(player, "fixed_team", None)
      if (previous and team and any(new > old + 0.03 for new, old in
                                   zip(cooldowns[1:3], previous[0][1:3]))):
        consumed = [i for i, (new, old) in enumerate(zip(uses, previous[3])) if new < old]
        index = consumed[0] if consumed else next((i for i, name in enumerate(team[:2])
                                                   if name == "Speed"), None)
        color = SKILL_COLORS.get(team[index], NEUTRAL_GEM_LIGHT) if index is not None else gem_light_color(player)
        self.sub_flashes[player.pid] = (elapsed, color)
      if previous and (any(new > old + 0.03 for new, old in zip(cooldowns, previous[0]))
                       or state[1] < previous[1] - 20
                       or state[2] < previous[2]):
        self.flash_started[player.pid] = elapsed
      self.previous[player.pid] = state
      age = elapsed - self.flash_started.get(player.pid, elapsed - 1)
      flash = max(0.0, min(1.0, 1 - age / 0.7))
      held = max((visual_effect_fade(getattr(player, name, 0), style) for name, style in (
          ("power_timer", "Power"), ("basic_power_timer", "Power"),
          ("heal_timer", "Rainbless"), ("speed_timer", "Speed"),
          ("giant_timer", "Giant"), ("haste_mag_timer", "Haste"))), default=0)
      sustained = 0.60 * held
      result[player.pid] = 0.0 if player.is_broken else max(flash * flash, sustained)
    return result

  def sub_light_sources(self, players, positions, elapsed):
    """Add a brief, subtle moving light when a sub skill is activated."""
    sources = []
    for player, position in zip(players, positions):
      flash = self.sub_flashes.get(player.pid)
      if flash is None or player.is_broken:
        continue
      age = elapsed - flash[0]
      if not 0 <= age < 0.6:
        continue
      strength = 0.48 * (1 - age / 0.6) ** 2
      angle = player.pid * 1.7 + age * 1.2
      sources.append((position[0] + math.cos(angle) * player.radius * 0.8,
                      position[1] + math.sin(angle) * player.radius * 0.8,
                      player.radius * 0.5, flash[1], strength))
    return sources


class DissolveOriginTracker:
  """Follow the source initially, then freeze the dispersing afterglow."""

  def __init__(self):
    self.origins = {}
    self.previous = {}

  def update(self, key, remaining, style, position):
    previous = self.previous.get(key, 0)
    if remaining <= 0 or remaining > previous + 0.05:
      self.origins.pop(key, None)
    self.previous[key] = remaining
    fade = visual_effect_fade(remaining, style)
    if remaining <= 0 or fade >= 1:
      return None
    if fade > 0.5 and key not in self.origins:
      return tuple(position)
    if key not in self.origins:
      self.origins[key] = tuple(position)
    return self.origins[key]


WIND_RELEASE_DELAYS = (0.0, 0.08, 0.14, 0.22)
WIND_RELEASE_ENDS = (0.80, 0.96, 0.88, 1.0)


def _wind_strand_progress(progress, strand):
  start, end = WIND_RELEASE_DELAYS[strand], WIND_RELEASE_ENDS[strand]
  return max(0.0, min(1.0, (progress - start) / (end - start)))


def _wind_tip_fade(released, tip_position):
  """Soften the leading edge first, then let the rest dissolve behind it."""
  edge = 1.28 - 1.30 * released
  amount = max(0.0, min(1.0, (edge - tip_position) / 0.32))
  return amount * amount * (3 - 2 * amount)


class WindTrailTracker:
  """Keep short-lived display positions for active Speed main skills."""

  def __init__(self):
    self.trails = {}
    self.active_ids = set()
    self.dissipating = {}
    self.previous_wind = {}

  def update(self, players, positions, elapsed):
    current_ids = {player.pid for player in players}
    self.trails = {pid: trail for pid, trail in self.trails.items() if pid in current_ids}
    active_ids = set()
    for player, (x, y) in zip(players, positions):
      remaining = getattr(player, 'speed_timer', 0)
      previous = self.previous_wind.get(player.pid, 0)
      tail = self.dissipating.get(player.pid)
      if remaining > 0 and (previous <= 0 or remaining > previous + 0.05):
        self.dissipating.pop(player.pid, None)
        tail = None
      if remaining > 1.4:
        self.dissipating.pop(player.pid, None)
      elif remaining > 0 or previous > 0:
        if tail is None:
          started = elapsed - (1.4 - min(1.4, remaining))
          vx, vy = getattr(player, 'vx', 0), getattr(player, 'vy', 0)
          if math.hypot(vx, vy) <= 1:
            vx = 2 if getattr(player, 'pid', 1) == 1 else -2
            vy = 0
          tail = [started, x, y, getattr(player, 'radius', 26) * 2, vx, vy,
                  getattr(player, 'scale', 1), False]
          self.dissipating[player.pid] = tail
        progress = (elapsed - tail[0]) / 2.35
        if not tail[7]:
          tail[1:3] = [x, y]
          if progress >= 0.15 or remaining <= 0:
            tail[7] = True
      self.previous_wind[player.pid] = remaining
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
    self.previous_wind = {pid: value for pid, value in self.previous_wind.items() if pid in current_ids}
    self.dissipating = {pid: tail for pid, tail in self.dissipating.items()
                        if pid in current_ids and 0 <= elapsed - tail[0] < 2.35}


def _wind_release_paths(size, progress, velocity, elapsed=0.0, scale=1.0):
  """Continue the circulating aura while its strands gradually drift apart."""
  length = math.hypot(*velocity)
  dx, dy = ((velocity[0] / length, velocity[1] / length) if length > 1 else (1.0, 0.0))
  paths = []
  for strand in range(4):
    released = _wind_strand_progress(progress, strand)
    travel = released * (0.72 + 0.28 * released)
    drift_x = size * travel * (1.95 + (0.0, 0.38, 0.12, 0.52)[strand] * released)
    drift_y = size * travel * (1.35 + (0.78, 0.18, 0.60, 0.34)[strand] * released)
    sway = size * released * (1 - released) * 0.16 * math.sin(elapsed * 1.1 + strand * 2.1)
    rate = 1.5 if strand % 2 == 0 else -1.2
    release_age = max(0.0, (progress - WIND_RELEASE_DELAYS[strand]) * 2.35)
    onset = elapsed - release_age
    # Preserve the circulating phase, then quickly settle it as the wind is pulled away.
    orbit_time = onset + 0.18 * (1 - math.exp(-release_age / 0.18))
    start = orbit_time * rate + strand * math.pi / 2
    shrink = 1 - released * (0.26 + strand * 0.035)
    onset_angle = onset * rate + strand * math.pi / 2 + 0.75
    tangent_along = -math.sin(onset_angle) * (size / 2 + (12 + strand * 3) * scale)
    tangent_across = math.cos(onset_angle) * (size * 0.29 + strand * 3 * scale)
    tangent_x = dx * tangent_along - dy * tangent_across
    tangent_y = dy * tangent_along + dx * tangent_across
    pull_from_end = tangent_x - tangent_y * 0.72 >= 0
    eased_release = released * released * (3 - 2 * released)
    stretch = size * eased_release * (1.5 + strand * 0.12)
    points = []
    for i in range(16):
      t = i / 15
      angle = start + i * 0.10
      along_ring = math.cos(angle) * (size / 2 + (12 + strand * 3) * scale)
      across_ring = math.sin(angle) * (size * 0.29 + strand * 3 * scale)
      ring_x = (dx * along_ring - dy * across_ring) * shrink
      ring_y = (dy * along_ring + dx * across_ring) * shrink
      end_weight = t if pull_from_end else 1 - t
      pull = end_weight * end_weight * (3 - 2 * end_weight) * stretch
      flutter = (size * 0.055 * math.sin(math.pi * t) * released * (1 - released)
                 * math.sin(elapsed * 1.8 + strand * 1.7 + t * 2.4))
      points.append((drift_x + ring_x + sway + pull + flutter * 0.6,
                     -drift_y + ring_y + sway * 0.5 - pull * 0.72 + flutter))
    paths.append(points)
  return paths


def _draw_wind_release(pg, screen, center, size, progress, velocity=(0, 0), elapsed=0.0, scale=1.0):
  """Draw the original circulating strands as they open and drift away."""
  if not 0 <= progress < 1:
    return
  margin = max(12, round(size * (2.8 + 2.3 * progress)))
  layer = pg.Surface((margin * 2 + 1, margin * 2 + 1), pg.SRCALPHA)
  for strand, path in enumerate(_wind_release_paths(size, progress, velocity, elapsed, scale)):
    released = _wind_strand_progress(progress, strand)
    if released >= 1:
      continue
    opacity = (1 - released) ** (0.8 + (0.15, 0.0, 0.32, 0.2)[strand])
    layer.fill((0, 0, 0, 0))
    points = [(round(margin + x), round(margin + y)) for x, y in path]
    tip_at_end = path[-1][0] - path[-1][1] * 0.72 >= path[0][0] - path[0][1] * 0.72
    for i in range(15):
      fraction = (i + 0.5) / 15
      tip_position = fraction if tip_at_end else 1 - fraction
      taper = math.sin(math.pi * fraction) ** 1.25 * _wind_tip_fade(released, tip_position)
      if released > 0:
        pg.draw.lines(layer, (105, 210, 155, round(10 * released * opacity * taper)), False,
                      points[i:i + 2], max(1, round(13 * scale)))
      pg.draw.lines(layer, (120, 225, 165, round(22 * opacity * taper)), False,
                    points[i:i + 2], max(1, round(7 * scale)))
      pg.draw.lines(layer, (195, 255, 215, round(65 * opacity * taper)), False,
                    points[i:i + 2], max(1, round(2 * scale)))
    screen.blit(layer, (round(center[0] - margin), round(center[1] - margin)))


def draw_wind_trails(pg, screen, geom, tracker, elapsed):
  """Draw fading mint-colored strands along the observed movement path."""
  for started, x, y, size, vx, vy, scale, _ in tracker.dissipating.values():
    _draw_wind_release(pg, screen, (x, y), size, (elapsed - started) / 2.35,
                       (vx, vy), elapsed, scale)
  if not any(len(trail) >= 2 for trail in tracker.trails.values()):
    return
  layer = pg.Surface((geom.width, geom.height), pg.SRCALPHA)
  for pid, trail in tracker.trails.items():
    if tracker.previous_wind.get(pid, 0) <= 1.4:
      continue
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


def draw_haste_ball_energy(pg, screen, ball, elapsed, lingering=False):
  """Show the fading Haste boost without changing the ball's hit area."""
  strength = max(0.0, min(1.0, ball.haste_strength()))
  if lingering:
    strength = max(strength, 0.25)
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
  """Outline the ball and draw tilted bands of violet energy around it."""
  if not ball.is_smashed:
    return
  radius = ball.radius
  margin = max(4, round(radius * 2.2))
  layer = pg.Surface((margin * 2 + 1, margin * 2 + 1), pg.SRCALPHA)
  outline_radius = max(1, round(radius + 2))
  pg.draw.circle(layer, (30, 8, 48, 220), (margin, margin), outline_radius,
                 max(3, round(radius * 0.16)))
  pg.draw.circle(layer, (225, 170, 255, 235), (margin, margin), outline_radius,
                 max(1, round(radius * 0.065)))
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
    if distance < 0.01 or distance >= ball.radius + player.radius:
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
    brightness = 0.7 + 0.3 * intensity
    # Position at the edge of the ball facing the player, and eject sparks
    # along the relative direction of the sliding contact.
    contact_x = ball.x - nx * ball.radius
    contact_y = ball.y - ny * ball.radius
    sign = 1 if tangent_speed > 0 else -1
    tx, ty = -ny * sign, nx * sign
    margin = max(12, round(140 * player.scale))
    layer = pg.Surface((margin * 2 + 1, margin * 2 + 1), pg.SRCALPHA)
    for index in range(9 + round(22 * intensity)):
      phase = (elapsed * (3.2 + index * 0.22) + index * 0.31) % 1.0
      spread = math.sin(index * 8.7) * (0.6 + 0.6 * intensity)
      travel = (4 + (30 + 65 * intensity) * phase) * player.scale
      sx = margin + (tx + nx * spread) * travel
      sy = margin + (ty + ny * spread) * travel + 8 * phase * phase * player.scale
      length = (5 + (7 + 12 * intensity) * (1 - phase)) * player.scale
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


class DamageSkillTracker:
  """Infer cosmetic damage accents from the most recent visible game state."""

  def __init__(self):
    self.popups = []
    self.previous_smash = False
    self.previous_touch = None

  def update(self, ball, players):
    entries, seen = [], set()
    blast = getattr(ball, 'booom_blast', None)
    blast_used = False
    for x, y, damage, age in ball.damage_popups:
      old = next((i for i, item in enumerate(self.popups)
                  if i not in seen and item[:3] == (x, y, damage)
                  and item[3] <= age + 0.03), None)
      if old is not None:
        seen.add(old)
        entries.append((x, y, damage, age, self.popups[old][4]))
        continue
      side = 1 if x < ball.geometry.center_x else 2
      opponents = [p for p in players if p.side != side]
      attacker = next((p for p in opponents if p.pid == self.previous_touch),
                      opponents[0] if opponents else None)
      near_castle = min(abs(ball.x - ball.geometry.field_left),
                        abs(ball.x - ball.geometry.field_right)) <= ball.radius + 50
      castle_hit = near_castle and abs(y - ball.y) <= ball.radius + 50
      blast_hit = bool(blast and not blast_used and abs(blast[1] - y) <= ball.radius + 50
                       and abs(age - (BOOOM_BLAST_DURATION - blast[3])) <= 0.12
                       and abs((ball.geometry.field_left if side == 1 else ball.geometry.field_right)
                               - blast[0]) <= blast[2])
      if blast_hit:
        blast_used = True
      flags = frozenset(name for name, enabled in (
          ('booom', blast_hit),
          ('power', bool(attacker and (attacker.power_timer > 0 or attacker.basic_power_timer > 0)
                         and (castle_hit or blast_hit))),
          ('drinker', bool(attacker and attacker.alcohol >= 10 and (castle_hit or blast_hit))),
          ('smash', bool(castle_hit and not blast_hit and self.previous_smash)),
      ) if enabled)
      entries.append((x, y, damage, age, flags))
    self.popups = entries
    self.previous_smash = bool(ball.is_smashed)
    self.previous_touch = ball.last_touch_pid

  @property
  def popup_styles(self):
    return [item[4] for item in self.popups]


class HasteVisualTracker:
  """Keep the slash's appearance until the ball contacts a player or castle."""

  def __init__(self):
    self.active = False
    self.popups = []

  def update(self, ball, players):
    previous_active = self.active
    seen = set()
    entries = []
    for x, y, damage, age in ball.damage_popups:
      old = next((i for i, item in enumerate(self.popups)
                  if i not in seen and item[:3] == (x, y, damage)
                  and item[3] <= age + 0.03), None)
      if old is None:
        near_castle = min(abs(ball.x - ball.geometry.field_left),
                          abs(ball.x - ball.geometry.field_right)) <= ball.radius + 50
        haste = previous_active and near_castle and abs(y - ball.y) <= ball.radius + 50
      else:
        seen.add(old)
        haste = self.popups[old][4]
      entries.append((x, y, damage, age, haste))
    self.popups = entries
    sealed = any(getattr(player, 'haste_smash_sealed', False) for player in players)
    self.active = bool(ball.haste_boost > 0 or (previous_active and sealed))

  @property
  def popup_flags(self):
    return [item[4] for item in self.popups]


class WindSpinTracker:
  """Track Speed-assisted spin and its popup appearance on the client only."""

  def __init__(self):
    self.wind_spin = False
    self.contact_wind = False
    self.contact_pid = None
    self.spin_active = False
    self.last_touch = None
    self.popups = []
    self.trail = []

  def update(self, ball, players, elapsed=0.0):
    active = bool(ball.curve_rate)
    previous_wind = self.wind_spin
    seen = set()
    entries = []
    for x, y, damage, age in ball.damage_popups:
      old = next((i for i, item in enumerate(self.popups)
                  if i not in seen and item[:3] == (x, y, damage)
                  and item[3] <= age + 0.03), None)
      if old is None:
        geom = ball.geometry
        near_castle = min(abs(ball.x - geom.field_left), abs(ball.x - geom.field_right)) <= ball.radius + 50
        wind = previous_wind and near_castle and abs(y - ball.y) <= ball.radius + 50
      else:
        seen.add(old)
        wind = self.popups[old][4]
      entries.append((x, y, damage, age, wind))
    self.popups = entries

    contacts = [p for p in players if math.hypot(ball.x - p.x, ball.y - p.y)
                <= ball.radius + p.radius + 10 * p.scale]
    if contacts and not active:
      closest = min(contacts, key=lambda p: math.hypot(ball.x - p.x, ball.y - p.y))
      self.contact_wind = closest.speed_timer > 0 or closest.dash_timer > 0
      self.contact_pid = closest.pid
    if active and (not self.spin_active or ball.last_touch_pid != self.last_touch):
      owner = next((p for p in players if p.pid == ball.last_touch_pid), None)
      self.wind_spin = ((self.contact_wind and self.contact_pid == ball.last_touch_pid)
                        or bool(owner and (owner.speed_timer > 0 or owner.dash_timer > 0)))
      self.contact_wind = False
      self.contact_pid = None
    elif not active:
      self.wind_spin = False
    self.spin_active = active
    self.last_touch = ball.last_touch_pid
    if self.trail and elapsed < self.trail[-1][2]:
      self.trail.clear()
    self.trail = [point for point in self.trail if elapsed - point[2] < 0.5]
    if self.wind_spin and not previous_wind:
      self.trail.clear()
    if self.wind_spin and (not self.trail or elapsed - self.trail[-1][2] >= 0.025):
      if self.trail and math.hypot(ball.x - self.trail[-1][0], ball.y - self.trail[-1][1]) > 220:
        self.trail.clear()
      self.trail.append((ball.x, ball.y, elapsed))

  @property
  def popup_flags(self):
    return [item[4] for item in self.popups]


def draw_spin_wake(pg, screen, ball, elapsed, wind=False):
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
      r1 = r2 = orbit
      start = (round(margin + r1 * math.cos(angle1)), round(margin + r1 * math.sin(angle1)))
      end = (round(margin + r2 * math.cos(angle2)), round(margin + r2 * math.sin(angle2)))
      alpha = round((45 + segment * 16) * (0.55 + intensity * 0.45))
      if wind:
        alpha = round(alpha * 0.55)
      pg.draw.line(layer, ((105, 245, 165, alpha) if wind else (115, 220, 255, alpha)), start, end,
                   max(1, round(ball.radius * (0.04 + intensity * 0.04))))
    tip = (round(margin + orbit * math.cos(head)),
           round(margin + orbit * math.sin(head)))
    pg.draw.circle(layer, ((210, 255, 225, 120) if wind else (225, 250, 255, 220)), tip,
                   max(1, round(ball.radius * (0.04 + intensity * 0.04))))
  screen.blit(layer, (round(ball.x - margin), round(ball.y - margin)))


def draw_wind_spin_trail(pg, screen, tracker, elapsed):
  """Draw a fading trail along previously observed ball positions."""
  if len(tracker.trail) < 2:
    return
  layer = pg.Surface(screen.get_size(), pg.SRCALPHA)
  for first, second in zip(tracker.trail, tracker.trail[1:]):
    fade = max(0.0, 1.0 - (elapsed - first[2]) / 0.5)
    start = (round(first[0]), round(first[1]))
    end = (round(second[0]), round(second[1]))
    pg.draw.line(layer, (55, 205, 120, round(25 * fade)), start, end, 7)
    pg.draw.line(layer, (170, 255, 200, round(65 * fade)), start, end, 2)
  screen.blit(layer, (0, 0))


def draw_player_energy(pg, screen, player, position, elapsed, dissolve_origin=None):
  effects = []
  power_main = bool(player.fixed_team and player.fixed_team[2] == 'Power'
                    and player.power_timer > 0)
  if (player.power_timer > 0 or player.basic_power_timer > 0) and not power_main:
    effects.append(((255, 100, 55), visual_effect_fade(max(player.power_timer, player.basic_power_timer), 'Power'), None))
  if player.haste_mag_timer > 0:
    effects.append(((190, 120, 255), visual_effect_fade(player.haste_mag_timer, 'Haste'), None))
  speed_main = bool(player.fixed_team and player.fixed_team[2] == 'Speed')
  if (player.speed_timer > 0 and not speed_main) or player.dash_timer > 0:
    effects.append(((105, 235, 165), visual_effect_fade(max(player.speed_timer, player.dash_timer), 'Speed'), None))
  if player.heal_timer > 0 or player.shield_amount > 0:
    rainbless_main = bool(player.fixed_team and player.fixed_team[2] == 'Rainbless'
                          and player.heal_timer > 0)
    shield_time = max((shield.get('remaining', 0) for shield in getattr(player, 'shields', ())), default=0)
    shield_fade = visual_effect_fade(shield_time, 'Rainbless') if shield_time else float(player.shield_amount > 0)
    effects.append(((105, 200, 255) if rainbless_main else (105, 255, 205),
                    max(visual_effect_fade(player.heal_timer, 'Rainbless'), shield_fade),
                    None if rainbless_main else 'heal'))
  if player.giant_timer > 0:
    effects.append(((195, 145, 255), visual_effect_fade(player.giant_timer, 'Giant'), None))
  if player.booom_debuff_timer > 0:
    effects.append(((255, 135, 55), visual_effect_fade(player.booom_debuff_timer, 'Booom'), None))
  if not effects:
    return
  radius = player.radius
  margin = round(radius + 38 * player.scale)
  layer = pg.Surface((margin * 2 + 1, margin * 2 + 1), pg.SRCALPHA)
  for index, (color, fade, scatter_style) in enumerate(effects):
    _glow(pg, screen, position, radius + 35 * player.scale, color, 0.48 * fade)
    orbit = radius + (8 + index * 5) * player.scale
    pygame_alpha = round((65 + 20 * math.sin(elapsed * 3 + index)) * fade)
    pg.draw.circle(layer, (*color, pygame_alpha), (margin, margin),
                   round(orbit), max(1, round(player.scale)))
    if scatter_style and fade < 1:
      draw_dissolving_energy(pg, screen, dissolve_origin or position, radius * 2, scatter_style, color,
                             1 - fade, strength=0.65)
  if player.shield_amount > 0:
    pg.draw.circle(layer, (155, 255, 230, round(120 * shield_fade)), (margin, margin),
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


def draw_impact_energy(pg, screen, ball, wind_popups=(), haste_popups=()):
  for index, (x, y, damage, age) in enumerate(ball.damage_popups):
    progress = min(1.0, max(0.0, age / 0.45))
    if progress >= 1:
      continue
    color, max_radius, count = impact_style(damage)
    wind = index < len(wind_popups) and wind_popups[index]
    haste = index < len(haste_popups) and haste_popups[index]
    if haste:
      color = (155, 65, 255)
    elif wind:
      color = (105, 245, 155)
    wind = wind and not haste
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
      flash_color = (35, 12, 60) if haste else (255, 245, 235)
      pg.draw.circle(layer, (*flash_color, round(190 * (1 - progress / 0.3))),
                     (margin, margin), max(1, round(max_radius * (0.18 - progress * 0.35))))
    draw_spark_burst(pg, layer, (margin, margin), max_radius, progress, count, color)
    if haste:
      size = max_radius * (0.25 + progress * 0.22)
      fissure = [(margin, round(margin - size)),
                 (round(margin + size * 0.2), margin),
                 (margin, round(margin + size)),
                 (round(margin - size * 0.2), margin)]
      pg.draw.polygon(layer, (18, 8, 35, round(220 * fade)), fissure)
      pg.draw.lines(layer, (185, 120, 255, round(190 * fade)), True, fissure, 2)
    if wind:
      for strand in range(3):
        phase = strand * math.tau / 3 + progress * 3
        points = []
        for step in range(10):
          angle = phase + step * 0.18
          radius = max_radius * (0.18 + progress * 0.55 + step * 0.025)
          points.append((round(margin + radius * math.cos(angle)),
                         round(margin + radius * math.sin(angle) * 0.7)))
        pg.draw.lines(layer, (*color, round(210 * fade)), False, points, 2)
    screen.blit(layer, (round(wall_x - margin), round(y - margin)))


class GrimVisualTracker:
  """Track observed point and level changes for presentation-only pulses."""
  def __init__(self):
    self.previous = {}
    self.pulses = {}
    self.links = {}
    self.previous_hp = {}
    self.heals = {}

  def update(self, players, elapsed):
    damaged_sides = {
        getattr(player, 'side', None) for player in players
        if getattr(player, 'hp', None) is not None
        and player.pid in self.previous_hp
        and player.hp < self.previous_hp[player.pid] - 0.000001
    }
    for player in players:
      points = max(0.0, getattr(player, 'blood_points', 0.0))
      current = (int(points), blood_level(player))
      old = self.previous.get(player.pid)
      if old is not None and (current[0] > old[0] or current[1] > old[1]):
        self.pulses[player.pid] = (elapsed, current[1] > old[1])
      if (old is not None and current[0] > old[0]
          and any(side is not None and side != getattr(player, 'side', None) for side in damaged_sides)):
        self.links[player.pid] = elapsed
      self.previous[player.pid] = current
      hp = getattr(player, 'hp', None)
      previous_hp = self.previous_hp.get(player.pid)
      if hp is not None and previous_hp is not None and hp > previous_hp + 0.01 and getattr(player, 'grim_sub_timer', 0) > 0:
        self.heals[player.pid] = elapsed
      if hp is not None:
        self.previous_hp[player.pid] = hp

  def pulse(self, player, elapsed):
    event = self.pulses.get(player.pid)
    if event is None:
      return 0.0, False
    age = elapsed - event[0]
    if not 0 <= age < 0.8:
      return 0.0, False
    return 1.0 - age / 0.8, event[1]


  def link_pulse(self, player, elapsed):
    started = self.links.get(player.pid)
    if started is None or not 0 <= elapsed - started < 0.8:
      return 0.0
    return 1.0 - (elapsed - started) / 0.8

  def heal_pulse(self, player, elapsed):
    started = self.heals.get(player.pid)
    if started is None or not 0 <= elapsed - started < 0.7:
      return 0.0
    return 1.0 - (elapsed - started) / 0.7


def draw_grim_effects(pg, screen, player, position, elapsed, pulse=0.0, level_up=False, healing=0.0):
  """Show persistent blood power and the separate temporary sub buff."""
  active = getattr(player, 'grim_active', False)
  remaining = getattr(player, 'grim_sub_timer', 0.0)
  if not active and remaining <= 0 and pulse <= 0 and healing <= 0:
    return
  scale = player.scale
  margin = max(8, math.ceil(player.radius + 75 * scale))
  layer = pg.Surface((margin * 2 + 1, margin * 2 + 1), pg.SRCALPHA)
  center = (margin, margin)
  radius = player.radius + 9 * scale
  if active:
    # A subdued dark halo and red embers remain present for the whole skill.
    pg.draw.circle(layer, (45, 2, 13, 32), center, round(radius + 12 * scale))
    pg.draw.circle(layer, (155, 15, 34, 70), center, round(radius), max(1, round(2 * scale)))
    for index in range(8):
      phase = (elapsed * (0.42 + index % 3 * 0.04) + index / 8) % 1
      angle = index * math.tau / 8 + 0.2 * math.sin(elapsed + index)
      x = margin + math.cos(angle) * radius
      y = margin + math.sin(angle) * radius * 0.65 - phase * 25 * scale
      alpha = round(160 * math.sin(math.pi * phase))
      pg.draw.line(layer, (210, 28, 43, alpha), (round(x), round(y)),
                   (round(x + math.sin(elapsed * 2 + index) * 3 * scale), round(y - 7 * scale)),
                   max(1, round(2 * scale)))
  if remaining > 0:
    fade = min(1.0, remaining / 0.4)
    for index in range(3):
      angle = -elapsed * 1.5 + index * math.tau / 3
      start = (round(margin + math.cos(angle) * (radius + 5 * scale)),
               round(margin + math.sin(angle) * (radius + 5 * scale)))
      end = (round(margin + math.cos(angle + 0.32) * (radius + 12 * scale)),
             round(margin + math.sin(angle + 0.32) * (radius + 12 * scale)))
      pg.draw.line(layer, (240, 70, 72, round(210 * fade)), start, end, max(1, round(3 * scale)))
  if pulse > 0:
    r = round(radius + (1 - pulse) * (28 if level_up else 15) * scale)
    pg.draw.circle(layer, (255, 90 if level_up else 45, 55, round(105 * pulse)), center,
                   r, max(1, round((3 if level_up else 2) * scale)))
  if healing > 0:
    for index in range(5):
      angle = index * math.tau / 5 + elapsed
      distance = (8 + 22 * healing) * scale
      x = round(margin + math.cos(angle) * distance)
      y = round(margin + math.sin(angle) * distance)
      pg.draw.circle(layer, (255, 145, 145, round(220 * healing)), (x, y), max(1, round(2 * scale)))
  screen.blit(layer, (round(position[0] - margin), round(position[1] - margin)))


def draw_grim_blood_link(pg, screen, source, target, elapsed, pulse):
  """Suggest an observed blood-point gain flowing from the opposing side."""
  if pulse <= 0:
    return
  for index in range(3):
    t = max(0.0, min(1.0, 1 - pulse + index * 0.12))
    x = source[0] + (target[0] - source[0]) * t
    y = source[1] + (target[1] - source[1]) * t - math.sin(t * math.pi) * 20
    radius = 2 + index
    particle = pg.Surface((radius * 2 + 1, radius * 2 + 1), pg.SRCALPHA)
    pg.draw.circle(particle, (200, 25, 44, round(160 * pulse)), (radius, radius), radius)
    screen.blit(particle, (round(x) - radius, round(y) - radius))




def prepare_match_lights(pg, ball, players):
  """Yield after each cached texture so input stays live during countdown."""
  radius = max(1, round(ball.radius))
  yield _dark_slime_body(pg, radius)
  yield _environment_reflection(pg, radius)
  for strong, color in ((False, (245, 247, 255)), (True, SMASH_LIGHT_COLOR)):
    yield _scattered_light(pg, radius, max(1, round(radius * 0.28)), color)
    yield _ball_inner_light(pg, radius, color, strong)
    yield _gem_halo(pg, max(1, round(radius * 1.55)), color, 4)
  for level in range(5):
    yield _gem_texture(pg, GRAY, False, level)
  for player in players:
    color = tuple(gem_light_color(player))
    for level in range(5):
      yield _gem_texture(pg, color, True, level)
    for multiplier in (1, GIANT_AURA_MULTIPLIER):
      radius = max(1, round(PLAYER_RADIUS * player.scale * multiplier))
      yield _environment_reflection(pg, radius)
      yield _scattered_light(pg, radius, max(1, round(player.core_radius)), color)
