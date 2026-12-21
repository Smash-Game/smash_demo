"""試合フィールド・城壁・プレイヤー・ボール・Haste/スキルエフェクトの描画処理。"""
import math
from functools import lru_cache

from smash_demo.client.prediction import reconciled_draw_position
from smash_demo.client.presentation.effects import (
    DamageSkillTracker, DissolveOriginTracker, GemActivityTracker, GrimVisualTracker, HasteVisualTracker, HitImpactTracker, WindSpinTracker, WindTrailTracker, draw_alcohol_bubbles, draw_ball_energy, draw_contact_sparks,
    draw_haste_ball_energy, draw_hit_impacts, draw_wind_trails,
    draw_impact_energy, draw_player_energy, draw_slime_ball, draw_slime_player, draw_spark_burst,
    draw_smash_lightning, draw_spin_wake, draw_wind_spin_trail, environment_light_sources, ball_reflection_sources,
    draw_dissolving_energy, draw_grim_effects, draw_grim_blood_link, gem_light_color, visual_effect_fade,
)
from smash_demo.client.presentation.hud_renderer import (
    doubles_player_label,
    draw_doubles_stamina,
)
from smash_demo.client.presentation.theme import (
    CYAN,
    RED,
    SKILL_COLORS,
    WHITE,
    YELLOW,
)
from smash_demo.shared.rules import (
    BOOOM_BLAST_DURATION,
    BOOOM_MAX_STACKS,
    BASIC_POWER_ATK_BONUS,
    HASTE_SLASH_CURVE,
    HASTE_SLASH_HALF_HEIGHT,
    HASTE_SLASH_TIP_OFFSET,
    HASTE_WARP_RIFT_CLOSE_DURATION,
    HASTE_WARP_RIFT_CLOSED_HOLD_DURATION,
    HASTE_WARP_RIFT_FADE_DURATION,
    HASTE_WARP_TRAIL_DURATION,
    POWER_ATK_BONUS,
)
from smash_demo.shared.simulation import haste_slash_size


def _draw_fading_status_ring(pygame_mod, screen, color, pos, radius, remaining, style):
  fade = visual_effect_fade(remaining, style)
  if fade >= 1:
    pygame_mod.draw.circle(screen, color, pos, radius, 2)
    return
  size = radius * 2 + 2
  ring = pygame_mod.Surface((size, size), pygame_mod.SRCALPHA)
  pygame_mod.draw.circle(ring, color, (radius + 1, radius + 1), radius, 2)
  ring.set_alpha(round(255 * fade))
  screen.blit(ring, (pos[0] - radius - 1, pos[1] - radius - 1))


def draw_miko_blessings(pg, screen, player, position, elapsed):
  """Draw the three blessings as distinct, animated sacred auras."""
  timers = getattr(player, 'miko_timers', ())
  for index, remaining in enumerate(timers):
    if remaining <= 0 or index >= 3:
      continue
    color = ((255, 203, 105), (135, 208, 255), (255, 177, 211))[index]
    fade = visual_effect_fade(remaining, 'Shrine Maiden') * (0.55 if index == 1 else 0.8)
    scale = player.scale
    margin = round(player.radius + 78 * scale)
    layer = pg.Surface((margin * 2 + 1, margin * 2 + 1), pg.SRCALPHA)
    center = (margin, margin)
    pulse = 0.5 + 0.5 * math.sin(elapsed * 2.0)
    ring = player.radius + 16 * scale
    def point(angle, radius):
      return (round(margin + math.cos(angle) * radius),
              round(margin + math.sin(angle) * radius))

    # A dim halo keeps the centre readable while the bright geometry orbits it.
    pg.draw.circle(layer, (*color, round((13 + 6 * pulse) * fade)), center, round(ring + 20 * scale))
    pg.draw.circle(layer, (*color, round(75 * fade)), center, round(ring), max(1, round(2 * scale)))
    pg.draw.circle(layer, (*color, round(42 * fade)), center, round(ring + 6 * scale), 1)
    if index == 0:
      # Radiant prayer seal: two turning star polygons and sharp golden rays.
      for offset, radius, alpha in ((elapsed * 0.35, ring + 5 * scale, 105),
                                    (-elapsed * 0.22, ring - 3 * scale, 70)):
        corners = [point(offset + math.tau * n / 6, radius) for n in range(6)]
        for start in (0, 1):
          pg.draw.lines(layer, (*color, round(alpha * fade)), True,
                        [corners[start], corners[start + 2], corners[(start + 4) % 6]], 1)
      for n in range(8):
        angle = elapsed * 0.28 + math.tau * n / 8
        inner, outer = ring + 8 * scale, ring + (23 if n % 2 == 0 else 15) * scale
        pg.draw.line(layer, (255, 233, 170, round(185 * fade)), point(angle, inner), point(angle, outer), max(1, round(2 * scale)))
    elif index == 1:
      # A blue, faceted barrier turns slowly around the player.
      for direction, radius in ((1, ring + 7 * scale), (-1, ring - 2 * scale)):
        angle = direction * elapsed * 0.25 + math.pi / 6
        points = [point(angle + math.tau * n / 6, radius) for n in range(6)]
        pg.draw.polygon(layer, (*color, round(135 * fade)), points, max(1, round(2 * scale)))
      for n in range(6):
        angle = elapsed * 0.25 + math.tau * n / 6 + math.pi / 6
        pg.draw.circle(layer, (220, 247, 255, round(210 * fade)), point(angle, ring + 7 * scale), max(1, round(2 * scale)))
    else:
      # Soft petals open and close around a rose-coloured healing halo.
      for n in range(8):
        angle = elapsed * 0.17 + math.tau * n / 8
        outer = ring + (14 + 3 * pulse) * scale
        petals = [point(angle, ring - 4 * scale), point(angle - 0.13, ring + 5 * scale),
                  point(angle, outer), point(angle + 0.13, ring + 5 * scale)]
        pg.draw.polygon(layer, (*color, round(100 * fade)), petals, 1)
      for n in range(8):
        phase = (elapsed * (0.36 + n % 3 * 0.035) + n / 8) % 1
        x = margin + math.sin(n * 2.4 + elapsed * 0.9) * (ring + 9 * scale)
        y = margin + (24 - phase * 82) * scale
        alpha = round(205 * fade * math.sin(math.pi * phase))
        size = max(1, round((1.5 + (n % 2)) * scale))
        pg.draw.circle(layer, (255, 220, 235, alpha), (round(x), round(y)), size)
    for mote in range(4):
      angle = elapsed * (0.9 if index != 1 else -0.7) + mote * math.tau / 4
      x, y = point(angle, ring + 2 * scale)
      length = max(2, round((3 + 1.2 * math.sin(elapsed * 3 + mote)) * scale))
      pg.draw.line(layer, (*color, round(225 * fade)), (x - length, y), (x + length, y), 1)
      pg.draw.line(layer, (*color, round(225 * fade)), (x, y - length), (x, y + length), 1)
    screen.blit(layer, (round(position[0] - margin), round(position[1] - margin)))


def draw_power_ball_effect(pygame_mod, screen, ball, players, elapsed, foreground=False,
                           dissolve_origin=None) -> None:
  # Keep the aura visible throughout a Power buff, including after a rebound.
  bonus = max((
      (POWER_ATK_BONUS if player.power_timer > 0 else 0)
      + (BASIC_POWER_ATK_BONUS if player.basic_power_timer > 0 else 0)
      for player in players
  ), default=0)
  if bonus <= 0:
    return
  main_active = any(player.power_timer > 0 for player in players)
  if foreground and not main_active:
    return
  strength = min(1.0, bonus / (POWER_ATK_BONUS + BASIC_POWER_ATK_BONUS))
  scale = ball.radius / 32.0
  remaining = max(((player.power_timer if main_active else player.basic_power_timer)
                   for player in players), default=0)
  fade = visual_effect_fade(remaining, 'Power')
  margin = math.ceil(ball.radius + (42 + 34 * strength + 65 * (1 - fade) * main_active) * scale)
  effect = pygame_mod.Surface((margin * 2 + 1, margin * 2 + 1), pygame_mod.SRCALPHA)
  separate_rings = bool(main_active and not foreground and fade < 1 and dissolve_origin is not None)
  rings = pygame_mod.Surface((margin * 2 + 1, margin * 2 + 1), pygame_mod.SRCALPHA) if separate_rings else effect
  if not foreground:
    for index in range(2):
      phase = (elapsed * 0.9 + index * 0.5) % 1.0
      ring_radius = round(ball.radius + (5 + (14 + 8 * strength) * phase) * scale)
      alpha = round((125 + 65 * strength) * (1 - phase))
      pygame_mod.draw.circle(rings, (255, 130 + index * 35, 40, alpha),
                             (margin, margin), ring_radius, max(1, round(2 * scale)))
  if main_active:
    _draw_power_flames(pygame_mod, effect, margin, ball.radius, scale, strength, elapsed,
                       foreground, opacity=0.9, flame_opacity=0.9, spark_count=34,
                       dissolve=1 - fade)
  if fade < 1:
    effect.set_alpha(round(255 * math.sqrt(fade)))
  x, y = dissolve_origin if main_active and fade < 1 and dissolve_origin is not None else (ball.x, ball.y)
  screen.blit(effect, (round(x) - margin, round(y) - margin))
  if separate_rings:
    rings.set_alpha(round(255 * math.sqrt(fade)))
    screen.blit(rings, (round(ball.x) - margin, round(ball.y) - margin))


def _draw_power_flames(pygame_mod, effect, margin, radius, scale, strength, elapsed,
                       foreground=False, rising=False, opacity=1.0, flame_opacity=1.0,
                       spark_count=16, dissolve=0.0) -> None:
  # The back layer surrounds the ball; a softer front layer crosses its face.
  for index in range(22 if not foreground else 14):
    if rising:
      phase = (elapsed * (0.8 + (index % 5) * 0.11)
               + (index * 0.618034) % 1.0) % 1.0
    else:
      phase = (elapsed * (0.55 + (index % 4) * 0.08) + index * 0.38197) % 1.0
    angle = index * 2.39996
    spread = radius * ((0.3 + 0.45 * (index % 3) / 2) if foreground
                            else (0.8 + 0.2 * (index % 3) / 2))
    if rising:
      spread = radius * (0.8 + 0.2 * (index % 3) / 2)
    x = margin + math.cos(angle) * spread + math.sin(elapsed * 3 + index) * 3 * scale
    rise = (12 + 20 * strength) if rising else (10 + 15 * strength)
    y = margin + math.sin(angle) * spread - phase * rise * scale
    size = (8 + 9 * strength) * scale * (0.7 + 0.3 * math.sin(math.pi * phase))
    # Separate the actual flame tongues from the source before they go out.
    drift = dissolve * (24 + index % 6 * 8) * scale
    x += drift + math.sin(index * 2.1) * dissolve * 5 * scale
    y -= drift * (1.2 + index % 3 * 0.14)
    size *= 1 - 0.62 * dissolve
    alpha = round((22 + 22 * strength if foreground else 50 + 35 * strength)
                  * math.sin(math.pi * phase) * opacity * flame_opacity)
    rect = pygame_mod.Rect(round(x - size), round(y - size * 1.3),
                          max(1, round(size * 2)), max(1, round(size * 2.6)))
    pygame_mod.draw.ellipse(effect, (235, 65 + index % 3 * 25, 20,
                                     round(alpha * (1 - 0.7 * dissolve))), rect)
    inner = rect.inflate(-round(size * 0.65), -round(size * 0.8))
    pygame_mod.draw.ellipse(effect, (255, 170, 45, round(alpha * 0.8 * (1 - 0.7 * dissolve))), inner)
    if dissolve > 0:
      tongue = [(round(x - size * 0.65), round(y + size * 0.6)),
                (round(x - size * 0.75), round(y)),
                (round(x - size * 0.4), round(y - size * 0.6)),
                (round(x + size * 0.45), round(y - size * 1.8)),
                (round(x + size * 0.35), round(y - size * 0.5)),
                (round(x + size * 0.65), round(y)),
                (round(x + size * 0.45), round(y + size * 0.6))]
      pygame_mod.draw.polygon(effect, (255, 100, 20, round(alpha * dissolve)), tongue)
  for index in range(0 if foreground else spark_count):
    phase = (elapsed * (0.8 + index % 3 * 0.16) + index * 0.271) % 1.0
    angle = index * 2.39996 + math.sin(elapsed * 2 + index) * 0.18
    distance = radius * 0.85 + phase * (25 + 26 * strength) * scale
    x = margin + math.cos(angle) * distance
    y = margin + math.sin(angle) * distance - phase * 12 * scale
    x += dissolve * (24 + index % 7 * 8) * scale
    y -= dissolve * (38 + index % 5 * 12) * scale
    alpha = round(220 * (1 - phase) * opacity)
    size = max(1, round((1.2 + strength) * scale * (1 - phase * 0.5)))
    pygame_mod.draw.circle(effect, (255, 170 + index % 3 * 30, 65, alpha),
                           (round(x), round(y)), size)
def _draw_power_rings(pygame_mod, effect, player, margin: int, elapsed: float) -> None:
  for index in range(2):
    phase = (elapsed * 0.9 + index * 0.5) % 1.0
    ring = round(player.radius + (4 + 22 * phase) * player.scale)
    pygame_mod.draw.circle(effect, (255, 125 + index * 35, 45, round(150 * (1 - phase))),
                           (margin, margin), ring, max(1, round(2 * player.scale)))


def _draw_power_aura(pygame_mod, effect, player, margin: int, elapsed: float, include_rings=True) -> None:
  strength = POWER_ATK_BONUS / (POWER_ATK_BONUS + BASIC_POWER_ATK_BONUS)
  _draw_power_flames(pygame_mod, effect, margin, player.radius, player.scale, strength,
                     elapsed, rising=True, opacity=0.9, flame_opacity=0.9,
                     dissolve=1 - visual_effect_fade(player.power_timer, 'Power'))
  if include_rings:
    _draw_power_rings(pygame_mod, effect, player, margin, elapsed)

def _draw_rainbless_aura(pygame_mod, effect, player, margin: int, elapsed: float) -> None:
  for extra, alpha in ((18, 18), (11, 30), (5, 50)):
    pygame_mod.draw.circle(effect, (80, 185, 245, alpha), (margin, margin),
                           round(player.radius + extra), 2)
  for index in range(7):
    phase = (elapsed * 0.65 + index / 7) % 1.0
    x = margin + 24 * math.sin(index * 2.4 + elapsed * 1.2)
    y = margin + 38 - phase * 76
    alpha = int(190 * math.sin(math.pi * phase))
    pygame_mod.draw.line(
        effect, (115, 205, 255, alpha), (round(x), round(y)), (round(x), round(y - 7)), 2
    )
    if index % 2 == 0:
      pygame_mod.draw.line(
          effect,
          (210, 240, 255, alpha),
          (round(x - 3), round(y - 3)),
          (round(x + 3), round(y - 3)),
          2,
      )
  for index in range(6):
    phase = (elapsed * 0.55 + index / 6) % 1.0
    x = margin + math.sin(index * 2.3 + elapsed) * 31 * player.scale
    y = margin + (30 - phase * 60) * player.scale
    alpha = round(120 * math.sin(math.pi * phase))
    pygame_mod.draw.circle(effect, (140, 220, 255, alpha),
                           (round(x), round(y)), max(1, round(2 * player.scale)))

def _draw_speed_aura(pygame_mod, effect, player, margin: int, elapsed: float,
                     include_streaks=True, velocity=None) -> None:
  vx, vy = velocity if velocity is not None else (player.vx, player.vy)
  length = math.hypot(vx, vy)
  dx, dy = (
      (vx / length, vy / length)
      if length > 1
      else ((1.0, 0.0) if player.pid == 1 else (-1.0, 0.0))
  )
  # Elliptical arcs read as circulating air even when standing still.
  for strand in range(4):
    start = elapsed * (1.5 if strand % 2 == 0 else -1.2) + strand * math.pi / 2
    points = []
    for step in range(16):
      angle = start + step * 0.10
      along = math.cos(angle) * (player.radius + (12 + strand * 3) * player.scale)
      across = math.sin(angle) * (player.radius * 0.58 + strand * 3 * player.scale)
      points.append((round(margin + dx * along - dy * across),
                     round(margin + dy * along + dx * across)))
    for step in range(len(points) - 1):
      fade = math.sin(math.pi * (step + 0.5) / (len(points) - 1))
      pygame_mod.draw.lines(effect, (120, 225, 165, round(22 * fade)), False,
                            points[step:step + 2], max(1, round(7 * player.scale)))
      pygame_mod.draw.lines(effect, (195, 255, 215, round(65 * fade)), False,
                            points[step:step + 2], max(1, round(2 * player.scale)))
  if length > 1 and include_streaks:
    for index in range(5):
      offset = (index - 2) * 11 * player.scale
      distance = (24 + (elapsed * 85 + index * 13) % 36) * player.scale
      start = (round(margin - dx * distance - dy * offset),
               round(margin - dy * distance + dx * offset))
      end = (round(start[0] - dx * 16 * player.scale),
             round(start[1] - dy * 16 * player.scale))
      pygame_mod.draw.line(effect, (175, 245, 195, 100), start, end,
                           max(1, round(player.scale)))

def _draw_giant_aura(pygame_mod, effect, player, margin: int, elapsed: float) -> None:
  radius = player.radius + 8
  pygame_mod.draw.circle(effect, (180, 140, 255, 30), (margin, margin),
                         round(radius + 8), max(1, round(5 * player.scale)))
  for index in range(2):
    phase = (elapsed * 0.65 + index * 0.5) % 1.0
    ring_radius = radius + (4 + 22 * phase) * player.scale
    pygame_mod.draw.circle(effect, (190, 175, 255, round(65 * (1 - phase))),
                           (margin, margin), round(ring_radius),
                           max(1, round(2 * player.scale)))
  for index in range(4):
    start = elapsed * 1.5 + index * math.tau / 4
    points = [
        (
            round(margin + radius * math.cos(start + step * 0.09)),
            round(margin + radius * math.sin(start + step * 0.09)),
        )
        for step in range(8)
    ]
    pygame_mod.draw.lines(effect, (205, 175, 255, 170), False, points, 2)

_SPECIAL_AURA_RENDERERS = {
    "Power": ("power_timer", _draw_power_aura),
    "Rainbless": ("heal_timer", _draw_rainbless_aura),
    "Speed": ("speed_timer", _draw_speed_aura),
    "Giant": ("giant_timer", _draw_giant_aura),
}


def draw_special_effect(pygame_mod, screen, player, elapsed, wind_tail=None, dissolve_origin=None,
                        display_position=None) -> None:
  team = player.fixed_team
  if not team:
    return
  entry = _SPECIAL_AURA_RENDERERS.get(team[2])
  if entry is None:
    return
  timer_attr, renderer = entry
  if getattr(player, timer_attr, 0) <= 0:
    return

  fade = visual_effect_fade(getattr(player, timer_attr, 0), team[2])
  # The detached wind renderer morphs the ring itself; do not draw a second ring.
  if team[2] == 'Speed' and wind_tail is not None:
    return
  margin = round(player.radius + ((90 + 65 * (1 - fade)) if team[2] == "Power" else 75) * player.scale)
  effect = pygame_mod.Surface((margin * 2 + 1, margin * 2 + 1), pygame_mod.SRCALPHA)
  if team[2] == 'Speed':
    _draw_speed_aura(pygame_mod, effect, player, margin, elapsed, include_streaks=fade >= 1)
  elif team[2] == 'Power' and fade < 1 and dissolve_origin is not None:
    _draw_power_aura(pygame_mod, effect, player, margin, elapsed, include_rings=False)
  else:
    renderer(pygame_mod, effect, player, margin, elapsed)
  if fade < 1:
    opacity = math.sqrt(fade) if team[2] == 'Power' else fade ** 2 if team[2] == 'Speed' else fade
    effect.set_alpha(round(255 * opacity))
  drift = round((1 - fade) * 52 * player.scale) if team[2] in ('Speed', 'Rainbless') else 0
  x, y = (dissolve_origin if fade < 1 and dissolve_origin is not None and team[2] in ('Power', 'Rainbless')
          else display_position if display_position is not None else (player.x, player.y))
  screen.blit(effect, (round(x) - margin + drift, round(y) - margin - drift))
  if team[2] == 'Power' and fade < 1 and dissolve_origin is not None:
    rings = pygame_mod.Surface((margin * 2 + 1, margin * 2 + 1), pygame_mod.SRCALPHA)
    _draw_power_rings(pygame_mod, rings, player, margin, elapsed)
    rings.set_alpha(round(255 * math.sqrt(fade)))
    ring_x, ring_y = display_position if display_position is not None else (player.x, player.y)
    screen.blit(rings, (round(ring_x) - margin, round(ring_y) - margin))
  if fade < 1 and team[2] not in ('Power', 'Speed'):
    draw_dissolving_energy(pygame_mod, screen, (x, y), player.radius * 2,
                           team[2], SKILL_COLORS.get(team[2], WHITE), 1 - fade, distance_scale=1.9)


def _draw_haste_rift(pygame_mod, screen, x, y, scale, elapsed, openness=1.0, opacity=1.0):
  """Draw a rift that can narrow and fade after the warp."""
  openness = max(0.0, min(1.0, openness))
  opacity = max(0.0, min(1.0, opacity))
  if openness <= 0 or opacity <= 0:
    return
  margin = max(10, round(55 * scale))
  rift = pygame_mod.Surface((margin * 2 + 1, margin * 2 + 1), pygame_mod.SRCALPHA)
  pulse = 0.85 + 0.15 * math.sin(elapsed * 4)
  for width, height, color in ((48, 88, (100, 40, 200, 18)),
                                (34, 76, (165, 85, 245, 35)),
                                (22, 65, (180, 110, 255, 70))):
    rect = pygame_mod.Rect(0, 0, max(1, round(width * scale * pulse * openness)),
                           max(1, round(height * scale)))
    rect.center = (margin, margin)
    pygame_mod.draw.ellipse(rift, (*color[:3], round(color[3] * opacity)), rect)
  width_scale = scale * openness
  fissure = [(margin, round(margin - 32 * scale)),
             (round(margin + 7 * width_scale), round(margin - 10 * scale)),
             (round(margin + 3 * width_scale), round(margin + 5 * scale)),
             (margin, round(margin + 32 * scale)),
             (round(margin - 7 * width_scale), round(margin + 9 * scale)),
             (round(margin - 3 * width_scale), round(margin - 8 * scale))]
  pygame_mod.draw.polygon(rift, (18, 8, 35, round(235 * opacity)), fissure)
  pygame_mod.draw.lines(rift, (185, 120, 255, round(190 * opacity)), True, fissure,
                        max(1, round(2 * scale)))
  pygame_mod.draw.line(rift, (235, 215, 255, round(180 * opacity)), fissure[0], fissure[3], 1)
  screen.blit(rift, (round(x - margin), round(y - margin)))


def _draw_haste_effects(pygame_mod, screen, geom, p, elapsed=0.0) -> None:
  if p.haste_warp_trail is not None:
    x1, y1, x2, y2, remaining = p.haste_warp_trail
    warp_age = max(0.0, HASTE_WARP_TRAIL_DURATION - remaining)
    opacity = max(0.0, min(1.0, 1.0 - warp_age / HASTE_WARP_RIFT_CLOSE_DURATION))
    effect = pygame_mod.Surface((geom.width, geom.height), pygame_mod.SRCALPHA)
    for width, color, alpha in ((28, (105, 40, 200), 24),
                                (13, (180, 95, 255), 65),
                                (3, (235, 215, 255), 170)):
      pygame_mod.draw.line(effect, (*color, round(alpha * opacity)),
                           (round(x1), round(y1)), (round(x2), round(y2)),
                           max(1, round(width * p.scale)))
    for index in range(1, 7):
      fraction = index / 7
      center = (round(x1 + (x2 - x1) * fraction), round(y1 + (y2 - y1) * fraction))
      pygame_mod.draw.circle(effect, (170, 110, 245, round((35 + 45 * fraction) * opacity)),
                             center, max(2, round(p.core_radius * (0.8 + 0.2 * fraction))))
      pygame_mod.draw.circle(effect, (230, 205, 255, round(100 * opacity * fraction)),
                             center, max(2, round(p.core_radius * (0.8 + 0.2 * fraction))), 1)
    screen.blit(effect, (0, 0))
    rift_opacity = max(0.0, min(1.0, remaining / HASTE_WARP_RIFT_FADE_DURATION))
    closing = max(0.0, min(1.0, (remaining - HASTE_WARP_RIFT_FADE_DURATION
                                 - HASTE_WARP_RIFT_CLOSED_HOLD_DURATION)
                           / HASTE_WARP_RIFT_CLOSE_DURATION))
    openness = max(0.02, closing * closing)
    _draw_haste_rift(pygame_mod, screen, x1, y1, p.scale, elapsed, openness, rift_opacity)
    _draw_haste_rift(pygame_mod, screen, x2, y2, p.scale, elapsed, openness, rift_opacity)
  if p.haste_rift is not None:
    rift_x, rift_y = p.haste_rift
    _draw_haste_rift(pygame_mod, screen, rift_x, rift_y, p.scale, elapsed)
  if p.haste_slash is not None:
    slash_x, slash_y, remaining = p.haste_slash[:3]
    slash_scale = p.scale * haste_slash_size(remaining)
    direction = 1 if p.side == 1 else -1
    outer_left, outer_right, inner_left, inner_right = [], [], [], []
    for step in range(25):
      fraction = -1.0 + step / 12.0
      x = slash_x + direction * slash_scale * (
          HASTE_SLASH_TIP_OFFSET - HASTE_SLASH_CURVE * fraction * fraction
      )
      y = slash_y + fraction * HASTE_SLASH_HALF_HEIGHT * slash_scale
      dx = -2 * direction * HASTE_SLASH_CURVE * fraction
      dy = HASTE_SLASH_HALF_HEIGHT
      length = math.hypot(dx, dy)
      nx, ny = dy / length, -dx / length
      width = 7 * slash_scale * (1 - abs(fraction) ** 1.5)
      for left, right, half_width in (
          (outer_left, outer_right, width),
          (inner_left, inner_right, width * 0.3),
      ):
        left.append((round(x + nx * half_width), round(y + ny * half_width)))
        right.append((round(x - nx * half_width), round(y - ny * half_width)))
    glow = pygame_mod.Surface((geom.width, geom.height), pygame_mod.SRCALPHA)
    slash_fade = visual_effect_fade(remaining, 'HasteSlash')
    blade = (pygame_mod.Surface((geom.width, geom.height), pygame_mod.SRCALPHA)
             if slash_fade < 1 else screen)
    pygame_mod.draw.lines(glow, (155, 65, 255, 55), False, outer_left,
                          max(2, round(8 * slash_scale)))
    for index in range(7):
      fraction = -0.84 + index * 0.28
      curve_x = slash_x + direction * slash_scale * (
          HASTE_SLASH_TIP_OFFSET - HASTE_SLASH_CURVE * fraction * fraction
      )
      drift = (2 + 3 * ((elapsed * 5 + index * 0.37) % 1.0)) * slash_scale
      point = (round(curve_x - direction * drift),
               round(slash_y + fraction * HASTE_SLASH_HALF_HEIGHT * slash_scale))
      pygame_mod.draw.circle(glow, (215, 175, 255, 130), point,
                             max(1, round(slash_scale)))
    if slash_fade < 1:
      glow.set_alpha(round(255 * slash_fade))
    screen.blit(glow, (0, 0))
    pygame_mod.draw.polygon(blade, (170, 105, 230), outer_left + outer_right[::-1])
    pygame_mod.draw.polygon(blade, (35, 12, 60), inner_left + inner_right[::-1])
    pygame_mod.draw.lines(blade, (225, 200, 255), False, outer_left,
                          max(1, round(slash_scale)))
    if slash_fade < 1:
      blade.set_alpha(round(255 * slash_fade))
      screen.blit(blade, (0, 0))


def _draw_ball(pygame_mod, screen, ball, players, match_elapsed: float, lights=(), power_origin=None,
               wind_spin=False, haste_visual=False) -> None:
  b_pos = (int(ball.x), int(ball.y))
  draw_ball_energy(pygame_mod, screen, ball, match_elapsed)
  draw_haste_ball_energy(pygame_mod, screen, ball, match_elapsed, lingering=haste_visual)
  if ball.haste_strength() > 0:
    haste_color = YELLOW if ball.haste_boost >= 0.999 else SKILL_COLORS["Haste"]
    pygame_mod.draw.circle(screen, haste_color, b_pos, ball.radius + 9, 3)
  draw_power_ball_effect(pygame_mod, screen, ball, players, match_elapsed, dissolve_origin=power_origin)
  if ball.img:
    rect = ball.img.get_rect(center=b_pos)
    screen.blit(ball.img, rect)
  else:
    draw_slime_ball(pygame_mod, screen, ball, b_pos, match_elapsed, lights)
  if ball.is_smashed:
    draw_smash_lightning(pygame_mod, screen, ball, match_elapsed)
  draw_power_ball_effect(pygame_mod, screen, ball, players, match_elapsed, foreground=True,
                         dissolve_origin=power_origin)
  draw_spin_wake(pygame_mod, screen, ball, match_elapsed, wind=wind_spin)
  if ball.booom_owner is not None:
    pulse = 0.5 + 0.5 * math.sin(match_elapsed * 11.0)
    bomb_radius = max(5, round(ball.radius * 0.55))
    pygame_mod.draw.circle(screen, (85, 35, 25), b_pos, bomb_radius)
    pygame_mod.draw.circle(screen, (255, 110, 35), b_pos, bomb_radius, 2)
    pygame_mod.draw.circle(
        screen, (255, 185, 55), b_pos, ball.radius + 4 + round(2 * pulse), 1
    )
    fuse_start = (b_pos[0] + ball.radius // 3, b_pos[1] - ball.radius // 2)
    fuse_end = (b_pos[0] + ball.radius // 2 + 4, b_pos[1] - ball.radius - 5)
    pygame_mod.draw.line(screen, (85, 45, 30), fuse_start, fuse_end, 4)
    pygame_mod.draw.circle(screen, (255, 225, 80), fuse_end, 3 + round(2 * pulse))
    _draw_booom_stacks(pygame_mod, screen, b_pos[0], b_pos[1] - ball.radius, ball.booom_stacks, 4)
  if ball.booom_blast is not None:
    x, y, radius, remaining = ball.booom_blast
    progress = max(0.0, min(1.0, 1.0 - remaining / BOOOM_BLAST_DURATION))
    fade = 1.0 - progress
    diameter = max(1, math.ceil(radius * 2) + 1)
    effect = pygame_mod.Surface((diameter, diameter), pygame_mod.SRCALPHA)
    center = (diameter // 2, diameter // 2)
    pygame_mod.draw.circle(
        effect, (255, 145, 45, round(90 * fade)), center, round(radius)
    )
    for index in range(8):
      angle = index * math.tau / 8 + 0.19
      distance = radius * (0.2 + 0.45 * progress)
      smoke_center = (round(center[0] + math.cos(angle) * distance),
                      round(center[1] + math.sin(angle) * distance))
      smoke_radius = max(1, round(radius * (0.1 + 0.15 * progress)))
      pygame_mod.draw.circle(effect, (95, 70, 75, round(85 * fade * progress)),
                             smoke_center, smoke_radius)
      pygame_mod.draw.circle(effect, (255, 125, 40, round(65 * fade)),
                             smoke_center, max(1, round(smoke_radius * 0.55)))
    pygame_mod.draw.circle(
        effect, (255, 225, 130, round(210 * fade)), center,
        round(radius * (0.25 + 0.75 * progress)), max(1, round(4 * fade)),
    )
    draw_spark_burst(pygame_mod, effect, center, radius, progress, 12, (255, 180, 85))
    if progress < 0.35:
      pygame_mod.draw.circle(
          effect, (255, 245, 210, round(175 * (1 - progress / 0.35))),
          center, max(1, round(radius * (0.32 - progress * 0.5))),
      )
    screen.blit(effect, (round(x - center[0]), round(y - center[1])))


def _draw_booom_stacks(pygame_mod, screen, center_x, top, stacks, size=5):
  count = max(0, min(BOOOM_MAX_STACKS, stacks))
  spacing = size * 2 + 5
  for index in range(count):
    x = round(center_x + (index - (count - 1) / 2) * spacing)
    y = round(top - size - 3)
    pygame_mod.draw.circle(screen, (85, 35, 25), (x, y), size + 1)
    pygame_mod.draw.circle(screen, (255, 150, 55), (x, y), size)
    pygame_mod.draw.circle(screen, (255, 235, 170), (x, y), size, 1)


def _castle_segments(geom, app_state):
  """Return each wall segment and its owner's light color."""
  field_height = geom.field_height
  doubles = app_state.doubles_mode and not app_state.online_mode and len(app_state.extra_players) == 2
  sides = ((geom.field_left - 18, app_state.p1, 0),
           (geom.field_right, app_state.p2, 1))
  for x, player, teammate_index in sides:
    if doubles:
      upper_height = field_height // 2
      teammate = app_state.extra_players[teammate_index]
      yield x, geom.field_top, upper_height, gem_light_color(player)
      yield x, geom.field_top + upper_height, field_height - upper_height, gem_light_color(teammate)
    else:
      yield x, geom.field_top, field_height, gem_light_color(player)


def _castle_light_sources(geom, app_state):
  """Approximate each luminous wall with closely spaced local light sources."""
  sources = []
  for x, top, height, color in _castle_segments(geom, app_state):
    count = max(1, math.ceil(height / 55))
    for index in range(count):
      sources.append((x + 9, top + height * (index + 0.5) / count, 28, color, 0.25))
  return sources


def _draw_castles(pygame_mod, screen, geom, app_state) -> None:
  """Draw dark glass walls with a colored, luminous interior."""
  for x, top, height, color in _castle_segments(geom, app_state):
    base = tuple(round(component * 0.16) for component in color)
    middle = tuple(round(component * 0.35) for component in color)
    inner = tuple(round(component * 0.70) for component in color)
    glow = tuple(round(component * 0.80) for component in color)
    pygame_mod.draw.rect(screen, base, (x, top, 18, height))
    pygame_mod.draw.rect(screen, middle, (x + 3, top, 12, height))
    pygame_mod.draw.rect(screen, inner, (x + 7, top, 4, height))
    pygame_mod.draw.line(screen, glow, (x + 8, top), (x + 8, top + height - 1), 1)
    for y in range(top + 13, top + height, 38):
      pygame_mod.draw.circle(screen, glow, (x + 5 + (y // 38) % 8, y), 1)


@lru_cache(maxsize=4)
def _field_backdrop(pygame_mod, width, height):
  """Cache a quiet, softly mottled stone-and-water surface for the arena."""
  texture_w, texture_h = 192, 112
  pixels = bytearray(texture_w * texture_h * 4)
  for y in range(texture_h):
    ny = (y + 0.5) / texture_h
    for x in range(texture_w):
      nx = (x + 0.5) / texture_w
      wash = (0.50 * math.sin(nx * 11 + 1.5 * math.sin(ny * 8))
              + 0.32 * math.sin(ny * 17 - nx * 6)
              + 0.18 * math.sin(nx * 33 + ny * 21))
      center = max(0.0, 1.0 - math.hypot((nx - 0.5) * 1.3, (ny - 0.5) * 1.4))
      light = 7 * wash + 9 * center
      offset = (y * texture_w + x) * 4
      pixels[offset:offset + 4] = bytes((round(48 + light), round(55 + light),
                                         round(66 + light * 1.05), 255))
  texture = pygame_mod.image.frombuffer(bytes(pixels), (texture_w, texture_h), 'RGBA').copy()
  field = pygame_mod.transform.smoothscale(texture, (width, height))
  haze = pygame_mod.Surface((width, height), pygame_mod.SRCALPHA)
  for x, y, w, h, color in (
      (0.08, 0.12, 0.55, 0.58, (180, 195, 205, 3)),
      (0.45, 0.34, 0.48, 0.52, (170, 180, 205, 3)),
      (0.28, 0.05, 0.40, 0.42, (220, 205, 180, 2))):
    for step in range(8):
      fraction = 1 - step * 0.09
      haze.fill((0, 0, 0, 0))
      pygame_mod.draw.ellipse(haze, color,
                             (round(width * (x + w * (1 - fraction) / 2)),
                              round(height * (y + h * (1 - fraction) / 2)),
                              max(1, round(width * w * fraction)),
                              max(1, round(height * h * fraction))))
      field.blit(haze, (0, 0))
  for index in range(max(8, width * height // 23000)):
    x = (index * 137 + 53) % width
    y = (index * 179 + index * index * 7 + 31) % height
    shade = 91 + (index * 17) % 20
    pygame_mod.draw.circle(field, (shade + 8, shade + 8, shade + 12), (x, y), 1)
  # Quiet stems and leaves stay near the edges, away from the ball.
  for sx in (1, -1):
    for sy in (1, -1):
      corner_x, corner_y = (0 if sx == 1 else width - 1), (0 if sy == 1 else height - 1)
      def point(dx, dy):
        return corner_x + sx * dx, corner_y + sy * dy
      pygame_mod.draw.lines(field, (119, 130, 139), False,
                            [point(5, 48), point(12, 35), point(27, 24),
                             point(48, 18), point(72, 16)], 1)
      for dx, dy in ((20, 28), (39, 20), (59, 17)):
        leaf_x, leaf_y = point(dx, dy)
        pygame_mod.draw.ellipse(field, (119, 130, 139), (leaf_x - 4, leaf_y - 3, 9, 6), 1)
  center = (width // 2, height // 2)
  marker = max(12, min(60, height // 7))
  pygame_mod.draw.circle(field, (132, 144, 150), center, marker, 1)
  pygame_mod.draw.circle(field, (107, 119, 132), center, marker + 5, 1)
  for index in range(8):
    angle = index * math.tau / 8
    tip = (round(center[0] + (marker + 5) * math.cos(angle)),
           round(center[1] + (marker + 5) * math.sin(angle)))
    pygame_mod.draw.circle(field, (165, 170, 164), tip, 1)
  # The finished backdrop is fully opaque; avoid per-pixel alpha blending
  # when copying this large cached surface on every frame.
  return field.convert(32)


def draw_field(pygame_mod, screen, geom, app_state, assets) -> None:
  screen.fill((23, 35, 30))
  field_w = geom.field_right - geom.field_left
  field_h = geom.field_height
  screen.blit(_field_backdrop(pygame_mod, field_w, field_h), (geom.field_left, geom.field_top))
  pygame_mod.draw.rect(
      screen, (190, 210, 180), (geom.field_left, geom.field_top, field_w, field_h), 2
  )
  for x in (geom.field_left, geom.field_right):
    direction = 1 if x == geom.field_left else -1
    for y in (geom.field_top, geom.field_bottom):
      pygame_mod.draw.line(screen, (225, 231, 199), (x, y), (x + direction * 32, y), 2)
  for x in (geom.left_move_limit, geom.right_move_limit):
    pygame_mod.draw.line(screen, (150, 176, 151), (x, geom.field_top),
                         (x, geom.field_bottom), 1)
  _draw_castles(pygame_mod, screen, geom, app_state)

  # Lingering poison clouds and poisoned castle indicators use authoritative state.
  ball=app_state.ball
  if ball.poison_clouds or any(t>ball.elapsed for t in ball.poison_until):
    from smash_demo.shared.rules.skills import POISON_GAS_RADIUS, POISON_GAS_DURATION
    gas=pygame_mod.Surface((field_w,field_h),pygame_mod.SRCALPHA)
    radius=round(POISON_GAS_RADIUS*ball.scale)
    for x,y,pid,expiry in ball.poison_clouds:
      ratio=max(0,min(1,(expiry-ball.elapsed)/POISON_GAS_DURATION))
      pos=(round(x-geom.field_left),round(y-geom.field_top))
      color=(133,205,53) if pid%2 else (168,222,55)
      pygame_mod.draw.circle(gas,(*color,round(32+ratio*40)),pos,radius)
      pygame_mod.draw.circle(gas,(*color,round(45+ratio*60)),pos,radius,2)
    for side,until in enumerate(ball.poison_until,1):
      if until>ball.elapsed:
        x=2 if side==1 else field_w-8
        pygame_mod.draw.rect(gas,(164,220,48,150),(x,0,6,field_h))
    screen.blit(gas,(geom.field_left,geom.field_top))

  movement_practice = (getattr(app_state, "tutorial", None) is not None
                       and (app_state.tutorial.index == 0 or app_state.tutorial.comparison_no_ball)
                       and app_state.state == "playing")
  solo_practice = (getattr(app_state, "tutorial", None) is not None
                   and app_state.tutorial.solo and app_state.state == "playing")
  players = ((app_state.p1,) if solo_practice else
             (app_state.p1, app_state.p2, *app_state.extra_players))
  if getattr(app_state, '_wind_spin_ball', None) is not app_state.ball:
    app_state._wind_spin_ball = app_state.ball
    app_state._wind_spin_tracker = WindSpinTracker()
  wind_spin = app_state._wind_spin_tracker
  wind_spin.update(app_state.ball, players, app_state.match_elapsed)
  if getattr(app_state, '_haste_visual_ball', None) is not app_state.ball:
    app_state._haste_visual_ball = app_state.ball
    app_state._haste_visual_tracker = HasteVisualTracker()
  haste_visual = app_state._haste_visual_tracker
  haste_visual.update(app_state.ball, players)
  if getattr(app_state, '_damage_skill_ball', None) is not app_state.ball:
    app_state._damage_skill_ball = app_state.ball
    app_state._damage_skill_tracker = DamageSkillTracker()
  app_state._damage_skill_tracker.update(app_state.ball, players)
  interpolated = getattr(app_state, "draw_positions", None)
  positions = (interpolated[:-1] if interpolated else
               [reconciled_draw_position(p, app_state.online_client) for p in players])
  if getattr(app_state, '_grim_effect_ball', None) is not app_state.ball:
    app_state._grim_effect_ball = app_state.ball
    app_state._grim_visual_tracker = GrimVisualTracker()
  grim_visual = app_state._grim_visual_tracker
  grim_visual.update(players, app_state.match_elapsed)
  lights = environment_light_sources(app_state.ball, players)
  lights.extend(_castle_light_sources(geom, app_state))
  for p, position in zip(players, positions):
    if getattr(p, 'grim_active', False) or getattr(p, 'grim_sub_timer', 0) > 0:
      lights.append((position[0], position[1], p.radius, (175, 22, 38), 0.55))
    pulse = grim_visual.link_pulse(p, app_state.match_elapsed)
    opponent = next((other_position for other, other_position in zip(players, positions)
                     if other.side != p.side), None)
    if opponent is not None and pulse > 0:
      draw_grim_blood_link(pygame_mod, screen, opponent, position, app_state.match_elapsed, pulse)
  if getattr(app_state, '_gem_effect_ball', None) is not app_state.ball:
    app_state._gem_effect_ball = app_state.ball
    app_state._gem_activity_tracker = GemActivityTracker()
  gem_activity = app_state._gem_activity_tracker.update(players, app_state.match_elapsed)
  lights.extend(app_state._gem_activity_tracker.sub_light_sources(players, positions,
                                                                  app_state.match_elapsed))
  if getattr(app_state, '_wind_effect_ball', None) is not app_state.ball:
    app_state._wind_effect_ball = app_state.ball
    app_state._wind_effect_tracker = WindTrailTracker()
  app_state._wind_effect_tracker.update(players, positions, app_state.match_elapsed)
  draw_wind_trails(pygame_mod, screen, geom, app_state._wind_effect_tracker,
                   app_state.match_elapsed)
  if getattr(app_state, '_dissolve_effect_ball', None) is not app_state.ball:
    app_state._dissolve_effect_ball = app_state.ball
    app_state._dissolve_origin_tracker = DissolveOriginTracker()
  origin_tracker = app_state._dissolve_origin_tracker
  ball_power = max((p.power_timer for p in players), default=0)
  ball_power_origin = origin_tracker.update(('ball', 'Power'), ball_power, 'Power',
                                           (app_state.ball.x, app_state.ball.y))
  for p, pos in zip(players, positions):
    _draw_haste_effects(pygame_mod, screen, geom, p, app_state.match_elapsed)
    draw_x, draw_y = pos
    pos = (int(draw_x), int(draw_y))
    shield_time = max((shield.get('remaining', 0) for shield in getattr(p, 'shields', ())), default=0)
    heal_origin = origin_tracker.update((p.pid, 'Rainbless'), max(p.heal_timer, shield_time),
                                        'Rainbless', pos)
    main_heal_origin = origin_tracker.update((p.pid, 'Rainbless main'), p.heal_timer,
                                             'Rainbless', pos)
    power_origin = origin_tracker.update((p.pid, 'Power'), p.power_timer, 'Power', pos)
    draw_player_energy(pygame_mod, screen, p, pos, app_state.match_elapsed, heal_origin)
    draw_special_effect(pygame_mod, screen, p, app_state.match_elapsed,
                        app_state._wind_effect_tracker.dissipating.get(p.pid),
                        power_origin if p.fixed_team and p.fixed_team[2] == 'Power' else main_heal_origin,
                        pos)
    draw_miko_blessings(pygame_mod, screen, p, pos, app_state.match_elapsed)
    if p.poison_main_timer>0 or p.poison_sub_timer>0:
      pygame_mod.draw.circle(screen,(159,217,57),pos,p.radius+5,2)
    grim_pulse, level_up = grim_visual.pulse(p, app_state.match_elapsed)
    draw_grim_effects(pygame_mod, screen, p, pos, app_state.match_elapsed, grim_pulse, level_up,
                      grim_visual.heal_pulse(p, app_state.match_elapsed))
    if p.dash_timer > 0:
      trail = pygame_mod.Surface(
          (p.core_radius * 2 + 4, p.core_radius * 2 + 4), pygame_mod.SRCALPHA
      )
      for distance, alpha in ((32, 35), (20, 65), (9, 95)):
        trail.fill((0, 0, 0, 0))
        pygame_mod.draw.circle(
            trail,
            (*gem_light_color(p), alpha),
            (p.core_radius + 2, p.core_radius + 2),
            p.core_radius,
        )
        trail_x = pos[0] - p.dash_direction[0] * distance - p.core_radius - 2
        trail_y = pos[1] - p.dash_direction[1] * distance - p.core_radius - 2
        screen.blit(trail, (round(trail_x), round(trail_y)))
    draw_slime_player(pygame_mod, screen, p, pos, app_state.match_elapsed, lights,
                      gem_activity[p.pid])
    draw_alcohol_bubbles(pygame_mod, screen, p, pos, app_state.match_elapsed)

    if p.fixed_team and p.fixed_team[2] == "Booom":
      _draw_booom_stacks(pygame_mod, screen, pos[0], pos[1] - p.radius, p.booom_stacks)

    if app_state.doubles_mode and not app_state.online_mode:
      role = doubles_player_label(p)
      draw_doubles_stamina(pygame_mod, screen, p, geom)
    else:
      role = f"{p.pid}P"
    label_position = (pos[0], round(pos[1] - p.radius - 14))
    shadow = assets.font_s.render(role, True, (8, 12, 20))
    label = assets.font_s.render(role, True, WHITE)
    screen.blit(shadow, shadow.get_rect(center=(label_position[0] + 1, label_position[1] + 1)))
    screen.blit(label, label.get_rect(center=label_position))

    if p.is_broken:
      txt = assets.font_s.render(f"BREAK {p.break_timer:.1f}s", True, YELLOW)
      screen.blit(txt, (pos[0] - txt.get_width() // 2, round(pos[1] - p.radius - 42)))
    else:
      if p.power_timer > 0 and not (p.fixed_team and p.fixed_team[2] == "Power"):
        _draw_fading_status_ring(pygame_mod, screen, RED, pos, p.radius + 5, p.power_timer, 'Power')
      if p.speed_timer > 0 and not (p.fixed_team and p.fixed_team[2] == "Speed"):
        _draw_fading_status_ring(pygame_mod, screen, (105, 235, 165), pos, p.radius + 9, p.speed_timer, 'Speed')
      if p.haste_mag_timer > 0:
        _draw_fading_status_ring(pygame_mod, screen, SKILL_COLORS["Haste"], pos,
                                 p.radius + 13, p.haste_mag_timer, 'Haste')

  ball_lights = ball_reflection_sources(lights, players, positions, gem_activity)
  draw_wind_spin_trail(pygame_mod, screen, wind_spin, app_state.match_elapsed)
  if not movement_practice:
    draw_ball = app_state.ball
    if interpolated:
      from copy import copy
      draw_ball = copy(draw_ball)
      draw_ball.x, draw_ball.y = interpolated[-1]
    _draw_ball(pygame_mod, screen, draw_ball, players, app_state.match_elapsed, ball_lights,
               ball_power_origin, wind_spin.wind_spin, haste_visual.active)
  if getattr(app_state, '_hit_effect_ball', None) is not app_state.ball:
    app_state._hit_effect_ball = app_state.ball
    app_state._hit_effect_tracker = HitImpactTracker()
  tracker = app_state._hit_effect_tracker
  tracker.update(app_state.ball, players, positions, app_state.match_elapsed)
  draw_hit_impacts(pygame_mod, screen, tracker, app_state.match_elapsed)
  draw_contact_sparks(pygame_mod, screen, app_state.ball, players,
                      app_state.match_elapsed, positions,
                      online=app_state.online_client is not None)
  draw_impact_energy(pygame_mod, screen, app_state.ball, wind_spin.popup_flags, haste_visual.popup_flags)
