"""HUD描画（HPバー・腐食警告・SP/スタミナ・スキルスロット・オンライン統計・ダメージポップアップ）。"""
import math

from smash_demo.client.input.controller import KEYBOARD_DEVICE, KEY_MOUSE_DEVICE
from smash_demo.client.net import SNAPSHOT_TICK_RATE
from smash_demo.client.presentation.theme import (
    BLACK,
    BLUE,
    CYAN,
    DARK_GRAY,
    GRAY,
    GREEN,
    PANEL_BG,
    RED,
    SKILL_COLORS,
    WHITE,
    YELLOW,
)
from smash_demo.shared.rules import (
    BOOOM_MAX_STACKS,
    BOOOM_REMOTE_DELAY,
    DAMAGE_POPUP_DURATION,
    DEFAULT_GEOMETRY,
    DRINKER_ALCOHOL_MAX,
    DRINKER_DAMAGE_THRESHOLD,
    DRINKER_MAX_BOTTLES,
    FIXED_COOLDOWNS,
    MAX_HP,
    MAX_SMASH_STOCK,
    MAX_SP,
    MAX_STAMINA,
    SP_READY_FLASH_DURATION,
)


def damage_popup_style(damage: float) -> tuple[float, tuple[int, int, int]]:
  """Return HUD-only size and color for a damage popup."""
  size = (0.78 + min(max(damage, 0.0), 150.0) / 150.0) * 0.5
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
  hp_width = round(width * hp / MAX_HP)
  total_width = round(width * total / MAX_HP)
  cap_width = round(width * player.max_hp / MAX_HP)
  pygame_mod.draw.rect(screen, DARK_GRAY, (x, y, width, height))
  if cap_width < width:
    pygame_mod.draw.rect(
        screen, (155, 35, 48), (x + cap_width, y, width - cap_width, height)
    )
  pygame_mod.draw.rect(
      screen, GREEN if hp / MAX_HP > 0.3 else RED, (x, y, hp_width, height)
  )
  if total_width > hp_width:
    pygame_mod.draw.rect(
        screen, CYAN, (x + hp_width, y, total_width - hp_width, height)
    )
  return total


def draw_damage_popups(
    screen, ball, font, geom=DEFAULT_GEOMETRY, pygame_mod=None
) -> None:
  if pygame_mod is None:
    import pygame as pygame_mod
  for x, y, damage, age in ball.damage_popups:
    progress = min(1.0, max(0.0, age / DAMAGE_POPUP_DURATION))
    opacity = min(1.0, (1.0 - progress) / 0.3)
    size, color = damage_popup_style(damage)
    size *= 1.0 + 0.25 * max(0.0, 1.0 - age / 0.14)
    label = str(int(damage)) if float(damage).is_integer() else f"{damage:.1f}"
    text = font.render(label, True, color)
    shadow = font.render(label, True, (40, 12, 36))
    dimensions = (
        max(1, round(text.get_width() * size)),
        max(1, round(text.get_height() * size)),
    )
    text = pygame_mod.transform.smoothscale(text, dimensions)
    shadow = pygame_mod.transform.smoothscale(shadow, dimensions)
    padding = 12
    layer = pygame_mod.Surface(
        (dimensions[0] + padding * 2, dimensions[1] + padding * 2),
        pygame_mod.SRCALPHA,
    )
    center = (layer.get_width() // 2, layer.get_height() // 2)
    if damage >= 60:
      for direction in (-1, 1):
        pygame_mod.draw.line(
            layer,
            (*color, 210),
            (center[0] + direction * (dimensions[0] // 2 + 3), center[1] - 6),
            (center[0] + direction * (dimensions[0] // 2 + 10), center[1] - 11),
            2,
        )
    for dx, dy in (
        (-2, -2), (0, -2), (2, -2), (-2, 0), (2, 0),
        (-2, 2), (0, 2), (2, 2),
    ):
      layer.blit(shadow, (padding + dx, padding + dy))
    layer.blit(text, (padding, padding))
    layer.set_alpha(round(255 * opacity))
    center_x = max(
        layer.get_width() // 2 + 5,
        min(geom.width - layer.get_width() // 2 - 5, x),
    )
    center_y = max(
        geom.field_top + layer.get_height() // 2,
        y - 20 - 55 * progress,
    )
    screen.blit(layer, layer.get_rect(center=(round(center_x), round(center_y))))


def draw_doubles_stamina(pygame_mod, screen, player, geom) -> None:
  if player.stamina >= MAX_STAMINA:
    return
  width, height = 6, 38
  x = max(0, min(geom.width - width, round(player.x + player.radius + 5)))
  y = max(geom.field_top + 2, round(player.y - player.radius - 5))
  rect = pygame_mod.Rect(x, y, width, height)
  pygame_mod.draw.rect(screen, BLACK, rect, border_radius=2)
  fill = max(0, min(height - 2, round((height - 2) * player.stamina / MAX_STAMINA)))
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
      (165, 105, 235),
      (x + 1, y + 1, round((width - 2) * progress), 15),
      border_radius=2,
  )
  pygame_mod.draw.rect(screen, (185, 150, 225), rect, 1, border_radius=3)
  text = font.render(f"{doubles_player_label(player)} SP", True, WHITE)
  screen.blit(text, (x + 5, y + 1))
  stocks = min(MAX_SMASH_STOCK, int(player.sp // MAX_SP))
  for index in range(stocks):
    center_x, center_y = x + 8 + index * 19, 76
    flash = (
        player.sp_flash_timer / SP_READY_FLASH_DURATION
        if index == stocks - 1
        else 0.0
    )
    if flash > 0:
      glow = pygame_mod.Surface((25, 25), pygame_mod.SRCALPHA)
      pygame_mod.draw.circle(glow, (205, 145, 255, int(100 * flash)), (12, 12), 10)
      screen.blit(glow, (center_x - 12, center_y - 12))
    outer, inner = 7, 2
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


def _draw_player_hud(pygame_mod, screen, p, base_x, align_right, app_state, assets) -> None:
  bar_w = 260
  bx = base_x - bar_w if align_right else base_x
  accent = BLUE if p.side == 1 else RED
  is_doubles_hud = (
      app_state.doubles_mode and app_state.online_client is None
      and len(app_state.extra_players) == 2
  )
  teammate = (app_state.extra_players[0] if p.side == 1 else app_state.extra_players[1]) if is_doubles_hud else None
  panel = pygame_mod.Rect(bx - 12, 10, bar_w + 24, 82)
  pygame_mod.draw.rect(screen, PANEL_BG, panel, border_radius=9)
  pygame_mod.draw.rect(screen, accent, panel, 1, border_radius=9)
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
      ("BLUE" if p.side == 1 else "RED")
      if is_doubles_hud
      else f"{p.pid}P(CPU)" if p.is_cpu else f"{p.pid}P"
  )
  stat = f"{label} HP: {math.ceil(total_hp)}/{math.ceil(p.max_hp)}"
  if p.shield_amount > 0:
    stat += f" (+{math.ceil(p.shield_amount)})"
  if not is_doubles_hud:
    stat += f"  ATK: {p.current_atk}"
  hp_txt = assets.font_s.render(stat, True, WHITE)
  screen.blit(hp_txt, (bx, 19))

  if is_doubles_hud:
    draw_doubles_sp_gauge(pygame_mod, screen, p, bx, assets.font_s)
    draw_doubles_sp_gauge(pygame_mod, screen, teammate, bx + 138, assets.font_s)
    speed_text = f"{doubles_player_label(p)} {p.current_speed:.0f}  {doubles_player_label(teammate)} {teammate.current_speed:.0f}"
    speed = assets.font_s.render(f"SPD: {speed_text}", True, WHITE)
    screen.blit(speed, (bx, 94))
    return

  st_ratio = p.stamina / MAX_STAMINA
  pygame_mod.draw.rect(screen, DARK_GRAY, (bx, 46, bar_w, 16))
  pygame_mod.draw.rect(
      screen,
      YELLOW if p.is_broken else CYAN,
      (bx, 46, int(bar_w * st_ratio), 16),
  )
  if stamina_effect:
    _draw_gauge_glint(pygame_mod, screen, (bx, 46, bar_w, 16), stamina_effect, now)
  st_txt = assets.font_s.render(
      f"ST: {int(p.stamina)}/{int(MAX_STAMINA)}", True, WHITE
  )
  screen.blit(st_txt, (bx, 45))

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
  info_txt = assets.font_s.render(
      status_str, True, YELLOW if p.sp >= MAX_SP else WHITE
  )
  screen.blit(info_txt, (bx, 70))
  speed = assets.font_s.render(f"SPD: {p.current_speed:.0f}", True, WHITE)
  screen.blit(speed, speed.get_rect(topright=(bx + bar_w, 70)))


def _draw_smash_card(pygame_mod, screen, x, y, width, height, ready, flash, elapsed):
  """Draw the smash palette and a compact, animated energy core."""
  pygame_mod.draw.rect(screen, (36, 6, 78), (x, y, width, height), border_radius=8)
  pygame_mod.draw.rect(screen, (66, 18, 112), (x + 3, y + 3, width - 6, height - 6),
                       border_radius=6)
  layer = pygame_mod.Surface((width, height), pygame_mod.SRCALPHA)
  center = (width - 25, 23)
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


def _slot_skill_label(
    player,
    slot_idx: int,
    skill: str | None,
    cooldown: float,
    remote_ready: bool,
    compact: bool = False,
) -> str:
  if skill == "Haste" and slot_idx == 2:
    return f"Haste {'2' if player.haste_rift is not None and cooldown <= 0 else '1'}"
  if skill == "Booom" and slot_idx == 2:
    if remote_ready:
      return "BOOM!" if compact else "DETONATE!"
    return f"Booom {player.booom_stacks}/{BOOOM_MAX_STACKS}"
  if skill == "Drinker" and slot_idx == 2:
    return f"Drink {player.drinker_bottles}/{DRINKER_MAX_BOTTLES}"
  return skill if skill else "-"


def _draw_slot_cooldown_overlay(
    pygame_mod, screen, rect, cooldown: float, exhausted: bool, font
) -> None:
  overlay = pygame_mod.Surface((rect[2], rect[3]), pygame_mod.SRCALPHA)
  overlay.fill((0, 0, 0, 170))
  screen.blit(overlay, (rect[0], rect[1]))
  cd_txt = font.render("OUT" if exhausted else f"{cooldown:.1f}s", True, WHITE)
  screen.blit(
      cd_txt,
      cd_txt.get_rect(center=(rect[0] + rect[2] // 2, rect[1] + rect[3] // 2)),
  )


def _draw_slots(pygame_mod, screen, geom, p, start_x, labels, app_state, assets) -> None:
  card_w, card_h = 110, 85
  gap = 12
  y = geom.field_bottom + 22
  stock_limit = (
      app_state.online_stock_limit
      if app_state.online_client is not None
      else MAX_SMASH_STOCK
  )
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

    if sk == "Smash Ball":
      _draw_smash_card(pygame_mod, screen, x, y, card_w, card_h, p.sp >= MAX_SP,
                       p.sp_flash_timer / SP_READY_FLASH_DURATION, app_state.match_elapsed)
    elif sk and assets.card_imgs.get(sk):
      screen.blit(assets.card_imgs[sk], (x, y))
    else:
      col = SKILL_COLORS.get(sk, GRAY)
      pygame_mod.draw.rect(screen, col, (x, y, card_w, card_h), border_radius=8)

    if sk == "Smash Ball":
      dark_height = int(card_h * (1.0 - smash_charge_progress(p.sp, stock_limit)))
      if dark_height > 0:
        overlay = pygame_mod.Surface((card_w, dark_height), pygame_mod.SRCALPHA)
        overlay.fill((0, 0, 0, 125 if p.sp >= MAX_SP else 200))
        screen.blit(overlay, (x, y))
    border_color = (195, 135, 235) if sk == "Smash Ball" else WHITE
    pygame_mod.draw.rect(screen, border_color, (x, y, card_w, card_h), 2, border_radius=8)
    label_color = WHITE if sk == "Smash Ball" else BLACK
    skill_label = _slot_skill_label(p, i, sk, cd, remote_ready, compact=False)
    n_txt = assets.font_s.render(skill_label, True, label_color)
    screen.blit(n_txt, (x + 8, y + 32))

    if p.fixed_team and i < 3:
      role = assets.font_s.render(
          "MAIN" if i == 2 else f"SUB {p.basic_uses_label(i)}", True, BLACK
      )
      screen.blit(role, (x + 8, y + 59))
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
      _draw_control_label(pygame_mod, screen, assets.font_s, f"[{labels[i]}]", x + 6, y + 4, card_w - 12, label_color)
    exhausted = p.fixed_team and i < 2 and not p.has_basic_uses(i)
    if (cd > 0 and sk != "Smash Ball" and not remote_ready) or exhausted:
      _draw_slot_cooldown_overlay(
          pygame_mod, screen, (x, y, card_w, card_h), cd, exhausted, assets.font_m
      )


def _draw_doubles_slots(pygame_mod, screen, player, ball, x, y, key_labels_1p, key_labels_2p, assets) -> None:
  role = doubles_player_label(player)
  label = assets.font_s.render(role, True, WHITE)
  screen.blit(label, (x, y + 3))
  keys = key_labels_1p if player.control_id == 1 else key_labels_2p
  for position, index in enumerate((0, 1, 2)):
    skill = player.slots[index]
    cooldown = player.slot_cooldowns[index]
    remote_ready = _is_booom_remote_ready(player, ball, index, skill, cooldown)
    rect = pygame_mod.Rect(x + 52 + position * 95, y, 90, 48)
    if index == 2 and skill == "Drinker":
      _draw_alcohol_gauge(pygame_mod, screen, player, rect.x, rect.y - 18, rect.width, assets.font_s)
      _draw_drinker_mugs(pygame_mod, screen, rect.x + 12, rect.y - 35, player.drinker_bottles)
    pygame_mod.draw.rect(
        screen, SKILL_COLORS.get(skill, GRAY), rect, border_radius=5
    )
    pygame_mod.draw.rect(screen, WHITE, rect, 2, border_radius=5)
    role_text = "MAIN" if index == 2 else f"SUB {player.basic_uses_label(index)}"
    if not player.control_id or not keys[index]:
      key = assets.font_s.render(role_text, True, BLACK)
      screen.blit(key, (rect.x + 4, rect.y + 2))
    skill_label = _slot_skill_label(
        player, index, skill, cooldown, remote_ready, compact=True
    )
    text = assets.font_s.render(skill_label, True, BLACK)
    screen.blit(text, (rect.x + 4, rect.y + 24))
    if player.control_id and keys[index]:
      _draw_control_label(pygame_mod, screen, assets.font_s, f"[{keys[index]}] {role_text}", rect.x + 4, rect.y + 2, rect.width - 8, BLACK)
    exhausted = index < 2 and not player.has_basic_uses(index)
    if (cooldown > 0 and not remote_ready) or exhausted:
      _draw_slot_cooldown_overlay(
          pygame_mod, screen, rect, cooldown, exhausted, assets.font_m
      )


def _draw_control_label(pygame_mod, screen, font, label, x, y, max_width, color):
  text = font.render(label, True, color)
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
  _draw_player_hud(
      pygame_mod, screen, app_state.p1, geom.field_left, False, app_state, assets
  )
  _draw_player_hud(
      pygame_mod, screen, app_state.p2, geom.field_right, True, app_state, assets
  )

  online_client = app_state.online_client
  if online_client is not None and app_state.state in ("playing", "paused", "gameover"):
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
    if app_state.frame_metrics is None:
      performance_label = "FPS --  ·  FT --  ·  P95 --  ·  MAX --"
    else:
      fm = app_state.frame_metrics
      performance_label = (
          f"FPS {fm['fps']:.1f}  ·  FT {fm['average_ms']:.1f}ms  ·  "
          f"P95 {fm['p95_ms']:.1f}ms  ·  MAX {fm['max_ms']:.1f}ms"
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

  if app_state.state in ("playing", "paused", "gameover"):
    elapsed_seconds = int(app_state.match_elapsed)
    ball_speed = math.hypot(app_state.ball.vx, app_state.ball.vy)
    speed_txt = assets.font_s.render(
        f"BALL SPD: {ball_speed:.0f}  LV: {app_state.ball.game_level}", True, WHITE
    )
    timer_txt = assets.font_m.render(f"{elapsed_seconds}s", True, WHITE)
    panel_width = max(176, speed_txt.get_width() + 24, timer_txt.get_width() + 24)
    timer_bg = pygame_mod.Rect(geom.center_x - panel_width // 2, 5, panel_width, 52)
    pygame_mod.draw.rect(screen, PANEL_BG, timer_bg, border_radius=9)
    pygame_mod.draw.rect(screen, CYAN, timer_bg, 2, border_radius=9)
    screen.blit(timer_txt, timer_txt.get_rect(center=(geom.center_x, 20)))
    screen.blit(speed_txt, speed_txt.get_rect(center=(geom.center_x, 43)))

  if app_state.state == "playing":
    if online_client is not None and online_client.role == "spectator":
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
      hint_str = (
          "[SPACE] ポーズ・遊び方 / [ESC] タイトル"
          if assets.use_jp
          else "[SPACE] Pause / [ESC] Title"
      )
    hint = assets.font_s.render(hint_str, True, GRAY)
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
        key_labels_1p, key_labels_2p, assets
    )
    _draw_doubles_slots(
        pygame_mod, screen, app_state.extra_players[0], app_state.ball, geom.field_left,
        second_y, key_labels_1p, key_labels_2p, assets
    )
    _draw_doubles_slots(
        pygame_mod, screen, app_state.p2, app_state.ball, 665, first_y,
        key_labels_1p, key_labels_2p, assets
    )
    _draw_doubles_slots(
        pygame_mod, screen, app_state.extra_players[1], app_state.ball, 665,
        second_y, key_labels_1p, key_labels_2p, assets
    )
  else:
    _draw_slots(
        pygame_mod, screen, geom, app_state.p1, geom.field_left,
        key_labels_1p, app_state, assets
    )
    _draw_slots(
        pygame_mod, screen, geom, app_state.p2,
        geom.field_right - (110 * 4 + 12 * 3), key_labels_2p, app_state, assets
    )
