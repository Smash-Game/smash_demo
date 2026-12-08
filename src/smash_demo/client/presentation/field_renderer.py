"""試合フィールド・城壁・プレイヤー・ボール・Haste/スキルエフェクトの描画処理。"""
import math

from smash_demo.client.prediction import reconciled_draw_position
from smash_demo.client.presentation.hud_renderer import (
    doubles_player_label,
    draw_doubles_stamina,
)
from smash_demo.client.presentation.theme import (
    BLACK,
    BLUE,
    CYAN,
    DARK_GRAY,
    GRAY,
    RED,
    SKILL_COLORS,
    WHITE,
    YELLOW,
)
from smash_demo.shared.rules import (
    BOOOM_BLAST_DURATION,
    BOOOM_MAX_STACKS,
    HASTE_SLASH_CURVE,
    HASTE_SLASH_HALF_HEIGHT,
    HASTE_SLASH_TIP_OFFSET,
    HASTE_WARP_TRAIL_DURATION,
)
from smash_demo.shared.simulation import haste_slash_size


def draw_power_ball_effect(pygame_mod, screen, ball, players, elapsed) -> None:
  if not any(player.power_timer > 0 for player in players):
    return
  margin = ball.radius + 35
  effect = pygame_mod.Surface((margin * 2 + 1, margin * 2 + 1), pygame_mod.SRCALPHA)
  for index in range(8):
    angle = elapsed * 2.5 + index * math.tau / 8
    radius = ball.radius + 7 + 3 * math.sin(elapsed * 7 + index)
    x = margin + math.cos(angle) * radius
    y = margin + math.sin(angle) * radius
    outer = (round(x + math.cos(angle) * 8), round(y + math.sin(angle) * 8))
    pygame_mod.draw.line(
        effect, (255, 105, 55, 190), (round(x), round(y)), outer, 3
    )
    pygame_mod.draw.circle(effect, (255, 215, 130, 210), (round(x), round(y)), 2)
  screen.blit(effect, (round(ball.x) - margin, round(ball.y) - margin))


def _draw_power_aura(pygame_mod, effect, player, margin: int, elapsed: float) -> None:
  for index in range(6):
    angle = elapsed * 2.8 + index * math.tau / 6
    radius = player.radius + 12 + 3 * math.sin(elapsed * 7 + index)
    x = margin + math.cos(angle) * radius
    y = margin + math.sin(angle) * radius
    tip = (round(x + math.cos(angle) * 8), round(y + math.sin(angle) * 8))
    pygame_mod.draw.line(
        effect, (255, 105, 65, 210), (round(x), round(y)), tip, 3
    )
    pygame_mod.draw.circle(effect, (255, 220, 150, 190), (round(x), round(y)), 2)


def _draw_rainbless_aura(pygame_mod, effect, _player, margin: int, elapsed: float) -> None:
  for index in range(7):
    phase = (elapsed * 0.65 + index / 7) % 1.0
    x = margin + 24 * math.sin(index * 2.4 + elapsed * 1.2)
    y = margin + 38 - phase * 76
    alpha = int(190 * math.sin(math.pi * phase))
    pygame_mod.draw.line(
        effect, (130, 245, 220, alpha), (round(x), round(y)), (round(x), round(y - 7)), 2
    )
    if index % 2 == 0:
      pygame_mod.draw.line(
          effect,
          (220, 255, 240, alpha),
          (round(x - 3), round(y - 3)),
          (round(x + 3), round(y - 3)),
          2,
      )


def _draw_speed_aura(pygame_mod, effect, player, margin: int, elapsed: float) -> None:
  length = math.hypot(player.vx, player.vy)
  dx, dy = (
      (player.vx / length, player.vy / length)
      if length > 1
      else ((1.0, 0.0) if player.pid == 1 else (-1.0, 0.0))
  )
  for index in range(4):
    offset = (index - 1.5) * 9
    distance = 30 + ((elapsed * 95 + index * 17) % 27)
    x = margin - dx * distance - dy * offset
    y = margin - dy * distance + dx * offset
    end = (round(x - dx * 16), round(y - dy * 16))
    pygame_mod.draw.line(
        effect, (130, 235, 255, 150), (round(x), round(y)), end, 2
    )


def _draw_giant_aura(pygame_mod, effect, player, margin: int, elapsed: float) -> None:
  radius = player.radius + 8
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


def draw_special_effect(pygame_mod, screen, player, elapsed) -> None:
  if not player.fixed_team:
    return
  entry = _SPECIAL_AURA_RENDERERS.get(player.fixed_team[2])
  if entry is None:
    return
  timer_attr, renderer = entry
  if getattr(player, timer_attr, 0) <= 0:
    return

  margin = player.radius + 45
  effect = pygame_mod.Surface((margin * 2 + 1, margin * 2 + 1), pygame_mod.SRCALPHA)
  renderer(pygame_mod, effect, player, margin, elapsed)
  screen.blit(effect, (round(player.x) - margin, round(player.y) - margin))


def _draw_haste_effects(pygame_mod, screen, geom, p) -> None:
  if p.haste_warp_trail is not None:
    x1, y1, x2, y2, remaining = p.haste_warp_trail
    opacity = max(0.0, min(1.0, remaining / HASTE_WARP_TRAIL_DURATION))
    effect = pygame_mod.Surface((geom.width, geom.height), pygame_mod.SRCALPHA)
    pygame_mod.draw.line(
        effect,
        (200, 140, 255, round(100 * opacity)),
        (round(x1), round(y1)),
        (round(x2), round(y2)),
        max(1, round(7 * p.scale)),
    )
    for index in range(6):
      fraction = index / 5
      center = (round(x1 + (x2 - x1) * fraction), round(y1 + (y2 - y1) * fraction))
      pygame_mod.draw.circle(
          effect,
          (215, 175, 255, round((55 + 65 * fraction) * opacity)),
          center,
          max(2, round(p.core_radius * (0.65 + 0.35 * fraction))),
      )
    screen.blit(effect, (0, 0))
  if p.haste_rift is not None:
    rift_x, rift_y = p.haste_rift
    rift_rect = pygame_mod.Rect(
        round(rift_x - 12 * p.scale),
        round(rift_y - 29 * p.scale),
        round(24 * p.scale),
        round(58 * p.scale),
    )
    pygame_mod.draw.ellipse(screen, (130, 65, 205), rift_rect, 3)
    pygame_mod.draw.line(
        screen, (225, 190, 255), rift_rect.midtop, rift_rect.midbottom, 2
    )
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
    pygame_mod.draw.polygon(screen, (180, 95, 245), outer_left + outer_right[::-1])
    pygame_mod.draw.polygon(screen, (245, 225, 255), inner_left + inner_right[::-1])


def _draw_ball(pygame_mod, screen, ball, players, match_elapsed: float) -> None:
  b_pos = (int(ball.x), int(ball.y))
  if ball.haste_strength() > 0:
    haste_color = YELLOW if ball.haste_boost >= 0.999 else SKILL_COLORS["Haste"]
    pygame_mod.draw.circle(screen, haste_color, b_pos, ball.radius + 9, 3)
  draw_power_ball_effect(pygame_mod, screen, ball, players, match_elapsed)
  if ball.curve_rate:
    direction = 1 if ball.curve_rate > 0 else -1
    intensity = min(1.0, abs(ball.curve_rate) / 0.9)
    phase = direction * ball.spin_elapsed * (4.0 + 5.0 * intensity)
    orbit = ball.radius + 12
    margin = orbit + 12
    effect = pygame_mod.Surface((margin * 2 + 1, margin * 2 + 1), pygame_mod.SRCALPHA)
    for streak in range(2):
      head_angle = phase + streak * math.pi
      for segment in range(10):
        start_angle = head_angle - direction * (10 - segment) * 0.12
        end_angle = head_angle - direction * (9 - segment) * 0.12
        start = (
            round(margin + orbit * math.cos(start_angle)),
            round(margin + orbit * math.sin(start_angle)),
        )
        end = (
            round(margin + orbit * math.cos(end_angle)),
            round(margin + orbit * math.sin(end_angle)),
        )
        alpha = int((35 + segment * 19) * (0.55 + 0.45 * intensity))
        pygame_mod.draw.line(
            effect,
            (150, 230, 255, alpha),
            start,
            end,
            2 + int(intensity > 0.55),
        )
      head = (
          margin + orbit * math.cos(head_angle),
          margin + orbit * math.sin(head_angle),
      )
      tangent = (-math.sin(head_angle) * direction, math.cos(head_angle) * direction)
      normal = (math.cos(head_angle), math.sin(head_angle))
      tip = (head[0] + tangent[0] * 5, head[1] + tangent[1] * 5)
      for side in (-1, 1):
        wing = (
            head[0] - tangent[0] * 3 + normal[0] * side * 4,
            head[1] - tangent[1] * 3 + normal[1] * side * 4,
        )
        pygame_mod.draw.line(effect, (225, 250, 255, 230), tip, wing, 2)
    screen.blit(effect, (b_pos[0] - margin, b_pos[1] - margin))
  if ball.is_smashed:
    if ball.smash_img:
      rect = ball.smash_img.get_rect(center=b_pos)
      screen.blit(ball.smash_img, rect)
    elif ball.img:
      rect = ball.img.get_rect(center=b_pos)
      screen.blit(ball.img, rect)
      pygame_mod.draw.circle(screen, RED, b_pos, ball.radius + 4, 3)
    else:
      pygame_mod.draw.circle(screen, YELLOW, b_pos, ball.radius)
      pygame_mod.draw.circle(screen, RED, b_pos, ball.radius + 4, 3)
  else:
    if ball.img:
      rect = ball.img.get_rect(center=b_pos)
      screen.blit(ball.img, rect)
    else:
      pygame_mod.draw.circle(screen, WHITE, b_pos, ball.radius)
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
    pygame_mod.draw.circle(
        effect, (255, 225, 130, round(210 * fade)), center,
        round(radius * (0.25 + 0.75 * progress)), max(1, round(4 * fade)),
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


def draw_field(pygame_mod, screen, geom, app_state, assets) -> None:
  screen.fill(BLACK)
  field_w = geom.field_right - geom.field_left
  field_h = geom.field_height
  pygame_mod.draw.rect(
      screen, DARK_GRAY, (geom.field_left, geom.field_top, field_w, field_h)
  )
  pygame_mod.draw.rect(
      screen, WHITE, (geom.field_left, geom.field_top, field_w, field_h), 2
  )
  for x in (geom.left_move_limit, geom.right_move_limit):
    pygame_mod.draw.line(
        screen, GRAY, (x, geom.field_top), (x, geom.field_bottom), 2
    )
  pygame_mod.draw.rect(
      screen, BLUE, (geom.field_left - 18, geom.field_top, 18, field_h)
  )
  pygame_mod.draw.rect(
      screen, RED, (geom.field_right, geom.field_top, 18, field_h)
  )

  players = (app_state.p1, app_state.p2, *app_state.extra_players)
  for p in players:
    _draw_haste_effects(pygame_mod, screen, geom, p)
    draw_x, draw_y = reconciled_draw_position(p, app_state.online_client)
    pos = (int(draw_x), int(draw_y))
    draw_special_effect(pygame_mod, screen, p, app_state.match_elapsed)
    if p.dash_timer > 0:
      trail = pygame_mod.Surface(
          (p.core_radius * 2 + 4, p.core_radius * 2 + 4), pygame_mod.SRCALPHA
      )
      for distance, alpha in ((32, 35), (20, 65), (9, 95)):
        trail.fill((0, 0, 0, 0))
        pygame_mod.draw.circle(
            trail,
            (*p.color, alpha),
            (p.core_radius + 2, p.core_radius + 2),
            p.core_radius,
        )
        trail_x = pos[0] - p.dash_direction[0] * distance - p.core_radius - 2
        trail_y = pos[1] - p.dash_direction[1] * distance - p.core_radius - 2
        screen.blit(trail, (round(trail_x), round(trail_y)))
    aura = pygame_mod.Surface(
        (p.radius * 2 + 2, p.radius * 2 + 2), pygame_mod.SRCALPHA
    )
    aura_color = GRAY if p.is_broken else p.color
    pygame_mod.draw.circle(
        aura, (*aura_color, 105), (p.radius + 1, p.radius + 1), p.radius
    )
    pygame_mod.draw.circle(
        aura, (*aura_color, 245), (p.radius + 1, p.radius + 1), p.radius, 1
    )
    screen.blit(aura, (pos[0] - p.radius - 1, pos[1] - p.radius - 1))
    if p.img:
      rect = p.img.get_rect(center=pos)
      screen.blit(p.img, rect)
    else:
      draw_col = GRAY if p.is_broken else p.color
      pygame_mod.draw.circle(screen, draw_col, pos, p.core_radius)
      pygame_mod.draw.circle(screen, WHITE, pos, p.core_radius, 2)

    if p.fixed_team and p.fixed_team[2] == "Booom":
      _draw_booom_stacks(pygame_mod, screen, pos[0], pos[1] - p.radius, p.booom_stacks)

    if app_state.doubles_mode and not app_state.online_mode:
      role = doubles_player_label(p)
      label = assets.font_s.render(role, True, WHITE)
      screen.blit(label, label.get_rect(center=(pos[0], pos[1] - p.radius - 14)))
      draw_doubles_stamina(pygame_mod, screen, p, geom)

    if p.is_broken:
      txt = assets.font_s.render(f"BREAK {p.break_timer:.1f}s", True, YELLOW)
      screen.blit(txt, (pos[0] - txt.get_width() // 2, pos[1] - 45))
    else:
      if p.power_timer > 0:
        pygame_mod.draw.circle(screen, RED, pos, p.radius + 5, 2)
      if p.speed_timer > 0:
        pygame_mod.draw.circle(screen, CYAN, pos, p.radius + 9, 2)
      if p.haste_mag_timer > 0:
        pygame_mod.draw.circle(
            screen, SKILL_COLORS["Haste"], pos, p.radius + 13, 2
        )

  _draw_ball(pygame_mod, screen, app_state.ball, players, app_state.match_elapsed)
