"""HUD描画（HPバー・腐食警告・SP/スタミナ・スキルスロット・オンライン統計・ダメージポップアップ）。"""
import math
from functools import lru_cache

from smash_demo.client.input.controller import KEYBOARD_DEVICE, KEY_MOUSE_DEVICE
from smash_demo.client.net import SNAPSHOT_TICK_RATE
from smash_demo.client.presentation.effects import (
    _nebula_density, draw_dissolving_energy, gem_light_color, visual_effect_fade,
)
from smash_demo.client.presentation.theme import (
    BLACK,
    CYAN,
    DARK_GRAY,
    GRAY,
    GREEN,
    PANEL_BG,
    RED,
    SINGLE_HUD_BAR_WIDTH,
    SINGLE_CARD_WIDTH,
    SINGLE_CARD_HEIGHT,
    SINGLE_CARD_GAP,
    SKILL_COLORS,
    WHITE,
    YELLOW,
    character_display_name,
)
from smash_demo.shared.rules import (
    BOOOM_MAX_STACKS,
    BOOOM_REMOTE_DELAY,
    BOOOM_STACK_INTERVAL,
    DAMAGE_POPUP_DURATION,
    DEFAULT_GEOMETRY,
    DRINKER_ALCOHOL_MAX,
    DRINKER_BOTTLE_INTERVAL,
    DRINKER_DAMAGE_THRESHOLD,
    DRINKER_MAX_BOTTLES,
    FIXED_COOLDOWNS,
    SPEED_MAIN_COOLDOWN,
    MAX_SMASH_STOCK,
    MAX_SP,
    MIKO_MAIN_DURATION,
    GIANT_MAIN_COOLDOWN,
    GRIM_COOLDOWN_SMASHES,
    SKILL_COOLDOWN,
    SP_READY_FLASH_DURATION,
)
from smash_demo.shared.simulation.abilities.haste import haste_blocks_smash, haste_second_stage_blocked
from smash_demo.shared.simulation.abilities.grim_reaper import blood_level


_DAMAGE_POPUP_SETTLE_TIME = 0.55


def damage_popup_style(damage: float) -> tuple[float, tuple[int, int, int]]:
  """Return the initial HUD-only scale and color for a damage popup."""
  size = 0.75 + min(max(damage, 0.0), 150.0) / 150.0 * 1.35
  color = (
      (255, 95, 175)
      if damage >= 100
      else (255, 145, 65)
      if damage >= 60
      else (255, 225, 105)
      if damage >= 35
      else (245, 250, 255)
  )
  return size, color


def _damage_popup_scale(initial_size: float, age: float) -> float:
  """Settle every damage number to the same readable size after its impact."""
  progress = min(1.0, max(0.0, age / _DAMAGE_POPUP_SETTLE_TIME))
  smooth = progress * progress * (3.0 - 2.0 * progress)
  return 0.60 + (initial_size - 0.60) * (1.0 - smooth)


def _damage_popup_opacity(age: float) -> float:
  """Fade out only after the number reaches its final size."""
  remaining = (DAMAGE_POPUP_DURATION - age) / (DAMAGE_POPUP_DURATION - _DAMAGE_POPUP_SETTLE_TIME)
  opacity = min(1.0, max(0.0, remaining))
  return opacity * opacity * (3.0 - 2.0 * opacity)


@lru_cache(maxsize=4)
def _damage_number_font(pygame_mod):
  """Give damage numbers their own expressive serif, separate from Japanese UI text."""
  for name in ("georgia", "cambria", "liberationserif", "dejavuserif"):
    path = pygame_mod.font.match_font(name, bold=True, italic=True)
    if path:
      return pygame_mod.font.Font(path, 48)
  font = pygame_mod.font.Font(None, 48)
  font.set_bold(True)
  font.set_italic(True)
  return font


def doubles_player_label(player) -> str:
  return (
      f"{player.control_id}P"
      if player.control_id
      else f"CPU{1 if player.pid in (1, 2) else 2}"
  )


def draw_health_bar(screen, player, x, y, width, height, pygame_mod=None):
  if pygame_mod is None:
    import pygame as pygame_mod
  hp = max(0.0, min(player.max_hp, player.hp))
  total = min(player.max_hp, hp + player.shield_amount)
  ceiling = player.max_hp_ceiling
  hp_width = round(width * hp / ceiling)
  total_width = round(width * total / ceiling)
  cap_width = round(width * player.max_hp / ceiling)
  pygame_mod.draw.rect(screen, DARK_GRAY, (x, y, width, height))
  if cap_width < width:
    pygame_mod.draw.rect(
        screen, (155, 35, 48), (x + cap_width, y, width - cap_width, height)
    )
  pygame_mod.draw.rect(
      screen, (30, 215, 105) if hp / ceiling > 0.3 else (240, 55, 65), (x, y, hp_width, height)
  )
  if hp_width > 0:
    pygame_mod.draw.rect(screen, (185, 245, 215) if hp / ceiling > 0.3 else (255, 175, 175),
                         (x, y, hp_width, 2))
    pygame_mod.draw.rect(screen, (20, 85, 75) if hp / ceiling > 0.3 else (95, 30, 42),
                         (x, y + height - 3, hp_width, 3))
  if total_width > hp_width:
    pygame_mod.draw.rect(
        screen, (50, 200, 245), (x + hp_width, y, total_width - hp_width, height)
    )
  return total


def draw_damage_popups(
    screen, ball, font, geom=DEFAULT_GEOMETRY, pygame_mod=None, wind_popups=(), haste_popups=(),
    skill_popups=()
) -> None:
  if pygame_mod is None:
    import pygame as pygame_mod
  if not ball.damage_popups:
    return
  number_font = _damage_number_font(pygame_mod)
  for index, (popup_x, popup_y, damage, age) in enumerate(ball.damage_popups):
    progress = min(1.0, max(0.0, age / DAMAGE_POPUP_DURATION))
    opacity = _damage_popup_opacity(age)
    size, color = damage_popup_style(damage)
    wind = index < len(wind_popups) and wind_popups[index]
    haste = index < len(haste_popups) and haste_popups[index]
    skills = skill_popups[index] if index < len(skill_popups) else ()
    if haste:
      color = (35, 12, 60)
      wind = False
    elif wind:
      color = (125, 255, 170)
    elif 'booom' in skills or 'power' in skills:
      color = (255, 145, 65)
    elif 'drinker' in skills:
      color = (255, 215, 130)
    size = _damage_popup_scale(size, age)
    label = str(int(damage)) if float(damage).is_integer() else f"{damage:.1f}"
    text = number_font.render(label, True, color)
    shadow = number_font.render(label, True, (18, 12, 30))
    dimensions = (
        max(1, round(text.get_width() * size)),
        max(1, round(text.get_height() * size)),
    )
    text = pygame_mod.transform.smoothscale(text, dimensions)
    shadow = pygame_mod.transform.smoothscale(shadow, dimensions)
    padding = 32
    layer = pygame_mod.Surface(
        (dimensions[0] + padding * 2, dimensions[1] + padding * 2),
        pygame_mod.SRCALPHA,
    )
    center = (layer.get_width() // 2, layer.get_height() // 2)
    # Blur the glyphs themselves so light spills from their strokes instead of
    # sitting behind them as a separate, flat ellipse.
    glow_color = ((165, 85, 245) if haste else
                  (125, 210, 255) if damage < 35 and not wind else color)
    glow_text = number_font.render(label, True, glow_color)
    glow_text = pygame_mod.transform.smoothscale(glow_text, dimensions)
    glow_source = pygame_mod.Surface(layer.get_size(), pygame_mod.SRCALPHA)
    glow_source.blit(glow_text, (padding, padding))
    glow = pygame_mod.transform.smoothscale(
        glow_source, (max(1, layer.get_width() // 5), max(1, layer.get_height() // 5))
    )
    glow = pygame_mod.transform.smoothscale(glow, layer.get_size())
    strength = min(1.0, max(0.0, damage) / 100.0)
    flash = max(0.0, 1.0 - progress / 0.22)
    glow.set_alpha(round(110 + 55 * strength + 70 * flash))
    layer.blit(glow, (0, 0))
    # A brief bright rim follows the glyph, then subsides into the softer glow.
    if flash > 0:
      rim = glow_text.copy()
      rim.set_alpha(round(95 * flash))
      for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
        layer.blit(rim, (padding + dx, padding + dy))
    # Small fragments drift upward as the light dissipates; their positions are
    # deterministic so snapshots render identically without simulation state.
    for index, direction in enumerate((-1, 1)):
      drift = progress * (9 + index * 5)
      px = round(center[0] + direction * (dimensions[0] / 2 + 8 + drift * 0.45))
      py = round(center[1] + (5 if index == 0 else -5) - drift)
      length = round(4 + strength * 4)
      pygame_mod.draw.line(layer, (*color, round(155 * (1 - progress))),
                           (px - direction * length, py + length), (px, py), 1)
      pygame_mod.draw.circle(layer, (*color, round(190 * (1 - progress))), (px, py), 1)
    if wind:
      for direction in (-1, 1):
        points = []
        for step in range(9):
          angle = direction * (step * 0.22 + progress * 2.5)
          radius = dimensions[1] * (0.42 + step * 0.035)
          points.append((round(center[0] + direction * dimensions[0] * 0.48 + radius * math.cos(angle)),
                         round(center[1] + radius * math.sin(angle) * 0.65)))
        pygame_mod.draw.lines(layer, (*color, round(160 * (1 - progress))), False, points, 1)
    if haste:
      for direction in (-1, 1):
        x = center[0] + direction * (dimensions[0] // 2 + 15)
        y = center[1] + direction * 5 - round(progress * 8)
        height = 11 + round(4 * strength)
        fissure = [(x, y - height), (x + 3, y - 3), (x + 1, y + 1),
                   (x, y + height), (x - 3, y + 3), (x - 1, y - 2)]
        pygame_mod.draw.polygon(layer, (18, 8, 35, round(210 * (1 - progress))), fissure)
        pygame_mod.draw.lines(layer, (185, 120, 255, round(180 * (1 - progress))),
                              True, fissure, 1)
    # Accents stay outside the glyphs so combined skills remain readable.
    if 'power' in skills or 'booom' in skills:
      for direction in (-1, 1):
        x = center[0] + direction * (dimensions[0] // 2 + 12)
        y = center[1] + 5 - round(progress * 12)
        flame = [(x - 5, y + 7), (x - 3, y - 4), (x + direction * 3, y - 13),
                 (x + 5, y + 4), (x, y + 9)]
        pygame_mod.draw.polygon(layer, (255, 95, 30, round(190 * (1 - progress))), flame)
        pygame_mod.draw.line(layer, (255, 225, 130, round(200 * (1 - progress))),
                             (x, y + 5), (x + direction * 2, y - 5), 2)
    if 'booom' in skills:
      for direction in (-1, 1):
        x = center[0] + direction * (dimensions[0] // 2 + 22)
        y = center[1] - 12 - round(progress * 8)
        pygame_mod.draw.line(layer, (255, 225, 120, round(210 * (1 - progress))),
                             (x - 3, y - 3), (x + 3, y + 3), 2)
        pygame_mod.draw.line(layer, (255, 170, 65, round(210 * (1 - progress))),
                             (x - 3, y + 3), (x + 3, y - 3), 2)
    if 'drinker' in skills:
      for bubble in range(3):
        x = center[0] + dimensions[0] // 2 + 9 + bubble * 6
        y = center[1] + 12 - round(progress * 18) - bubble * 6
        pygame_mod.draw.circle(layer, (255, 215, 135, round(170 * (1 - progress))),
                               (x, y), 2 + bubble % 2, 1)
    if 'smash' in skills:
      for direction in (-1, 1):
        x = center[0] + direction * (dimensions[0] // 2 + 7)
        y = center[1] - 12
        pygame_mod.draw.line(layer, (210, 155, 255, round(190 * (1 - progress))),
                             (x, y), (x + direction * 11, y - 9), 2)
    for dx, dy in (
        (-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0),
        (-1, 1), (0, 1), (1, 1),
    ):
      layer.blit(shadow, (padding + dx, padding + dy))
    if haste:
      edge = number_font.render(label, True, (185, 120, 255))
      edge = pygame_mod.transform.smoothscale(edge, dimensions)
      for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2),
                     (-1, -1), (1, -1), (-1, 1), (1, 1)):
        layer.blit(edge, (padding + dx, padding + dy))
    layer.blit(text, (padding, padding))
    layer.set_alpha(round(255 * opacity))
    center_x = max(
        layer.get_width() // 2 + 5,
        min(geom.width - layer.get_width() // 2 - 5, popup_x),
    )
    center_y = max(
        geom.field_top + layer.get_height() // 2,
        popup_y - 20 - 55 * progress,
    )
    screen.blit(layer, layer.get_rect(center=(round(center_x), round(center_y))))


def draw_doubles_stamina(pygame_mod, screen, player, geom) -> None:
  if player.stamina >= player.max_stamina:
    return
  width, height = 6, 38
  x = max(0, min(geom.width - width, round(player.x + player.radius + 5)))
  y = max(geom.field_top + 2, round(player.y - player.radius - 5))
  rect = pygame_mod.Rect(x, y, width, height)
  pygame_mod.draw.rect(screen, BLACK, rect, border_radius=2)
  fill = max(0, min(height - 2, round((height - 2) * player.stamina / player.max_stamina)))
  pygame_mod.draw.rect(
      screen,
      RED if player.is_broken else CYAN,
      (x + 1, y + height - 1 - fill, width - 2, fill),
  )
  border = (150, 235, 255) if player.giant_timer > 0 or player.speed_timer > 0 else WHITE
  pygame_mod.draw.rect(screen, border, rect, 1, border_radius=2)


def smash_charge_progress(sp: float, stock_limit: int) -> float:
  """Show progress toward the next stock, or full at the stock limit."""
  if sp >= MAX_SP * stock_limit:
    return 1.0
  return (max(0.0, sp) % MAX_SP) / MAX_SP


def _draw_readable_gauge_text(screen, font, label, position):
  """Keep white labels legible over both filled and empty parts of a gauge."""
  shadow = font.render(label, True, (8, 12, 20))
  x, y = position
  for dx, dy in ((1, 0), (0, 1), (1, 1)):
    screen.blit(shadow, (x + dx, y + dy))
  screen.blit(font.render(label, True, WHITE), position)


def draw_doubles_sp_gauge(pygame_mod, screen, player, x, font) -> None:
  width, y = 122, 47
  rect = pygame_mod.Rect(x, y, width, 17)
  pygame_mod.draw.rect(screen, DARK_GRAY, rect, border_radius=3)
  if player.sp >= MAX_SP:
    pygame_mod.draw.rect(screen, (78, 45, 110), (x + 1, y + 1, width - 2, 15),
                         border_radius=2)
  progress = smash_charge_progress(player.sp, MAX_SMASH_STOCK)
  pygame_mod.draw.rect(
      screen,
      (170, 65, 245),
      (x + 1, y + 1, round((width - 2) * progress), 15),
      border_radius=2,
  )
  pygame_mod.draw.rect(screen, (185, 150, 225), rect, 1, border_radius=3)
  _draw_readable_gauge_text(screen, font, f"{doubles_player_label(player)} SP", (x + 5, y + 1))
  stocks = min(MAX_SMASH_STOCK, int(player.sp // MAX_SP))
  for index in range(stocks):
    center_x, center_y = x + width - 10 - index * 13, y + 8
    flash = (
        player.sp_flash_timer / SP_READY_FLASH_DURATION
        if index == stocks - 1
        else 0.0
    )
    if flash > 0:
      glow = pygame_mod.Surface((25, 25), pygame_mod.SRCALPHA)
      pygame_mod.draw.circle(glow, (205, 145, 255, int(100 * flash)), (12, 12), 10)
      screen.blit(glow, (center_x - 12, center_y - 12))
    outer, inner = 5, 2
    points = [
        (center_x, center_y - outer),
        (center_x + inner, center_y - inner),
        (center_x + outer, center_y),
        (center_x + inner, center_y + inner),
        (center_x, center_y + outer),
        (center_x - inner, center_y + inner),
        (center_x - outer, center_y),
        (center_x - inner, center_y - inner),
    ]
    color = (round(175 + 80 * flash), round(105 + 145 * flash), 255)
    pygame_mod.draw.polygon(screen, color, points)
    pygame_mod.draw.polygon(screen, (235, 215, 255), points, 1)


def gauge_effect_colors(player, healing, stamina_gain):
  """Select subtle gauge highlights from active or recently observed effects."""
  health = (110, 255, 190) if healing or player.heal_timer > 0 else (
      (120, 225, 255) if player.shield_amount > 0 else None
  )
  stamina = (150, 235, 255) if stamina_gain or player.giant_timer > 0 else (
      (100, 220, 255) if player.speed_timer > 0 else None
  )
  return health, stamina


def _draw_gauge_glint(pygame_mod, screen, rect, color, elapsed):
  """Sweep a translucent highlight inside the bar without covering its text."""
  x, y, width, height = rect
  layer = pygame_mod.Surface((width, height), pygame_mod.SRCALPHA)
  pygame_mod.draw.rect(layer, (*color, 35), (0, 0, width, height))
  sweep = round((elapsed * 85) % (width + 24)) - 12
  pygame_mod.draw.line(layer, (*color, 110), (sweep, height - 1),
                       (sweep + 12, 0), 3)
  pygame_mod.draw.rect(layer, (*color, 150), (0, 0, width, height), 1)
  screen.blit(layer, (x, y))


def _draw_alcohol_gauge(pygame_mod, screen, player, x, y, width, font):
  ratio = max(0.0, min(1.0, player.alcohol / DRINKER_ALCOHOL_MAX))
  rect = pygame_mod.Rect(x, y, width, 16)
  pygame_mod.draw.rect(screen, DARK_GRAY, rect)
  color = RED if player.alcohol > DRINKER_DAMAGE_THRESHOLD else (225, 170, 65)
  pygame_mod.draw.rect(screen, color, (x, y, round(width * ratio), 16))
  pygame_mod.draw.rect(screen, (225, 190, 120), rect, 1)
  threshold_x = x + round(width * DRINKER_DAMAGE_THRESHOLD / DRINKER_ALCOHOL_MAX)
  pygame_mod.draw.line(screen, WHITE, (threshold_x, y), (threshold_x, y + 15), 1)
  label = font.render(f"ALC {player.alcohol:.0f}", True, WHITE)
  screen.blit(label, (x + 3, y - 1))


def _draw_drinker_mugs(pygame_mod, screen, x, y, count):
  """Draw full and empty beer mugs above the alcohol gauge."""
  for index in range(DRINKER_MAX_BOTTLES):
    mug_x = x + index * 17
    filled = index < count
    pygame_mod.draw.rect(screen, (120, 85, 45), (mug_x + 10, y + 4, 4, 7), 1)
    pygame_mod.draw.rect(screen, (230, 165, 45) if filled else (55, 57, 62),
                         (mug_x, y + 3, 10, 11))
    pygame_mod.draw.rect(screen, (255, 240, 200) if filled else GRAY,
                         (mug_x, y + 3, 10, 11), 1)
    pygame_mod.draw.rect(screen, (255, 245, 220) if filled else GRAY,
                         (mug_x + 1, y, 8, 4))


def _draw_hud_frame(pygame_mod, screen, x, y, width, height, accent):
  """A dark, warm-edged frame inspired by polished natural materials."""
  rect = (x, y, width, height)
  pygame_mod.draw.rect(screen, (164, 186, 157), rect, border_radius=14)
  pygame_mod.draw.rect(screen, (42, 62, 52), (x + 3, y + 3, width - 6, height - 6), border_radius=11)
  pygame_mod.draw.rect(screen, (195, 212, 181), rect, 1, border_radius=14)
  pygame_mod.draw.arc(screen, accent, (x + 12, y + 3, width - 24, 12), 0.25, 2.89, 1)


def _draw_player_hud(pygame_mod, screen, p, base_x, align_right, app_state, assets) -> None:
  bar_w = SINGLE_HUD_BAR_WIDTH
  bx = base_x - bar_w if align_right else base_x
  accent = tuple(round(45 + component * 0.28) for component in gem_light_color(p))
  is_doubles_hud = (
      app_state.doubles_mode and app_state.online_client is None
      and len(app_state.extra_players) == 2
  )
  teammate = (app_state.extra_players[0] if p.side == 1 else app_state.extra_players[1]) if is_doubles_hud else None
  panel = pygame_mod.Rect(bx - 12, 10, bar_w + 24, 82)
  _draw_hud_frame(pygame_mod, screen, bx - 12, 10, bar_w + 24, 82, accent)
  if p.corrosion_flash > 0:
    pygame_mod.draw.rect(
        screen, (255, 65, 75), panel.inflate(6, 6), 3, border_radius=10
    )
    alert = assets.font_m.render("CORROSION!", True, (255, 105, 115))
    screen.blit(alert, alert.get_rect(center=(bx + bar_w // 2, 105)))
  total_hp = draw_health_bar(screen, p, bx, 18, bar_w, 22, pygame_mod=pygame_mod)
  if getattr(app_state, '_gauge_effect_ball', None) is not app_state.ball:
    app_state._gauge_effect_ball = app_state.ball
    app_state._gauge_effects = {}
  effects = app_state._gauge_effects
  previous = effects.get(p.pid)
  now = app_state.match_elapsed
  heal_until = previous[2] if previous else 0.0
  stamina_until = previous[3] if previous else 0.0
  if previous and p.hp > previous[0] + 0.01:
    heal_until = now + 0.5
  if previous and p.stamina > previous[1] + 3.0:
    stamina_until = now + 0.5
  effects[p.pid] = (p.hp, p.stamina, heal_until, stamina_until)
  hp_effect, stamina_effect = gauge_effect_colors(p, now < heal_until, now < stamina_until)
  if hp_effect:
    _draw_gauge_glint(pygame_mod, screen, (bx, 18, bar_w, 22), hp_effect, now)
  label = (
      ("LEFT TEAM" if p.side == 1 else "RIGHT TEAM")
      if is_doubles_hud
      else f"CPU Lv{p.cpu_level}" if p.is_cpu else f"{getattr(p, 'control_id', None) or p.pid}P"
  )
  stat = f"{label} HP: {math.ceil(total_hp)}/{math.ceil(p.max_hp)}"
  if p.shield_amount > 0:
    stat += f" (+{math.ceil(p.shield_amount)})"
  if not is_doubles_hud:
    stat += f"  ATK: {p.current_atk}"
  _draw_readable_gauge_text(screen, assets.font_s, stat, (bx, 19))

  if is_doubles_hud:
    draw_doubles_sp_gauge(pygame_mod, screen, p, bx, assets.font_s)
    draw_doubles_sp_gauge(pygame_mod, screen, teammate, bx + 138, assets.font_s)
    speed_text = f"{doubles_player_label(p)} {p.current_speed:.0f}  {doubles_player_label(teammate)} {teammate.current_speed:.0f}"
    speed = assets.font_s.render(f"SPD: {speed_text}", True, WHITE)
    screen.blit(speed, (bx, 72))
    return

  st_ratio = max(0.0, min(1.0, p.stamina / p.max_stamina))
  pygame_mod.draw.rect(screen, DARK_GRAY, (bx, 46, bar_w, 16))
  pygame_mod.draw.rect(
      screen,
      (245, 195, 45) if p.is_broken else (30, 205, 230),
      (bx, 46, int(bar_w * st_ratio), 16),
  )
  if st_ratio > 0:
    pygame_mod.draw.rect(screen, (220, 245, 255), (bx, 46, int(bar_w * st_ratio), 2))
    pygame_mod.draw.rect(screen, (20, 70, 90), (bx, 59, int(bar_w * st_ratio), 3))
  if stamina_effect:
    _draw_gauge_glint(pygame_mod, screen, (bx, 46, bar_w, 16), stamina_effect, now)
  _draw_readable_gauge_text(screen, assets.font_s,
                            f"ST: {int(p.stamina)}/{int(p.max_stamina)}", (bx, 45))

  stock_limit = (
      app_state.online_stock_limit
      if app_state.online_client is not None
      else MAX_SMASH_STOCK
  )
  status_str = (
      f"SP: {int(p.sp % MAX_SP) if p.sp < MAX_SP * stock_limit else int(MAX_SP)}/{int(MAX_SP)}"
  )
  if not p.fixed_team:
    status_str += f"  Deck: {len(p.deck)}"
  elif p.fixed_team[2] == "Poisoner":
    status_str += ("  POISON x2" if p.poison_main_timer>0 else
                   "  POISON READY" if p.poison_passive_cd<=0 else f"  POISON {p.poison_passive_cd:.0f}s")
  elif p.fixed_team[2] == "Grim Reaper":
    status_str += f"  BLOOD LV {blood_level(p)}"
  info_txt = assets.font_s.render(
      status_str, True, YELLOW if p.sp >= MAX_SP else WHITE
  )
  screen.blit(info_txt, (bx, 70))
  speed = assets.font_s.render(f"SPD: {p.current_speed:.0f}", True, WHITE)
  screen.blit(speed, speed.get_rect(topright=(bx + bar_w, 70)))


def _draw_smash_card(pygame_mod, screen, x, y, width, height, ready, flash, elapsed):
  """Draw the smash palette and a compact, animated energy core."""
  pygame_mod.draw.rect(screen, (65, 8, 105) if ready else (36, 6, 78),
                       (x, y, width, height), border_radius=8)
  pygame_mod.draw.rect(screen, (110, 20, 175) if ready else (66, 18, 112),
                       (x + 3, y + 3, width - 6, height - 6),
                       border_radius=6)
  layer = pygame_mod.Surface((width, height), pygame_mod.SRCALPHA)
  center = (width - 22, height - 18)
  pulse = 0.5 + 0.5 * math.sin(elapsed * 4.5)
  if ready:
    for radius, alpha in ((24, 20), (19, 35), (15, 55)):
      pygame_mod.draw.circle(layer, (170, 50, 240, round(alpha * (0.8 + 0.2 * pulse))),
                             center, radius)
  for radius, color in ((12, (66, 12, 120)), (9, (100, 22, 150)),
                        (6, (145, 48, 180)), (3, (195, 110, 220))):
    pygame_mod.draw.circle(layer, (*color, 235 if ready else 150), center, radius)
  if ready:
    for orbit in range(2):
      tilt = -0.55 if orbit == 0 else 0.65
      start = elapsed * (1.1 if orbit == 0 else -0.85) + orbit * math.pi
      points = []
      for step in range(20):
        angle = start + step * 0.12
        dx, dy = 17 * math.cos(angle), 7 * math.sin(angle)
        points.append((round(center[0] + dx * math.cos(tilt) - dy * math.sin(tilt)),
                       round(center[1] + dx * math.sin(tilt) + dy * math.cos(tilt))))
      pygame_mod.draw.lines(layer, (195, 120, 255, 150), False, points, 2)
      pygame_mod.draw.lines(layer, (235, 200, 255, 200), False, points[5:15], 1)
  if flash > 0:
    flash = max(0.0, min(1.0, flash))
    pygame_mod.draw.rect(layer, (190, 95, 255, round(100 * flash)),
                         (0, 0, width, height), border_radius=8)
    pygame_mod.draw.circle(layer, (250, 215, 255, round(200 * flash)), center,
                           round(10 + 12 * (1 - flash)), 2)
  screen.blit(layer, (x, y))


def _is_booom_remote_ready(player, ball, slot_idx: int, skill: str | None, cooldown: float) -> bool:
  return (
      slot_idx == 2
      and skill == "Booom"
      and ball.booom_owner == player.pid
      and cooldown <= FIXED_COOLDOWNS[2] - BOOOM_REMOTE_DELAY
  )


def _haste_second_stage(player, slot_idx, skill, cooldown):
  return (skill == "Haste" and slot_idx == 2
          and getattr(player, "haste_rift", None) is not None and cooldown <= 0)


def _slot_motif(player, slot_idx, skill, cooldown):
  if skill == 'Shrine Maiden' and slot_idx == 2:
    return ('MikoPower', 'MikoGuard', 'MikoHeal')[player.miko_next]
  return "HasteSlash" if _haste_second_stage(player, slot_idx, skill, cooldown) else skill


def _slot_skill_label(
    player,
    slot_idx: int,
    skill: str | None,
    cooldown: float,
    remote_ready: bool,
    compact: bool = False,
    use_jp: bool = True,
) -> str:
  if skill == "Haste" and slot_idx == 2:
    return "Haste"
  if skill == "Booom" and slot_idx == 2:
    if remote_ready:
      return "BOOM!" if compact else "DETONATE!"
    return "Booom"
  if skill == "Drinker" and slot_idx == 2:
    return f"Drink {player.drinker_bottles}/{DRINKER_MAX_BOTTLES}"
  return character_display_name(skill) if skill else "-"


def _skill_display_state(player, ball, index, skill, cooldown, remote_ready=False,
                         stock_limit=MAX_SMASH_STOCK):
  """Describe the observable availability and charge without predicting inputs."""
  if not skill:
    return "EMPTY", 0.0
  if getattr(player, 'booom_flinch_timer', 0) > 0:
    return "STUN", 0.0
  if getattr(player, 'is_broken', False) and skill != 'speed':
    return "BREAK", 0.0
  if remote_ready:
    return "READY", 1.0
  if skill == 'Smash Ball':
    if getattr(ball, 'is_smashed', False):
      return "ACTIVE", smash_charge_progress(player.sp, stock_limit)
    if haste_blocks_smash(player, ball):
      return "SEALED", smash_charge_progress(player.sp, stock_limit)
    if player.sp < MAX_SP:
      return "CHARGE", max(0.0, min(1.0, player.sp / MAX_SP))
    return "READY", smash_charge_progress(player.sp, stock_limit)
  if getattr(player, 'fixed_team', None) and index < 2 and not player.has_basic_uses(index):
    return "OUT", 0.0
  if skill=="Poisoner" and index==2 and getattr(player,"poison_main_timer",0)>0:
    return f"ACTIVE {player.poison_main_timer:.1f}s", player.poison_main_timer/7
  if skill=="Poisoner" and index<2 and getattr(player,"poison_sub_timer",0)>0:
    return f"TOXIN {player.poison_sub_timer:.1f}s", player.poison_sub_timer/6
  if cooldown > 0:
    duration = FIXED_COOLDOWNS[index] if getattr(player, 'fixed_team', None) and index < 3 else SKILL_COOLDOWN
    if getattr(player, 'fixed_team', None) and index == 2 and skill == 'Shrine Maiden':
      duration = MIKO_MAIN_DURATION
    if getattr(player, 'fixed_team', None) and index == 2 and skill == 'Giant':
      duration = GIANT_MAIN_COOLDOWN
    if getattr(player,"fixed_team",None) and index==2 and skill=="Poisoner":
      duration=21.0
    if getattr(player, "fixed_team", None) and index == 2 and skill == "Speed":
      duration = SPEED_MAIN_COOLDOWN
    return f"{cooldown:.1f}s", max(0.0, min(1.0, 1 - cooldown / duration))
  if _haste_second_stage(player, index, skill, cooldown) and haste_second_stage_blocked(player, ball):
    return "SEALED", 0.0
  if getattr(player, 'fixed_team', None) and index == 2:
    if skill == 'Grim Reaper':
      remaining = getattr(player, 'grim_smashes_remaining', 0)
      if remaining > 0:
        completed = GRIM_COOLDOWN_SMASHES - remaining
        return f'SM {completed}/{GRIM_COOLDOWN_SMASHES}', completed / GRIM_COOLDOWN_SMASHES
      if getattr(player, 'grim_active', False):
        return 'ACTIVE', 1.0
      if getattr(ball, 'game_level', 0) < 1:
        return 'LV 1', 0.0
    if skill == 'Drinker' and getattr(player, 'drinker_bottles', 0) <= 0:
      return 'CHARGE', min(1.0, max(0.0, getattr(player, 'drinker_charge', 0) / DRINKER_BOTTLE_INTERVAL))
    if skill == 'Booom':
      if getattr(ball, 'booom_owner', None) is not None:
        return 'BUSY', 0.0
      if getattr(player, 'booom_stacks', 0) <= 0:
        return 'CHARGE', min(1.0, max(0.0, getattr(player, 'booom_charge', 0) / BOOOM_STACK_INTERVAL))
  return "READY", 1.0


@lru_cache(maxsize=192)
def _cached_label(font, label, color):
  return font.render(label, True, color)


def _draw_fitted_text(pygame_mod, screen, font, label, color, position, width):
  text = _cached_label(font, label, color)
  actual_width = text.get_width()
  if isinstance(actual_width, (int, float)) and actual_width > width:
    text = pygame_mod.transform.smoothscale(text, (width, text.get_height()))
  screen.blit(text, position)


@lru_cache(maxsize=4)
def _skill_title_font(pygame_mod, size=20):
  """Use a restrained serif for Latin skill names, with the existing font as fallback."""
  path = pygame_mod.font.match_font('georgia') or pygame_mod.font.match_font('cambria')
  return pygame_mod.font.Font(path, size) if path else None


def _draw_slot_cooldown_overlay(
    pygame_mod, screen, rect, cooldown: float, exhausted: bool, font, show_label=True
) -> None:
  overlay = pygame_mod.Surface((rect[2], rect[3]), pygame_mod.SRCALPHA)
  overlay.fill((0, 0, 0, 90))
  screen.blit(overlay, (rect[0], rect[1]))
  if not show_label:
    return
  cd_txt = font.render("OUT" if exhausted else f"{cooldown:.1f}s", True, WHITE)
  screen.blit(
      cd_txt,
      cd_txt.get_rect(center=(rect[0] + rect[2] // 2, rect[1] + rect[3] // 2)),
  )


def _skill_panel_color(color, charge):
  return tuple(round(component * (0.16 + 0.32 * charge)) for component in color)


def _skill_label_color(color):
  """Choose text contrast for the actual illuminated card color."""
  def linear(value):
    value /= 255
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
  luminance = sum(weight * linear(value) for weight, value in zip((0.2126, 0.7152, 0.0722), color))
  return BLACK if luminance > 0.18 else WHITE


@lru_cache(maxsize=32)
def _card_nebula(pygame_mod, width, height, color):
  """Reuse the aura's cloud field for saturated light inside dark glass."""
  size_x, size_y = 72, 56
  pixels = bytearray(size_x * size_y * 4)
  for y in range(size_y):
    ny = (y + 0.5) * 2 / size_y - 1
    for x in range(size_x):
      nx = (x + 0.5) * 2 / size_x - 1
      density = _nebula_density(nx, ny)
      light = math.exp(-(((nx - 0.45) / 0.48) ** 2 + ((ny - 0.38) / 0.55) ** 2))
      strength = min(1.0, 0.38 + 0.30 * density + 0.30 * light * (0.45 + density))
      offset = (y * size_x + x) * 4
      pixels[offset:offset + 4] = bytes((*[round(component * strength) for component in color], 255))
  texture = pygame_mod.image.frombuffer(bytes(pixels), (size_x, size_y), 'RGBA').copy()
  return pygame_mod.transform.smoothscale(texture, (width, height))


def _draw_skill_panel(pygame_mod, screen, x, y, width, height, color, radius, charge=1.0):
  """Show deep colored light and clouds beneath a thin glass frame."""
  charge = max(0.0, min(1.0, charge))
  background = _skill_panel_color(color, charge)
  glow = tuple(round(component * (0.25 + 0.45 * charge)) for component in color)
  highlight = tuple(min(255, round(20 + component * (0.22 + 0.30 * charge))) for component in color)
  pygame_mod.draw.rect(screen, background, (x, y, width, height), border_radius=radius)
  texture = _card_nebula(pygame_mod, width - 12, height - 12, tuple(color))
  texture.set_alpha(round(70 + 185 * charge))
  screen.blit(texture, (x + 6, y + 6))
  pygame_mod.draw.rect(screen, glow, (x + 3, y + 3, width - 6, height - 6), 1, border_radius=max(1, radius - 2))
  pygame_mod.draw.line(screen, highlight, (x + 13, y + 6), (x + width - 13, y + 6), 1)


def _draw_spirit_energy(pygame_mod, screen, x, y, width, height, color, elapsed, opacity=1.0):
  """Animate restrained colored light within the aura-like card material."""
  layer = pygame_mod.Surface((width, height), pygame_mod.SRCALPHA)
  glow = tuple(min(255, round(component * 0.86 + 12)) for component in color)
  seed = x * 0.037 + y * 0.021
  pulse = 0.5 + 0.5 * math.sin(elapsed * 1.2 + seed)
  pygame_mod.draw.ellipse(layer, (*glow, round(12 + 14 * pulse)),
                          (width // 2, height // 3, width // 2 - 7, height * 2 // 3 - 8))
  for index in range(7):
    phase = (elapsed * (0.08 + index * 0.009) + index * 0.19 + seed) % 1.0
    px = round(width * (0.56 + 0.29 * ((index * 0.618) % 1)) + 3 * math.sin(phase * 5 + index))
    py = round(height * (0.25 + 0.65 * phase))
    alpha = round((35 + 75 * (index % 3 == 0)) * math.sin(math.pi * phase))
    pygame_mod.draw.circle(layer, (*glow, alpha), (px, py), 1)
  if opacity < 1:
    layer.set_alpha(round(255 * opacity))
  screen.blit(layer, (x, y))


def _speed_symbol_point(angle):
  """Infinity curve shared by the Speed symbol and its flowing wind."""
  return 32 + 19 * math.sin(angle), 32 + 13 * math.sin(2 * angle)


@lru_cache(maxsize=32)
def _skill_motif(pygame_mod, skill):
  """Draw a translucent symbol in a shared coordinate space."""
  layer = pygame_mod.Surface((64, 64), pygame_mod.SRCALPHA)
  ink = (245, 250, 245, 185)
  soft = (245, 250, 245, 115)
  draw = pygame_mod.draw
  if skill in ('Power', 'power'):
    draw.lines(layer, ink, False, [(32, 5), (25, 19), (14, 31), (13, 42), (17, 51),
                                  (26, 57), (38, 57), (47, 50), (50, 41), (46, 28),
                                  (39, 20), (39, 32), (32, 26), (32, 5)], 6)
    draw.lines(layer, soft, False, [(31, 55), (24, 48), (25, 39), (33, 31), (40, 42), (39, 50), (34, 55)], 5)
  elif skill in ('Rainbless', 'heal'):
    draw.lines(layer, ink, False, [(32, 5), (25, 17), (17, 29), (15, 38), (18, 48),
                                  (24, 54), (32, 57), (40, 54), (46, 48), (49, 38),
                                  (47, 29), (39, 17), (32, 5)], 6)
    for offset in (0, 9):
      points = [(18 + i, round(37 + offset + 3 * math.sin(i * 0.2))) for i in range(29)]
      draw.lines(layer, soft, False, points, 5)
  elif skill in ('Speed', 'speed'):
    for step in range(96):
      a = step * math.tau / 96
      x1, y1 = _speed_symbol_point(a)
      x2, y2 = _speed_symbol_point(a + math.tau / 96)
      central = max(0.0, 1 - abs(x1 - 32) / 19)
      alpha = round(70 + 115 * central ** 1.4)
      draw.line(layer, (245, 250, 245, alpha), (round(x1), round(y1)),
                (round(x2), round(y2)), 6)
  elif skill == 'Giant':
    # The expanded aura surrounding an unchanged core.
    draw.circle(layer, ink, (32, 32), 24, 5)
    draw.circle(layer, soft, (32, 32), 16, 4)
    draw.circle(layer, ink, (32, 32), 6, 4)
  elif skill == 'Haste':
    # Reproduce the narrow, uneven fissure used by the in-game rift.
    fissure = [(32, 3), (39, 22), (35, 35), (32, 61), (25, 40), (29, 24)]
    draw.polygon(layer, (18, 8, 35, 235), fissure)
    draw.lines(layer, ink, True, fissure, 5)
    draw.line(layer, soft, fissure[0], fissure[3], 1)
  elif skill == 'HasteSlash':
    # A curved blade like the expanding crescent in _draw_haste_effects.
    points = [(round(19 + 25 * (1 - ((y - 32) / 27) ** 2)), y)
              for y in range(5, 60, 2)]
    draw.lines(layer, ink, False, points, 9)
    draw.lines(layer, (18, 8, 35, 235), False, points, 4)
    draw.lines(layer, soft, False, [(x - 6, y) for x, y in points[3:-3]], 3)
  elif skill == 'Booom':
    draw.polygon(layer, ink, [(32, 5), (37, 22), (52, 14), (44, 29), (60, 34),
                              (43, 39), (50, 53), (36, 46), (31, 59), (27, 45),
                              (12, 53), (20, 38), (5, 32), (21, 28), (13, 14), (27, 22)], 6)
    draw.circle(layer, soft, (32, 32), 8, 5)
  elif skill == 'Drinker':
    draw.polygon(layer, (245, 180, 60, 90), [(23, 27), (41, 27), (40, 41), (37, 45), (27, 45), (24, 41)])
    draw.lines(layer, ink, False, [(19, 16), (21, 42), (26, 49), (39, 49), (44, 42), (45, 16)], 6)
    draw.lines(layer, ink, False, [(44, 22), (52, 22), (53, 35), (44, 38)], 6)
    draw.line(layer, soft, (22, 29), (42, 29), 5)
    for pos in ((25, 12), (32, 9), (39, 12)):
      draw.circle(layer, soft, pos, 4, 3)
  elif skill in ('MikoPower', 'MikoGuard', 'MikoHeal'):
    index = ('MikoPower', 'MikoGuard', 'MikoHeal').index(skill)
    color = (245, 245, 245)
    if not pygame_mod.font.get_init():
      pygame_mod.font.init()
    path = next((path for name in ('HGS行書体', 'HG行書体', 'uddigikyokashon', 'yumincho', 'msmincho', 'notoserifjp', 'meiryo')
                 if (path := pygame_mod.font.match_font(name))), None)
    font = pygame_mod.font.Font(path, 56)
    glyph = font.render(('力', '守', '癒')[index] if path else ('A', 'D', 'H')[index], True, color)
    bounds = glyph.get_bounding_rect()
    if bounds.width and bounds.height:
      glyph = glyph.subsurface(bounds).copy()
    ratio = min(48 / max(1, glyph.get_width()), 50 / max(1, glyph.get_height()))
    glyph = pygame_mod.transform.smoothscale(glyph, (max(1, round(glyph.get_width() * ratio)),
                                                       max(1, round(glyph.get_height() * ratio))))
    layer.blit(glyph, glyph.get_rect(center=(32, 32)))
  elif skill == 'Shrine Maiden':
    draw.circle(layer, soft, (32, 32), 23, 4)
    draw.polygon(layer, ink, [(32, 7), (37, 25), (55, 32), (37, 38),
                              (32, 57), (27, 38), (9, 32), (27, 25)], 4)
    draw.circle(layer, ink, (32, 32), 5, 2)
  elif skill == 'Poisoner':
    draw.polygon(layer,ink,[(25,9),(39,9),(39,25),(53,48),(49,55),(15,55),(11,48),(25,25)],3)
    draw.line(layer,soft,(18,42),(46,42),3)
    draw.circle(layer,ink,(26,47),3)
    draw.circle(layer,ink,(38,35),3)
    draw.line(layer,ink,(22,8),(42,8),4)
  elif skill == 'Grim Reaper':
    draw.lines(layer, ink, False, [(20, 57), (27, 43), (35, 28), (46, 12)], 5)
    draw.lines(layer, ink, False, [(17, 12), (28, 5), (42, 6), (53, 13), (58, 23), (46, 17), (34, 17), (24, 21)], 5)
  return layer


@lru_cache(maxsize=32)
def _motif_line_points(pygame_mod, skill):
  """Sample the symbol itself so every effect originates on a drawn stroke."""
  motif = _skill_motif(pygame_mod, skill)
  mask = pygame_mod.mask.from_surface(motif, 100)
  points = [(x, y) for y in range(2, 64, 4) for x in range(2, 64, 4)
            if mask.get_at((x, y)) and (skill not in ('Haste', 'HasteSlash')
                                        or max(motif.get_at((x, y))[:3]) > 100)]
  return tuple(points[::max(1, math.ceil(len(points) / 64))])


@lru_cache(maxsize=8)
def _motif_layers(pg, dim):
  return tuple(pg.Surface((dim, dim), pg.SRCALPHA) for _ in range(3))


def _draw_motif_emission(pygame_mod, screen, center, size, skill, color, elapsed,
                         intensity=1.0, stacks=None, main_effect=None, growth=0):
  """Emanate each skill's distinctive energy from its symbol's actual strokes."""
  grim_main = skill == 'Grim Reaper' and bool(main_effect)
  flame_scale = min(3.0, 1.0 + max(0, growth) * 0.12) if grim_main else 1.0
  margin = max(14, size // 2, math.ceil(size * (0.30 * flame_scale + 0.1))) if grim_main else max(14, size // 2)
  dim = size + 2 * margin
  haze, sparks, accents = _motif_layers(pygame_mod, dim)
  for layer in (haze, sparks, accents):
    layer.fill((0, 0, 0, 0))
  sparks.set_alpha(255)
  fire = skill in ('Power', 'power', 'MikoPower')
  water = skill in ('Rainbless', 'heal', 'MikoHeal')
  guard = skill == 'MikoGuard'
  wind = skill in ('Speed', 'speed')
  giant = skill == 'Giant'
  rift = skill == 'Haste'
  slash = skill == 'HasteSlash'
  blast = skill == 'Booom'
  beer = skill == 'Drinker'
  blessing = skill in ('MikoPower', 'MikoGuard', 'MikoHeal')
  leak_scale = 0.8 if blessing else 1.0
  blast_level = (max(0.0, min(1.0, (stacks - 1) / max(1, BOOOM_MAX_STACKS - 1)))
                 if blast and stacks is not None else 0.5)
  glow = ((245, 45, 15) if fire else (35, 150, 225) if water and skill == 'Rainbless' else (35, 210, 165) if water else
          (45, 215, 115) if wind else (255, 125, 25) if blast else
          (230, 155, 30) if beer else color)
  hot = ((255, 110, 30) if fire else (255, 155, 30) if blast else
         (85, 200, 255) if water and skill == 'Rainbless' else (75, 245, 190) if water else (95, 250, 155) if wind else
         (250, 195, 65) if beer else tuple(min(255, round(c * 0.9 + 20)) for c in color))
  if blessing:
    glow, hot = (230, 230, 230), (255, 255, 255)
  elif grim_main:
    glow, hot = (135, 12, 30), (240, 50, 55)
  for index, (sx, sy) in enumerate(_motif_line_points(pygame_mod, skill)):
    if skill == 'MikoHeal' and index % 3:
      continue
    px = margin + round(sx * size / 64)
    py = margin + round(sy * size / 64)
    phase = (elapsed * (1.15 if fire else 0.65 + 0.40 * blast_level if blast else 0.55)
             + index * 0.371) % 1.0
    wave = math.sin(elapsed * 3 + index * 1.7)
    base_glow = (0.65 + 0.35 * blast_level) if blast else 1.0
    haze_radius = max(2, round(size / 12 * leak_scale)) if blessing else max(3, size // 12)
    haze_alpha = 95 if grim_main else 75
    pygame_mod.draw.circle(haze, (*glow, round(haze_alpha * intensity * base_glow)), (px, py), haze_radius)
    if grim_main:
      # Dark tongues rise directly from the scythe's strokes.
      length = size * (0.10 + 0.20 * phase) * flame_scale
      tip = (round(px + wave * size * 0.07), round(py - length))
      width = max(2, round(size * 0.09 * (1 - phase * 0.35) * math.sqrt(flame_scale)))
      pygame_mod.draw.polygon(haze, (48, 3, 14, round(185 * intensity * (1 - phase * 0.4))),
                              [(px - width, py), (px - width // 2, round(py - length * 0.45)),
                               tip, (px + width, py)])
      pygame_mod.draw.line(sparks, (*hot, round(215 * intensity * (1 - phase))),
                           (px, py), tip, max(1, size // 26))
      if index % 7 == 0:
        pygame_mod.draw.circle(accents, (255, 65, 65, round(205 * intensity * (1 - phase))),
                               tip, max(1, size // 45))
    elif fire:
      length = size * (0.12 + 0.22 * phase) * leak_scale
      tip = (round(px + wave * size * 0.08 * leak_scale), round(py - length))
      pygame_mod.draw.line(haze, (*glow, round(120 * intensity * (1 - phase * 0.35))), (px, py), tip, max(3, size // 10))
      pygame_mod.draw.line(sparks, (*hot, round(150 * intensity * (1 - phase))), (px, py), tip, max(1, size // 32))
      if index % 7 == 0:
        tongue = max(2, round(size * 0.065 * (1 - phase * 0.5) * leak_scale))
        flame_color = glow if skill == 'MikoPower' else (255, 75, 20)
        ember_color = hot if skill == 'MikoPower' else (255, 155, 45)
        pygame_mod.draw.polygon(accents, (*flame_color, round(160 * intensity * (1 - phase * 0.4))),
                                [(px - tongue, py), tip, (px + tongue, py)])
        ember_y = round(py - length - phase * size * 0.12 * leak_scale)
        pygame_mod.draw.circle(sparks, (*ember_color, round(180 * intensity * (1 - phase))),
                               (tip[0], ember_y), max(1, size // 48))
    elif water:
      points = [(round(px + step * size * 0.025 * leak_scale),
                 round(py + math.sin(elapsed * 3 + index + step * 0.8) * size * 0.045 * leak_scale))
                for step in range(-3, 4)]
      pygame_mod.draw.lines(sparks, (*hot, round(150 * intensity)), False, points, max(1, size // 30))
      ring_radius = max(2, round(size / 20 * leak_scale)) if blessing else max(2, size // 20)
      pygame_mod.draw.circle(haze, (*glow, round(90 * intensity)), (round(px + wave * size * 0.09 * leak_scale), py), ring_radius, 1)
      if index % 10 == 0:
        cross_y = round(py - phase * size * 0.14 * leak_scale)
        arm = max(2, size // 20)
        cross = (*hot, round(150 * intensity * (1 - phase)))
        pygame_mod.draw.line(sparks, cross, (px - arm, cross_y), (px + arm, cross_y), 1)
        pygame_mod.draw.line(sparks, cross, (px, cross_y - arm), (px, cross_y + arm), 1)
      if index % 8 == 0:
        rise = round(phase * size * 0.20 * leak_scale)
        bubble_center = (round(px + wave * size * 0.06 * leak_scale), py - rise)
        pygame_mod.draw.circle(accents, (*hot, round(135 * intensity * (1 - phase))),
                               bubble_center, max(2, size // 20), 1)
    elif guard:
      length = size * (0.06 + 0.16 * phase) * leak_scale
      tip = (round(px + wave * size * 0.04 * leak_scale), round(py - length))
      pygame_mod.draw.line(haze, (*glow, round(110 * intensity * (1 - phase))), (px, py), tip, max(2, size // 12))
      pygame_mod.draw.line(sparks, (*hot, round(180 * intensity * (1 - phase))), (px, py), tip, max(1, size // 32))
      if index % 5 == 0:
        pygame_mod.draw.circle(accents, (*hot, round(200 * intensity * (1 - phase))), tip, max(1, size // 32))
    elif wind or giant or rift or slash:
      # Their coherent bands, rings or slashes are drawn below as whole shapes.
      continue
    else:
      dx, dy = sx - 32, sy - 32
      distance = max(1.0, math.hypot(dx, dy))
      length = size * ((0.07 + (0.11 + 0.18 * blast_level) * phase) if blast else
                       (0.07 + 0.14 * phase) if grim_main else (0.025 + 0.06 * phase))
      tip = (round(px + dx / distance * length), round(py + dy / distance * length))
      if blast and index % 3 == 0:
        pygame_mod.draw.circle(sparks, (*hot, round((105 + 80 * blast_level) * intensity * (1 - phase))),
                               tip, max(1, round(size * (0.025 + 0.025 * blast_level))))
        if index % 9 == 0:
          trail = (round(tip[0] - dx / distance * size * 0.08),
                   round(tip[1] - dy / distance * size * 0.08))
          pygame_mod.draw.line(accents, (*glow, round((110 + 90 * blast_level) * intensity * (1 - phase))),
                               trail, tip, max(1, size // 32))
      else:
        pygame_mod.draw.line(sparks, (*hot, round((95 + 90 * blast_level if blast else 150) * intensity * (1 - phase * 0.5))),
                             (px, py), tip, max(1, size // 36))
  origin_center = (margin + size / 2, margin + size / 2)
  if blast and stacks is not None and stacks > 0:
    for index in range(max(1, min(BOOOM_MAX_STACKS, stacks))):
      phase = (elapsed * (0.65 + 0.35 * blast_level) + index / BOOOM_MAX_STACKS) % 1.0
      radius = round(size * (0.28 + (0.10 + 0.25 * blast_level) * phase))
      pygame_mod.draw.circle(accents, (*glow, round((50 + 100 * blast_level) * intensity * (1 - phase))),
                             (round(origin_center[0]), round(origin_center[1])), radius, max(1, size // 32))
  if wind:
    # Follow the infinity stroke, with soft, fading Speed-like air.
    for strand in range(4):
      start = elapsed * (1.6 if strand % 2 == 0 else -1.25) + strand * math.tau / 4
      points = []
      for step in range(25):
        angle = start + step * 0.085
        sx, sy = _speed_symbol_point(angle)
        spread = math.sin(math.pi * step / 24) * (1 if strand % 2 == 0 else -1) * (2 + math.sin(elapsed * 2 + strand))
        points.append((round(margin + sx * size / 64),
                       round(margin + (sy + spread) * size / 64)))
      for step in range(len(points) - 1):
        fade = math.sin(math.pi * (step + 0.5) / (len(points) - 1))
        pygame_mod.draw.lines(haze, (45, 215, 115, round(165 * intensity * fade)),
                              False, points[step:step + 2], max(3, size // 9))
        pygame_mod.draw.lines(sparks, (95, 250, 155, round(245 * intensity * fade)),
                              False, points[step:step + 2], max(2, size // 24))
      # A bright moving head and a fine trailing wisp follow the same stroke.
      head_x, head_y = _speed_symbol_point(start)
      head = (round(margin + head_x * size / 64), round(margin + head_y * size / 64))
      pygame_mod.draw.circle(accents, (95, 250, 155, round(170 * intensity)),
                             head, max(1, size // 32))
  elif giant:
    # Repeating expanding rings echo the enlarged in-game aura.
    for index in range(3):
      phase = (elapsed * 0.65 + index / 3) % 1.0
      ring = round(size * (0.28 + 0.30 * phase))
      pygame_mod.draw.circle(sparks, (185, 115, 250, round(165 * intensity * (1 - phase))),
                             (round(origin_center[0]), round(origin_center[1])), ring, max(1, size // 30))
      pygame_mod.draw.circle(accents, (155, 100, 245, round(70 * intensity * (1 - phase))),
                             (round(origin_center[0]), round(origin_center[1])),
                             ring + max(2, size // 18), max(1, size // 24))
  elif rift:
    # A breathing vertical halo mirrors the in-game rift.
    pulse = 0.84 + 0.16 * math.sin(elapsed * 4)
    rect = pygame_mod.Rect(0, 0, max(2, round(size * 0.38 * pulse)), round(size * 0.78))
    rect.center = (round(origin_center[0]), round(origin_center[1]))
    pygame_mod.draw.ellipse(haze, (165, 85, 245, round(85 * intensity)), rect, max(2, size // 12))
    pygame_mod.draw.ellipse(sparks, (195, 115, 255, round(170 * intensity)), rect, max(1, size // 32))
    for index in range(4):
      phase = (elapsed * 0.48 + index / 4) % 1.0
      side = -1 if index % 2 else 1
      sx = round(origin_center[0] + side * size * (0.11 + 0.14 * phase))
      sy = round(origin_center[1] + size * (0.38 - 0.76 * phase))
      pygame_mod.draw.line(accents, (190, 100, 255, round(155 * intensity * (1 - phase))),
                           (sx, sy), (round(sx + side * size * 0.10), round(sy - size * 0.05)),
                           max(1, size // 36))
  elif slash:
    # The leak follows the same vertical curved cutting edge as the symbol.
    points = [(round(origin_center[0] + size * (0.19 - 0.39 * t * t)),
               round(origin_center[1] + size * 0.44 * t))
              for t in (-1 + step / 12 for step in range(25))]
    pygame_mod.draw.lines(haze, (155, 65, 255, round(110 * intensity)), False, points, max(3, size // 10))
    pygame_mod.draw.lines(sparks, (200, 125, 255, round(200 * intensity)), False, points, max(1, size // 30))
    for index in range(4):
      phase = (elapsed * 0.9 + index / 4) % 1.0
      t = -1 + 2 * phase
      px = round(origin_center[0] + size * (0.19 - 0.39 * t * t))
      py = round(origin_center[1] + size * 0.44 * t)
      pygame_mod.draw.line(accents, (195, 100, 255, round(160 * intensity * (1 - phase))),
                           (px, py), (round(px - size * 0.10), round(py + size * 0.025)),
                           max(1, size // 36))
  if beer:
    # Amber beer and a head of foam remain inside the mug while bubbles rise.
    for index in range(6):
      phase = (elapsed * (0.35 + index * 0.025) + index * 0.23) % 1.0
      px = margin + round(size * (0.40 + 0.20 * ((index * 0.618) % 1)))
      py = margin + round(size * (0.69 - 0.30 * phase))
      pygame_mod.draw.circle(sparks, (*hot, round(160 * intensity * math.sin(math.pi * phase))),
                             (px, py), max(1, size // 32), 1)
      if index % 2 == 0:
        pygame_mod.draw.circle(accents, (255, 195, 75, round(100 * intensity * math.sin(math.pi * phase))),
                               (px, py), max(2, size // 24), 1)
  origin = (center[0] - size // 2 - margin, center[1] - size // 2 - margin)
  if main_effect if main_effect is not None else intensity >= 1.0:
    # Main skills cast a wider, softer bloom from the actual animated strokes.
    divisor = 5 if blessing else 6
    reduced = pygame_mod.transform.smoothscale(haze, (max(1, dim // divisor), max(1, dim // divisor)))
    bloom = pygame_mod.transform.smoothscale(reduced, (dim, dim))
    screen.blit(bloom, origin)
  screen.blit(haze, origin)
  screen.blit(sparks, origin)
  screen.blit(accents, origin)
  if main_effect if main_effect is not None else intensity >= 1.0:
    sparks.set_alpha(round(150 * min(1.0, intensity)))
    screen.blit(sparks, origin)


def _draw_skill_motif(pygame_mod, screen, x, y, width, height, skill, color, elapsed, ready,
                      is_main=False, stacks=None, glow_opacity=None, scatter=True,
                      persistent_emission=False, growth=0):
  if not skill:
    return
  size = min(60, height - 8, width - 12)
  center = (x + width - size // 2 - 7, y + height - size // 2 - 6)
  pulse = 0.5 + 0.5 * math.sin(elapsed * (3.2 if skill in ('Power', 'power') else 1.4) + x * 0.025)
  opacity = float(ready) if glow_opacity is None else max(0.0, min(1.0, glow_opacity))
  if skill in ('MikoPower', 'MikoGuard', 'MikoHeal') and not ready:
    opacity = 0.0
  if persistent_emission:
    _draw_motif_emission(pygame_mod, screen, center, size, skill, color, elapsed,
                         1.0, stacks, is_main, growth)
  elif opacity > 0:
    _draw_motif_emission(pygame_mod, screen, center, size, skill, color, elapsed,
                         (1.0 if is_main else 0.55) * opacity, stacks, is_main)
    if not ready and scatter:
      draw_dissolving_energy(pygame_mod, screen, center, size, skill, color, 1 - opacity,
                             _motif_line_points(pygame_mod, skill), 1.0 if is_main else 0.6)
  symbol = pygame_mod.transform.smoothscale(_skill_motif(pygame_mod, skill), (size, size))
  symbol.set_alpha(round(90 + (105 + 45 * pulse) * opacity))
  screen.blit(symbol, (center[0] - size // 2, center[1] - size // 2))


def _booom_card_stacks(player, ball, slot_idx, skill):
  """Reflect the player's stored stacks or their currently attached bomb."""
  if skill != 'Booom' or slot_idx != 2 or not getattr(player, 'fixed_team', None):
    return None
  if ball is not None and getattr(ball, 'booom_owner', None) == player.pid:
    return getattr(ball, 'booom_stacks', 0)
  return getattr(player, 'booom_stacks', 0)


class CardGlowTracker:
  """Keep a short presentation-only afterglow as cards become unavailable."""

  def __init__(self):
    self.slots = {}
    self.players = {}

  def observe(self, player, elapsed):
    """Infer which sub was used before both shared cooldowns changed."""
    pid = getattr(player, 'pid', id(player))
    team = getattr(player, 'fixed_team', None)
    cooldowns = tuple(getattr(player, 'slot_cooldowns', ())[:2])
    uses = tuple(getattr(player, 'basic_uses', ())[:2])
    dash = getattr(player, 'dash_timer', 0)
    previous = self.players.get(pid)
    if previous and elapsed == previous['time']:
      return
    activated = None
    shared = False
    if (previous and elapsed >= previous['time'] and team and len(cooldowns) == 2
        and len(previous['cooldowns']) == 2 and len(uses) == 2 and len(previous['uses']) == 2):
      shared = any(new > old + 0.03 for new, old in zip(cooldowns, previous['cooldowns']))
      if shared:
        consumed = [i for i in range(2) if uses[i] < previous['uses'][i]]
        if len(consumed) == 1:
          activated = consumed[0]
        elif not consumed and dash > previous['dash'] + 0.03:
          activated = next((i for i, name in enumerate(team[:2]) if name == 'Speed'), None)
    self.players[pid] = {'time': elapsed, 'cooldowns': cooldowns, 'uses': uses,
                         'dash': dash, 'shared': shared, 'activated': activated}

  def opacity(self, player, index, skill, ready, elapsed, passive_unavailable=False):
    key = (getattr(player, 'pid', id(player)), index)
    previous = self.slots.get(key)
    if previous is None or previous['skill'] != skill or elapsed < previous['time']:
      previous = {'skill': skill, 'ready': ready, 'ended': None, 'time': elapsed,
                  'passive': False}
      self.slots[key] = previous
    elif previous['ready'] and not ready:
      previous['ended'] = elapsed
      event = self.players.get(key[0], {})
      previous['passive'] = bool(passive_unavailable or
                                 (index < 2 and event.get('shared') and event.get('activated') != index))
    if ready:
      previous['ended'] = None
      previous['passive'] = False
      result = 1.0
    elif previous['ended'] is None:
      result = 0.0
    else:
      age = elapsed - previous['ended']
      duration = {'Power': 0.9, 'Rainbless': 0.8, 'Speed': 1.4,
                  'Giant': 0.65, 'Haste': 0.35, 'Booom': 0.25,
                  'Drinker': 0.7}.get(skill, 0.5)
      result = visual_effect_fade(max(0.0, duration - age), skill)
      if previous['passive']:
        result = 0.25 + 0.75 * result
    previous['ready'], previous['time'] = ready, elapsed
    return result

  def scatters(self, player, index):
    key = (getattr(player, 'pid', id(player)), index)
    return not self.slots.get(key, {}).get('passive', False)


def _draw_slots(pygame_mod, screen, geom, p, start_x, labels, app_state, assets) -> None:
  card_w, card_h = SINGLE_CARD_WIDTH, SINGLE_CARD_HEIGHT
  gap = SINGLE_CARD_GAP
  y = geom.field_bottom + 22
  stock_limit = (
      app_state.online_stock_limit
      if app_state.online_client is not None
      else MAX_SMASH_STOCK
  )
  tracker = getattr(app_state, '_card_glow_tracker', None)
  if tracker:
    tracker.observe(p, app_state.match_elapsed)
  for position, i in enumerate((0, 1, 2, 3)):
    x = start_x + position * (card_w + gap)
    sk = p.slots[i]
    if i == 2 and sk == "Drinker":
      _draw_alcohol_gauge(pygame_mod, screen, p, x, y - 18, card_w, assets.font_s)
      _draw_drinker_mugs(pygame_mod, screen, x + 20, y - 35, p.drinker_bottles)
    cd = p.slot_cooldowns[i] if p.fixed_team and i < 3 else p.skill_cooldown
    remote_ready = bool(p.fixed_team) and _is_booom_remote_ready(
        p, app_state.ball, i, sk, cd
    )
    state, progress = _skill_display_state(p, app_state.ball, i, sk, cd, remote_ready, stock_limit)
    active_grim = i == 2 and sk == 'Grim Reaper' and getattr(p, 'grim_active', False)
    glowing = state == 'READY'
    glow = (tracker.opacity(p, i, sk, glowing, app_state.match_elapsed,
                            passive_unavailable=sk == 'Haste' and state == 'SEALED')
            if tracker else float(glowing))

    uses_image = bool(sk and assets.card_imgs.get(sk)) and sk != "Smash Ball"
    if sk == "Smash Ball":
      _draw_smash_card(pygame_mod, screen, x, y, card_w, card_h, p.sp >= MAX_SP and state != 'SEALED',
                       p.sp_flash_timer / SP_READY_FLASH_DURATION, app_state.match_elapsed)
    elif uses_image:
      screen.blit(assets.card_imgs[sk], (x, y))
    else:
      col = SKILL_COLORS.get(sk, GRAY)
      _draw_skill_panel(pygame_mod, screen, x, y, card_w, card_h, col, 13,
                        1.0 if glowing else 0.48 * progress)

    if sk and glow > 0:
      _draw_spirit_energy(pygame_mod, screen, x, y, card_w, card_h,
                          SKILL_COLORS.get(sk, GRAY), app_state.match_elapsed, glow)
    if sk and sk != 'Smash Ball' and not uses_image:
      _draw_skill_motif(pygame_mod, screen, x, y, card_w, card_h, _slot_motif(p, i, sk, cd),
                        SKILL_COLORS.get(sk, GRAY), app_state.match_elapsed, glowing,
                        bool(p.fixed_team and i == 2), _booom_card_stacks(p, app_state.ball, i, sk), glow,
                        tracker.scatters(p, i) if tracker else True,
                        persistent_emission=active_grim,
                        growth=blood_level(p) if active_grim else 0)

    if sk == "Smash Ball":
      dark_height = int(card_h * (1.0 - smash_charge_progress(p.sp, stock_limit)))
      if state == 'SEALED':
        dark_height = card_h
      if dark_height > 0:
        overlay = pygame_mod.Surface((card_w, dark_height), pygame_mod.SRCALPHA)
        overlay.fill((0, 0, 0, 125 if p.sp >= MAX_SP else 200))
        screen.blit(overlay, (x, y))
    col = SKILL_COLORS.get(sk, GRAY)
    border_color = ((210, 170, 255) if sk == "Smash Ball" else WHITE if uses_image
                    else tuple(round(80 + c * 0.48) for c in col)) if state == 'READY' else (66, 76, 94)
    pygame_mod.draw.rect(screen, border_color, (x, y, card_w, card_h), 2,
                         border_radius=8 if uses_image or sk == 'Smash Ball' else 13)
    cooling = cd > 0 and not remote_ready and sk != 'Smash Ball'
    label_color = ((175, 180, 190) if cooling else BLACK if uses_image else
                   _skill_label_color(_skill_panel_color(col, 1.0))
                   if state == 'READY' and sk != 'Smash Ball' else WHITE)
    skill_label = _slot_skill_label(p, i, sk, cd, remote_ready, compact=False, use_jp=getattr(assets, 'use_jp', False))
    title_font = ((_skill_title_font(pygame_mod) if getattr(pygame_mod, 'font', None) else None) or assets.font_m)
    _draw_fitted_text(pygame_mod, screen, title_font, skill_label, label_color,
                      (x + 10, y + 25), card_w - 20)

    if p.fixed_team and i < 3:
      role = assets.font_s.render(
          "MAIN" if i == 2 else f"SUB {p.basic_uses_label(i)}", True, label_color
      )
      screen.blit(role, (x + 10, y + 55))
    if sk == "Smash Ball":
      for stock in range(stock_limit):
        center = (x + 23 + stock * 27, y + 66)
        points = [
            (center[0], center[1] - 8),
            (center[0] + 8, center[1]),
            (center[0], center[1] + 8),
            (center[0] - 8, center[1]),
        ]
        pygame_mod.draw.polygon(
            screen, (195, 110, 220) if p.sp >= (stock + 1) * MAX_SP else GRAY, points
        )
        pygame_mod.draw.polygon(screen, WHITE, points, 1)

    if labels[i] and not p.is_cpu:
      _draw_control_label(pygame_mod, screen, assets.font_s, f"[{labels[i]}]", x + 6, y + 4, 45, label_color)
    exhausted = p.fixed_team and i < 2 and not p.has_basic_uses(i)
    if uses_image and ((cd > 0 and not remote_ready) or exhausted):
      _draw_slot_cooldown_overlay(
          pygame_mod, screen, (x, y, card_w, card_h), cd, exhausted, assets.font_m, False
      )
    if sk:
      status_color = ((195, 200, 210) if cooling else
                      label_color if state == 'READY' and sk != 'Smash Ball' else (210, 230, 220))
      _draw_fitted_text(pygame_mod, screen, assets.font_s, state, status_color,
                        (x + 57, y + 5), card_w - 62)


def _draw_doubles_slots(pygame_mod, screen, player, ball, x, y, key_labels_1p, key_labels_2p, assets,
                        elapsed=0.0, glow_tracker=None) -> None:
  if glow_tracker:
    glow_tracker.observe(player, elapsed)
  role = doubles_player_label(player)
  label = assets.font_s.render(role, True, WHITE)
  screen.blit(label, (x, y + 3))
  keys = key_labels_1p if player.control_id == 1 else key_labels_2p
  for position, index in enumerate((0, 1, 2)):
    skill = player.slots[index]
    cooldown = player.slot_cooldowns[index]
    remote_ready = _is_booom_remote_ready(player, ball, index, skill, cooldown)
    state, progress = _skill_display_state(player, ball, index, skill, cooldown, remote_ready)
    active_grim = index == 2 and skill == 'Grim Reaper' and getattr(player, 'grim_active', False)
    glowing = state == 'READY'
    glow = (glow_tracker.opacity(player, index, skill, glowing, elapsed,
                                 passive_unavailable=skill == 'Haste' and state == 'SEALED')
            if glow_tracker else float(glowing))
    rect = pygame_mod.Rect(x + 52 + position * 95, y, 90, 48)
    if index == 2 and skill == "Drinker":
      _draw_alcohol_gauge(pygame_mod, screen, player, rect.x, rect.y - 18, rect.width, assets.font_s)
      _draw_drinker_mugs(pygame_mod, screen, rect.x + 12, rect.y - 35, player.drinker_bottles)
    color = SKILL_COLORS.get(skill, GRAY)
    _draw_skill_panel(pygame_mod, screen, rect.x, rect.y, rect.width, rect.height, color, 8,
                      1.0 if glowing else 0.48 * progress)
    if skill and glow > 0:
      _draw_spirit_energy(pygame_mod, screen, rect.x, rect.y, rect.width, rect.height, color, elapsed, glow)
    if skill:
      _draw_skill_motif(pygame_mod, screen, rect.x, rect.y, rect.width, rect.height,
                        _slot_motif(player, index, skill, cooldown), color, elapsed,
                        glowing, index == 2, _booom_card_stacks(player, ball, index, skill), glow,
                        glow_tracker.scatters(player, index) if glow_tracker else True,
                        persistent_emission=active_grim,
                        growth=blood_level(player) if active_grim else 0)
    border = tuple(round(80 + c * 0.48) for c in color) if state == 'READY' else (66, 76, 94)
    pygame_mod.draw.rect(screen, border, rect, 1, border_radius=8)
    role_text = "MAIN" if index == 2 else f"SUB {player.basic_uses_label(index)}"
    cooling = cooldown > 0 and not remote_ready
    label_color = ((175, 180, 190) if cooling else
                   _skill_label_color(_skill_panel_color(color, 1.0)) if state == 'READY' else WHITE)
    if not player.control_id or not keys[index]:
      key = assets.font_s.render(role_text if state == 'READY' else state, True, label_color)
      screen.blit(key, (rect.x + 4, rect.y + 2))
    skill_label = _slot_skill_label(
        player, index, skill, cooldown, remote_ready, compact=True, use_jp=getattr(assets, 'use_jp', False)
    )
    title_font = ((_skill_title_font(pygame_mod, 16) if getattr(pygame_mod, 'font', None) else None) or assets.font_s)
    _draw_fitted_text(pygame_mod, screen, title_font, skill_label, label_color,
                      (rect.x + 4, rect.y + 24), rect.width - 8)
    if player.control_id and keys[index]:
      top_label = f"[{keys[index]}] {role_text if state == 'READY' else state}"
      _draw_control_label(pygame_mod, screen, assets.font_s, top_label, rect.x + 4, rect.y + 2, rect.width - 8, label_color)


def _draw_control_label(pygame_mod, screen, font, label, x, y, max_width, color):
  text = _cached_label(font, label, color)
  if text.get_width() > max_width:
    text = pygame_mod.transform.smoothscale(text, (max_width, text.get_height()))
  screen.blit(text, (x, y))


def _control_labels(pygame_mod, app_state, controllers, player_index):
  client = app_state.online_client
  player = (app_state.p1, app_state.p2)[player_index]
  if app_state.doubles_mode and client is None:
    player = next((p for p in (app_state.p1, app_state.p2, *app_state.extra_players)
                   if p.control_id == player_index + 1), player)
  if client is not None and client.pid != player_index + 1:
    return [""] * 4
  control_index = 0 if client is not None else player_index
  if client is None and not app_state.doubles_mode and getattr(player, "control_id", None):
    control_index = player.control_id - 1
  device = controllers.assignments[control_index] if controllers is not None else None
  is_controller = device is not None and device not in (KEYBOARD_DEVICE, KEY_MOUSE_DEVICE)
  if controllers is not None and not controllers.auto_assign and device is None:
    return [""] * 4
  if is_controller:
    config = app_state.key_config
    return [config.CONTROLLER_BUTTON_NAMES[index] for index in
            config.controller_skill_bindings.get(device, config.DEFAULT_CONTROLLER_BINDINGS)]
  if controllers is None or controllers.auto_assign:
    keys = app_state.key_config.keyboard_skill_keys if control_index == 0 else player.skill_keys
  else:
    keys = app_state.key_config.keyboard_skill_keys
  return [pygame_mod.key.name(key).upper() for key in keys]


def draw_hud(pygame_mod, screen, geom, app_state, assets, controllers=None) -> None:
  ball = getattr(app_state, 'ball', None)
  if not hasattr(app_state, '_card_glow_tracker') or getattr(app_state, '_card_glow_ball', None) is not ball:
    app_state._card_glow_ball = ball
    app_state._card_glow_tracker = CardGlowTracker()
  _draw_player_hud(
      pygame_mod, screen, app_state.p1, geom.field_left, False, app_state, assets
  )
  if not (getattr(app_state, "tutorial", None) is not None and app_state.tutorial.solo
          and app_state.state == "playing" and not app_state.tutorial.show_opponent_hp):
    _draw_player_hud(
        pygame_mod, screen, app_state.p2, geom.field_right, True, app_state, assets
    )

  online_client = app_state.online_client
  if app_state.state in ("playing", "paused", "gameover"):
    if app_state.frame_metrics is None:
      performance_label = "FPS --  ·  FT --  ·  P95 --  ·  MAX --"
    else:
      fm = app_state.frame_metrics
      performance_label = (
          f"FPS {fm['fps']:.1f}  ·  FT {fm['average_ms']:.1f}ms  ·  "
          f"P95 {fm['p95_ms']:.1f}ms  ·  MAX {fm['max_ms']:.1f}ms"
      )
    if online_client is not None:
      role_label = (
          f"YOU: {online_client.pid}P"
          if online_client.pid in (1, 2)
          else "SPECTATING"
      )
      jitter_ms = max(
          online_client.jitter_ms or 0.0, online_client.snapshot_jitter_ms
      )
      buffer_ms = (
          online_client.interpolation_delay_ticks * 1000.0 / SNAPSHOT_TICK_RATE
      )
      rtt_label = (
          "--" if online_client.rtt_ms is None else f"{online_client.rtt_ms:.0f}ms"
      )
      network_label = (
          f"{role_label}  ·  RTT {rtt_label}  ·  JIT {jitter_ms:.0f}ms"
          f"  ·  BUF {buffer_ms:.0f}ms"
      )
      status_panel = pygame_mod.Rect(geom.center_x - 260, 61, 520, 43)
      pygame_mod.draw.rect(screen, PANEL_BG, status_panel, border_radius=8)
      pygame_mod.draw.rect(screen, (76, 105, 125), status_panel, 1, border_radius=8)
      network_text = assets.font_s.render(network_label, True, CYAN)
      screen.blit(
          network_text,
          network_text.get_rect(center=(geom.center_x, status_panel.y + 11)),
      )
      performance_text = assets.font_s.render(performance_label, True, GREEN)
      screen.blit(
          performance_text,
          performance_text.get_rect(center=(geom.center_x, status_panel.y + 32)),
      )
    else:
      status_panel = pygame_mod.Rect(geom.center_x - 220, geom.height - 28, 440, 24)
      pygame_mod.draw.rect(screen, PANEL_BG, status_panel, border_radius=8)
      pygame_mod.draw.rect(screen, (76, 105, 125), status_panel, 1, border_radius=8)
      performance_text = assets.font_s.render(performance_label, True, GREEN)
      screen.blit(
          performance_text,
          performance_text.get_rect(center=(geom.center_x, status_panel.y + 12)),
      )

  if app_state.state in ("playing", "paused", "gameover", "replay"):
    elapsed_seconds = int(app_state.match_elapsed)
    ball_speed = math.hypot(app_state.ball.vx, app_state.ball.vy)
    speed_txt = assets.font_s.render(
        f"BALL SPD: {ball_speed:.0f}  LV: {app_state.ball.game_level}", True, WHITE
    )
    timer_txt = assets.font_m.render(f"{elapsed_seconds}s", True, WHITE)
    panel_width = max(176, speed_txt.get_width() + 24, timer_txt.get_width() + 24)
    timer_bg = pygame_mod.Rect(geom.center_x - panel_width // 2, 5, panel_width, 52)
    _draw_hud_frame(pygame_mod, screen, timer_bg.x, timer_bg.y, timer_bg.width,
                    timer_bg.height, (105, 160, 185))
    screen.blit(timer_txt, timer_txt.get_rect(center=(geom.center_x, 20)))
    screen.blit(speed_txt, speed_txt.get_rect(center=(geom.center_x, 43)))

  if app_state.state == "playing":
    if getattr(app_state, "tutorial", None) is not None:
      hint_str = "チュートリアル" if assets.use_jp else "TUTORIAL"
    elif online_client is not None and online_client.role == "spectator":
      opponents = [
          member.get("name", "")
          for member in online_client.roster
          if member.get("in_match")
      ]
      if len(opponents) == 2:
        matchup = " vs ".join(opponents)
        hint_str = (
            f"観戦中: {matchup} / [ESC] ルーム退出"
            if assets.use_jp
            else f"Watching: {matchup} / [ESC] Leave room"
        )
      else:
        hint_str = (
            "観戦中 / [ESC] ルーム退出"
            if assets.use_jp
            else "SPECTATING / [ESC] Leave room"
        )
    else:
      if online_client is None:
        help_key = pygame_mod.key.name(app_state.key_config.keyboard_help_key).upper()
        hint_str = (f"[{help_key}] 遊び方 / [TAB] Options" if assets.use_jp
                    else f"[{help_key}] Help / [TAB] Options")
      else:
        hint_str = "[TAB] ポーズ" if assets.use_jp else "[TAB] Pause"
    hint = assets.font_s.render(hint_str, True, (165, 180, 170))
    hint_y = geom.height - hint.get_height() if online_client is not None else 66
    screen.blit(hint, (geom.center_x - hint.get_width() // 2, hint_y))

  key_labels_1p = _control_labels(pygame_mod, app_state, controllers, 0)
  key_labels_2p = _control_labels(pygame_mod, app_state, controllers, 1)

  if (
      app_state.doubles_mode
      and online_client is None
      and len(app_state.extra_players) == 2
  ):
    has_drinker = any(
        p.fixed_team and p.fixed_team[2] == "Drinker"
        for p in (app_state.p1, app_state.p2, *app_state.extra_players)
    )
    first_y = geom.field_bottom - 4 if has_drinker else geom.field_bottom + 10
    second_y = geom.field_bottom + 80 if has_drinker else geom.field_bottom + 78
    _draw_doubles_slots(
        pygame_mod, screen, app_state.p1, app_state.ball, geom.field_left, first_y,
        key_labels_1p, key_labels_2p, assets, app_state.match_elapsed, app_state._card_glow_tracker
    )
    _draw_doubles_slots(
        pygame_mod, screen, app_state.extra_players[0], app_state.ball, geom.field_left,
        second_y, key_labels_1p, key_labels_2p, assets, app_state.match_elapsed, app_state._card_glow_tracker
    )
    _draw_doubles_slots(
        pygame_mod, screen, app_state.p2, app_state.ball, 665, first_y,
        key_labels_1p, key_labels_2p, assets, app_state.match_elapsed, app_state._card_glow_tracker
    )
    _draw_doubles_slots(
        pygame_mod, screen, app_state.extra_players[1], app_state.ball, 665,
        second_y, key_labels_1p, key_labels_2p, assets, app_state.match_elapsed, app_state._card_glow_tracker
    )
  else:
    _draw_slots(
        pygame_mod, screen, geom, app_state.p1, geom.field_left,
        key_labels_1p, app_state, assets
    )
    _draw_slots(
        pygame_mod, screen, geom, app_state.p2,
        geom.field_right - (SINGLE_CARD_WIDTH * 4 + SINGLE_CARD_GAP * 3), key_labels_2p, app_state, assets
    )
