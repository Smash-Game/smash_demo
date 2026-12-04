import asyncio
import os
import sys
import random
import math
import time
from collections import deque
from online_net import OnlineClient, SNAPSHOT_TICK_RATE
from key_config import KeyConfig
pygame = None
game_controller = None

from game_logic import *
import game_logic as _game_logic

# Client frame and input settings.
FPS = 60
CONTROLLER_DEADZONE = 0.2
MENU_STICK_REPEAT_DELAY = 0.4
MENU_STICK_REPEAT_INTERVAL = 0.13
MOUSE_CONTROL_DISTANCE = 180.0

# 色定義
WHITE = (255, 255, 255)
BLACK = (20, 22, 30)
GRAY = (80, 85, 100)
DARK_GRAY = (40, 44, 55)
PANEL_BG = (28, 32, 44)
BLUE = (70, 150, 255)
RED = (255, 85, 85)
GREEN = (80, 220, 120)
YELLOW = (250, 210, 60)
CYAN = (70, 230, 230)
SKILL_COLORS = {
    "heal": GREEN, "power": RED, "speed": CYAN, "Smash Ball": YELLOW,
    "Power": RED, "Rainbless": GREEN, "Speed": CYAN,
    "Giant": (190, 145, 240), "Haste": (200, 115, 255), "Booom": (255, 150, 55),
}

def set_match_geometry(doubles):
  global HEIGHT, FIELD_BOTTOM
  _game_logic.set_match_geometry(doubles)
  HEIGHT = _game_logic.HEIGHT
  FIELD_BOTTOM = _game_logic.FIELD_BOTTOM

def load_image_or_none(filename, size):
  path = os.path.join("assets", filename)
  if os.path.exists(path):
    try:
      img = pygame.image.load(path).convert_alpha()
      return pygame.transform.smoothscale(img, size)
    except Exception as e:
      print(f"画像読み込み失敗 ({filename}): {e}")
  return None


def setup_fonts():
  """
  assets/font.ttf があれば最優先で使用（Web版での日本語表示用）。
  なければデスクトップOSの日本語フォントを探し、Web版で未配置なら英語フォールバックに切り替える。
  """
  custom_font = os.path.join("assets", "font.ttf")
  if os.path.exists(custom_font):
    return (
        pygame.font.Font(custom_font, 15),
        pygame.font.Font(custom_font, 21),
        pygame.font.Font(custom_font, 42),
        True,
    )

  if sys.platform != "emscripten":
    candidates = ["meiryo", "yugothic",
                  "msgothic", "hiraginosans", "notosanscjkjp"]
    for name in candidates:
      path = pygame.font.match_font(name)
      if path:
        return (
            pygame.font.Font(path, 15),
            pygame.font.Font(path, 21),
            pygame.font.Font(path, 42),
            True,
        )

  return (
      pygame.font.SysFont(None, 20),
      pygame.font.SysFont(None, 26),
      pygame.font.SysFont(None, 52),
      False,
  )


def draw_howto_panel(screen, font_s, font_m, use_jp):
  panel_w, panel_h = 980, 390
  px = CENTER_X - panel_w // 2
  py = 255
  pygame.draw.rect(
      screen, PANEL_BG, (px, py, panel_w, panel_h), border_radius=12)
  pygame.draw.rect(screen, CYAN, (px, py, panel_w,
                   panel_h), 2, border_radius=12)

  if use_jp:
    header = font_m.render("【 遊び方・ルールガイド 】", True, YELLOW)
    left_lines = [
        ("■ 勝利条件", YELLOW),
        ("  ボールを弾いて相手の城（左右の壁）に当て、", WHITE),
        ("  先に相手のHP（120）を0にしたら勝利！", WHITE),
        ("", WHITE),
        ("■ 操作方法", YELLOW),
        ("  1P：WASD または左クリック長押しで移動 ／ 1〜4でスキル", WHITE),
        ("      カーソルが離れるほど速く移動", WHITE),
        ("  2P：IJKL で移動 ／ 7, 8, 9, 0 でスキル発動", WHITE),
        ("", WHITE),
        ("■ スタミナ と Break（スタン）", YELLOW),
        ("  反射時ST-4（スマッシュは-13）、接触中-5/秒。", WHITE),
        ("  離れて1秒後に回復+4/秒。スピンでも消費。", WHITE),
        ("  STが0になると3秒間 Break状態 になり、", WHITE),
        ("  移動速度が0.1倍に低下＆オーラが無効！", RED),
    ]
    right_lines = [
        ("■ スキルカード（使用後に山札へ新カード追加）", YELLOW),
        ("  [heal]  HPを40回復（山札に heal, power 追加）", GREEN),
        (f"  [power] 4秒間 ATK+{POWER_ATK_BONUS}＆相手のST削り+5", RED),
        ("          （山札に power, speed 追加）", WHITE),
        ("  [speed] Break即解除＋ST全快＋4秒間 速度2倍", CYAN),
        ("          （山札に heal, speed 追加）", WHITE),
        ("", WHITE),
        ("■ 必殺技 [Smash Ball]", YELLOW),
        ("  ボール接触によるST消費でSPがたまり、50で使用可能！", WHITE),
        ("  4枚目：1Pは4キー、2Pは0キー / 下ボタン・R2", YELLOW),
        ("  ・通常スキルのクールダウン中でも割り込み発動OK", WHITE),
        ("  ・次のヒットまで ボール速度2倍＆ダメージ2倍！", YELLOW),
    ]
  else:
    header = font_m.render("[ HOW TO PLAY & RULES ]", True, YELLOW)
    left_lines = [
        ("WIN CONDITION", YELLOW),
        ("  Hit the ball into the opponent's wall (castle).", WHITE),
        ("  Reduce enemy HP (120) to 0 to win!", WHITE),
        ("", WHITE),
        ("CONTROLS", YELLOW),
        ("  1P: Move [W A S D] or hold left mouse / Skills [1-4]", WHITE),
        ("      Move faster as the cursor gets farther away.", WHITE),
        ("  2P: Move [I J K L]  /  Skills [7 8 9 0]", WHITE),
        ("", WHITE),
        ("STAMINA & BREAK", YELLOW),
        ("  Hits: -4 ST (smash: -13); aura contact: -5/s.", WHITE),
        ("  Regen +4/s after 1s away. Spin costs extra ST.", WHITE),
        ("  At 0 ST, you enter BREAK for 3s:", WHITE),
        ("  0.1x move speed & aura disabled!", RED),
    ]
    right_lines = [
        ("SKILLS (Adds new cards to deck on use)", YELLOW),
        ("  [heal]  Restore 40 HP (+heal, +power)", GREEN),
        (f"  [power] +{POWER_ATK_BONUS} ATK & +5 enemy ST drain for 4s", RED),
        ("          (+power, +speed)", WHITE),
        ("  [speed] Cure BREAK, full ST, 2x speed for 4s", CYAN),
        ("          (+heal, +speed)", WHITE),
        ("", WHITE),
        ("ULTIMATE: [Smash Ball]", YELLOW),
        ("  Gain SP from ball-contact ST costs; use at 50 SP!", WHITE),
        ("  Slot 4: 1P 4 / 2P 0 / controller bottom or R2.", YELLOW),
        ("  - Can be used even during skill cooldown!", WHITE),
        ("  - 2x Ball Speed & 2x Damage until next hit!", YELLOW),
    ]

  screen.blit(header, (CENTER_X - header.get_width() // 2, py + 14))
  pygame.draw.line(screen, GRAY, (CENTER_X, py + 52),
                   (CENTER_X, py + panel_h - 18), 1)

  for idx, (text, col) in enumerate(left_lines):
    surf = font_s.render(text, True, col)
    screen.blit(surf, (px + 28, py + 56 + idx * 26))

  for idx, (text, col) in enumerate(right_lines):
    surf = font_s.render(text, True, col)
    screen.blit(surf, (CENTER_X + 24, py + 56 + idx * 26))


def team_is_valid(team):
  return len(set(team)) == len(team)


def cycle_doubles_roles(assignments, index, direction):
  roles = ("CPU", "1P", "2P")
  old = assignments[index]
  choice = roles.index(old)
  for _ in roles:
    choice = (choice + direction) % len(roles)
    new = roles[choice]
    if old == "1P" and (new == "CPU" or new not in assignments):
      continue
    if new in ("1P", "2P") and new in assignments:
      other = assignments.index(new)
      assignments[other] = old
    assignments[index] = new
    return


def apply_online_snapshot(players, ball, state):
  ball_fields = ("x", "y", "vx", "vy", "elapsed", "hit_count", "smash_owner",
                 "last_touch_pid", "curve_rate", "spin_elapsed", "speed_hit_credit",
                 "smash_mag_bonus", "haste_boost", "haste_distance", "damage_popups", "zone_hold_time",
                 "booom_owner", "booom_stacks", "booom_blast")
  for player, data in zip(players, state.get("players", [])):
    if isinstance(data, list):
      if len(data) < len(ONLINE_PLAYER_STATE_FIELDS) - 6:
        continue
      data = dict(zip(ONLINE_PLAYER_STATE_FIELDS, data))
    if not isinstance(data, dict):
      continue
    for field in ONLINE_PLAYER_STATE_FIELDS:
      if field in data:
        setattr(player, field, data[field])
    player.is_cpu = False
  data = state.get("ball", {})
  for field in ball_fields:
    if field in data:
      setattr(ball, field, data[field])


def interpolate_online_state(players, ball, snapshots, local_pid, now, delay_ticks,
                             player_lead_ticks=0.0):
  if not snapshots:
    return

  latest_received, latest_packet = snapshots[-1]
  latest_tick = latest_packet.get("tick")
  if type(latest_tick) is not int:
    return
  base_tick = (latest_tick - delay_ticks
               + max(0.0, now - latest_received) * SNAPSHOT_TICK_RATE)
  # 相手プレイヤーとボールはそれぞれ独立した target_tick で補間する。
  # ボールはローカルプレイヤーの先行予測分だけ未来側にずらすことで、
  # 予測で先行しているプレイヤーとボールの時間軸のずれを補正する。
  player_target_tick = min(float(latest_tick), base_tick)
  ball_target_tick   = min(float(latest_tick), base_tick + player_lead_ticks)

  player_samples = [[], []]
  ball_samples = []
  for _, packet in snapshots:
    tick = packet.get("tick")
    state = packet.get("state")
    if type(tick) is not int or not isinstance(state, dict):
      continue
    player_states = state.get("players")
    if isinstance(player_states, list) and len(player_states) == 2:
      for pid, data in enumerate(player_states, start=1):
        if isinstance(data, list) and len(data) > 1:
          position = data[0], data[1]
        elif isinstance(data, dict):
          position = data.get("x"), data.get("y")
        else:
          continue
        try:
          x, y = float(position[0]), float(position[1])
        except (TypeError, ValueError, OverflowError):
          continue
        if math.isfinite(x) and math.isfinite(y):
          player_samples[pid - 1].append((tick, x, y))
    ball_state = state.get("ball")
    if isinstance(ball_state, dict):
      try:
        x, y = float(ball_state["x"]), float(ball_state["y"])
      except (KeyError, TypeError, ValueError, OverflowError):
        continue
      if math.isfinite(x) and math.isfinite(y):
        ball_samples.append((tick, x, y))

  def position_at(samples, target_tick):
    if not samples:
      return None
    if target_tick <= samples[0][0]:
      return samples[0][1], samples[0][2]
    for before, after in zip(samples, samples[1:]):
      if target_tick <= after[0]:
        span = after[0] - before[0]
        if span <= 0:
          return after[1], after[2]
        amount = (target_tick - before[0]) / span
        return (before[1] + (after[1] - before[1]) * amount,
                before[2] + (after[2] - before[2]) * amount)
    return samples[-1][1], samples[-1][2]

  for pid, player in enumerate(players, start=1):
    if pid != local_pid:
      position = position_at(player_samples[pid - 1], player_target_tick)
      if position is not None:
        player.x, player.y = position
  ball_position = position_at(ball_samples, ball_target_tick)
  if ball_position is not None:
    ball.x, ball.y = ball_position


def predict_online_player(player, move, dt):
  if player.booom_flinch_timer > 0:
    return
  if player.dash_timer > 0:
    return  # The server controls the dash direction and timing.
  dx, dy = move
  length = math.hypot(dx, dy)
  if length > MOUSE_MAX_SPEED_MULTIPLIER:
    dx *= MOUSE_MAX_SPEED_MULTIPLIER / length
    dy *= MOUSE_MAX_SPEED_MULTIPLIER / length
  player.x += dx * player.current_speed * dt
  player.y += dy * player.current_speed * dt
  base_radius = PLAYER_RADIUS * player.scale
  player.y = max(FIELD_TOP + base_radius,
                 min(FIELD_BOTTOM - base_radius, player.y))
  if player.side == 1:
    player.x = max(FIELD_LEFT + player.core_radius + PLAYER_CASTLE_CORE_GAP *
                   player.scale, min(LEFT_MOVE_LIMIT - player.core_radius, player.x))
  else:
    player.x = max(RIGHT_MOVE_LIMIT + player.core_radius, min(FIELD_RIGHT -
                   player.core_radius - PLAYER_CASTLE_CORE_GAP * player.scale, player.x))


def mouse_move_input(player_pos, mouse_pos):
  dx = mouse_pos[0] - player_pos[0]
  dy = mouse_pos[1] - player_pos[1]
  distance = math.hypot(dx, dy)
  if distance == 0:
    return (0.0, 0.0)
  strength = MOUSE_MAX_SPEED_MULTIPLIER * \
      min(1.0, distance / MOUSE_CONTROL_DISTANCE)
  return (dx / distance * strength, dy / distance * strength)


def doubles_player_label(player):
  return f"{player.control_id}P" if player.control_id else f"CPU{1 if player.pid in (1, 2) else 2}"


def draw_health_bar(screen, player, x, y, width, height):
  hp = max(0.0, min(player.max_hp, player.hp))
  total = min(player.max_hp, hp + player.shield_amount)
  hp_width = round(width * hp / MAX_HP)
  total_width = round(width * total / MAX_HP)
  cap_width = round(width * player.max_hp / MAX_HP)
  pygame.draw.rect(screen, DARK_GRAY, (x, y, width, height))
  if cap_width < width:
    pygame.draw.rect(screen, (155, 35, 48), (x + cap_width, y, width - cap_width, height))
  pygame.draw.rect(screen, GREEN if hp / MAX_HP >
                   0.3 else RED, (x, y, hp_width, height))
  if total_width > hp_width:
    pygame.draw.rect(screen, CYAN, (x + hp_width, y,
                     total_width - hp_width, height))
  return total


def draw_damage_popups(screen, ball, font):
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
    text = pygame.transform.smoothscale(text, dimensions)
    shadow = pygame.transform.smoothscale(shadow, dimensions)
    padding = 12
    layer = pygame.Surface(
        (dimensions[0] + padding * 2, dimensions[1] + padding * 2),
        pygame.SRCALPHA,
    )
    center = (layer.get_width() // 2, layer.get_height() // 2)
    if damage >= 60:
      for direction in (-1, 1):
        pygame.draw.line(
            layer, (*color, 210),
            (center[0] + direction * (dimensions[0] // 2 + 3),
             center[1] - 6),
            (center[0] + direction * (dimensions[0] // 2 + 10),
             center[1] - 11),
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
        min(WIDTH - layer.get_width() // 2 - 5, x),
    )
    center_y = max(
        FIELD_TOP + layer.get_height() // 2,
        y - 20 - 55 * progress,
    )
    screen.blit(
        layer,
        layer.get_rect(center=(round(center_x), round(center_y))),
    )


def summarize_frame_times(samples):
  if len(samples) < 2:
    return None
  elapsed = samples[-1][0] - samples[0][0]
  if elapsed <= 0:
    return None
  frame_times = sorted(sample[1] for sample in list(samples)[1:])
  count = len(frame_times)
  return {
      "fps": count / elapsed,
      "average_ms": sum(frame_times) / count,
      "p95_ms": frame_times[max(0, math.ceil(count * 0.95) - 1)],
      "max_ms": frame_times[-1],
  }


def draw_doubles_stamina(screen, player):
  if player.stamina >= MAX_STAMINA:
    return
  width, height = 6, 38
  x = max(0, min(WIDTH - width, round(player.x + player.radius + 5)))
  y = max(FIELD_TOP + 2, round(player.y - player.radius - 5))
  rect = pygame.Rect(x, y, width, height)
  pygame.draw.rect(screen, BLACK, rect, border_radius=2)
  fill = max(0, min(height - 2, round((height - 2) * player.stamina / MAX_STAMINA)))
  pygame.draw.rect(screen, RED if player.is_broken else CYAN,
                   (x + 1, y + height - 1 - fill, width - 2, fill))
  pygame.draw.rect(screen, WHITE, rect, 1, border_radius=2)


def draw_doubles_sp_gauge(screen, player, x, font):
  width, y = 122, 47
  rect = pygame.Rect(x, y, width, 17)
  pygame.draw.rect(screen, DARK_GRAY, rect, border_radius=3)
  progress = (player.sp % MAX_SP) / MAX_SP
  pygame.draw.rect(screen, (165, 105, 235), (x + 1, y + 1,
                   round((width - 2) * progress), 15), border_radius=2)
  pygame.draw.rect(screen, (185, 150, 225), rect, 1, border_radius=3)
  text = font.render(f"{doubles_player_label(player)} SP", True, WHITE)
  screen.blit(text, (x + 5, y + 1))
  stocks = min(MAX_SMASH_STOCK, int(player.sp // MAX_SP))
  for index in range(stocks):
    center_x, center_y = x + 8 + index * 19, 76
    flash = player.sp_flash_timer / \
        SP_READY_FLASH_DURATION if index == stocks - 1 else 0.0
    if flash > 0:
      glow = pygame.Surface((25, 25), pygame.SRCALPHA)
      pygame.draw.circle(glow, (205, 145, 255, int(100 * flash)), (12, 12), 10)
      screen.blit(glow, (center_x - 12, center_y - 12))
    outer, inner = 7, 2
    points = [(center_x, center_y - outer), (center_x + inner, center_y - inner),
              (center_x + outer, center_y), (center_x + inner, center_y + inner),
              (center_x, center_y + outer), (center_x - inner, center_y + inner),
              (center_x - outer, center_y), (center_x - inner, center_y - inner)]
    color = (round(175 + 80 * flash), round(105 + 145 * flash), 255)
    pygame.draw.polygon(screen, color, points)
    pygame.draw.polygon(screen, (235, 215, 255), points, 1)


def draw_power_ball_effect(screen, ball, players, elapsed):
  if not any(player.power_timer > 0 for player in players):
    return
  margin = ball.radius + 35
  effect = pygame.Surface((margin * 2 + 1, margin * 2 + 1), pygame.SRCALPHA)
  for index in range(8):
    angle = elapsed * 2.5 + index * math.tau / 8
    radius = ball.radius + 7 + 3 * math.sin(elapsed * 7 + index)
    x = margin + math.cos(angle) * radius
    y = margin + math.sin(angle) * radius
    outer = (round(x + math.cos(angle) * 8), round(y + math.sin(angle) * 8))
    pygame.draw.line(effect, (255, 105, 55, 190),
                     (round(x), round(y)), outer, 3)
    pygame.draw.circle(effect, (255, 215, 130, 210), (round(x), round(y)), 2)
  screen.blit(effect, (round(ball.x) - margin, round(ball.y) - margin))


def draw_booom_blast(screen, blast):
  if blast is None:
    return
  x, y, radius, remaining = blast
  progress = max(0.0, min(1.0, 1.0 - remaining / BOOOM_BLAST_DURATION))
  fade = 1.0 - progress
  blast_rect = pygame.Rect(round(x - radius), round(y - radius),
                           math.ceil(radius * 2) + 1, math.ceil(radius * 2) + 1)
  clipped = blast_rect.clip(screen.get_rect())
  if clipped.width > 0 and clipped.height > 0:
    # Blur only the small area covered by the blast, then mask it to a circle.
    source = screen.subsurface(clipped)
    small = pygame.transform.smoothscale(source, (max(1, clipped.width // 8), max(1, clipped.height // 8)))
    blurred = pygame.transform.smoothscale(small, clipped.size).convert_alpha()
    mask = pygame.Surface(clipped.size, pygame.SRCALPHA)
    center = (round(x) - clipped.x, round(y) - clipped.y)
    pygame.draw.circle(mask, (255, 255, 255, round(210 * fade)), center, round(radius))
    blurred.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    screen.blit(blurred, clipped.topleft)
    smoke = pygame.Surface(clipped.size, pygame.SRCALPHA)
    pygame.draw.circle(smoke, (12, 10, 12, round(150 * fade)), center, round(radius))
    for index in range(8):
      angle = index * math.tau / 8 + 0.3
      puff = (round(center[0] + math.cos(angle) * radius * 0.65),
              round(center[1] + math.sin(angle) * radius * 0.65))
      pygame.draw.circle(smoke, (25, 20, 20, round(175 * fade)), puff, max(1, round(radius * 0.3)))
    screen.blit(smoke, clipped.topleft)
  margin = math.ceil(radius * 1.25) + 8
  effect = pygame.Surface((margin * 2 + 1, margin * 2 + 1), pygame.SRCALPHA)
  center = (margin, margin)
  # The faint outer boundary shows the actual damage radius throughout the effect.
  pygame.draw.circle(effect, (255, 130, 45, round(70 * fade)), center, round(radius), 2)
  expanding = max(1, round(radius * (1.0 - (1.0 - progress) ** 3)))
  pygame.draw.circle(effect, (255, 85, 20, round(220 * fade)), center, expanding)
  pygame.draw.circle(effect, (255, 185, 45, round(240 * fade)), center, max(1, round(expanding * 0.7)))
  pygame.draw.circle(effect, (255, 245, 185, round(255 * fade)), center, max(1, round(expanding * 0.38)))
  pygame.draw.circle(effect, (255, 220, 115, round(210 * fade)), center, expanding, 3)
  for index in range(12):
    angle = index * math.tau / 12 + 0.15
    distance = radius * (0.3 + 0.75 * progress) * (0.85 + 0.15 * (index % 3))
    length = radius * 0.12 * fade + 3
    start = (round(margin + math.cos(angle) * distance), round(margin + math.sin(angle) * distance))
    end = (round(start[0] + math.cos(angle) * length), round(start[1] + math.sin(angle) * length))
    pygame.draw.line(effect, (255, 220, 115, round(230 * fade)), start, end, 2)
  screen.blit(effect, (round(x) - margin, round(y) - margin))


def draw_booom_bomb(screen, ball, elapsed, font):
  if ball.booom_owner is None:
    return
  x, y = round(ball.x), round(ball.y)
  radius = ball.radius
  pulse = 0.5 + 0.5 * math.sin(elapsed * 11.0)
  pygame.draw.circle(screen, (255, round(100 + 100 * pulse), 30), (x, y), radius + 8, 4)
  pygame.draw.circle(screen, (85, 35, 25), (x, y), max(5, round(radius * 0.55)))
  pygame.draw.circle(screen, (255, 110, 35), (x, y), max(5, round(radius * 0.55)), 2)
  label = font.render(str(ball.booom_stacks), True, (255, 245, 190))
  screen.blit(label, label.get_rect(center=(x, y)))
  fuse_start = (x + radius // 3, y - radius // 2)
  fuse_end = (x + radius // 2 + 4, y - radius - 5)
  pygame.draw.line(screen, (85, 45, 30), fuse_start, fuse_end, 4)
  pygame.draw.circle(screen, (255, 235, 110), fuse_end, 3 + round(pulse * 2))
  for dx, dy in ((-7, -3), (7, -3), (0, -8)):
    pygame.draw.line(screen, (255, 155, 35), fuse_end,
                     (fuse_end[0] + dx, fuse_end[1] + dy), 2)


def draw_booom_stacks(screen, center_x, top, stacks, size=6):
  count = max(0, min(BOOOM_MAX_STACKS, stacks))
  spacing = size * 2 + 5
  for index in range(count):
    x = round(center_x + (index - (count - 1) / 2) * spacing)
    y = round(top - size - 3)
    pygame.draw.line(screen, (125, 85, 50), (x, y - size + 1),
                     (x + size // 2, y - size - 3), 2)
    pygame.draw.circle(screen, (255, 215, 95), (x + size // 2, y - size - 3), 2)
    pygame.draw.circle(screen, (85, 50, 38), (x, y), size)
    pygame.draw.circle(screen, (235, 145, 65), (x, y), size, 2)
    pygame.draw.circle(screen, (255, 205, 115), (x - 2, y - 2), 1)


def draw_special_effect(screen, player, elapsed):
  if not player.fixed_team:
    return
  skill = player.fixed_team[2]
  active = {"Power": player.power_timer, "Rainbless": player.heal_timer,
            "Speed": player.speed_timer, "Giant": player.giant_timer}.get(skill, 0)
  if active <= 0:
    return

  margin = player.radius + 45
  effect = pygame.Surface((margin * 2 + 1, margin * 2 + 1), pygame.SRCALPHA)
  if skill == "Power":
    for index in range(6):
      angle = elapsed * 2.8 + index * math.tau / 6
      radius = player.radius + 12 + 3 * math.sin(elapsed * 7 + index)
      x = margin + math.cos(angle) * radius
      y = margin + math.sin(angle) * radius
      tip = (round(x + math.cos(angle) * 8), round(y + math.sin(angle) * 8))
      pygame.draw.line(effect, (255, 105, 65, 210),
                       (round(x), round(y)), tip, 3)
      pygame.draw.circle(effect, (255, 220, 150, 190), (round(x), round(y)), 2)
  elif skill == "Rainbless":
    for index in range(7):
      phase = (elapsed * 0.65 + index / 7) % 1.0
      x = margin + 24 * math.sin(index * 2.4 + elapsed * 1.2)
      y = margin + 38 - phase * 76
      alpha = int(190 * math.sin(math.pi * phase))
      pygame.draw.line(effect, (130, 245, 220, alpha),
                       (round(x), round(y)), (round(x), round(y - 7)), 2)
      if index % 2 == 0:
        pygame.draw.line(effect, (220, 255, 240, alpha), (round(
            x - 3), round(y - 3)), (round(x + 3), round(y - 3)), 2)
  elif skill == "Speed":
    length = math.hypot(player.vx, player.vy)
    dx, dy = ((player.vx / length, player.vy / length) if length > 1 else
              ((1.0, 0.0) if player.pid == 1 else (-1.0, 0.0)))
    for index in range(4):
      offset = (index - 1.5) * 9
      distance = 30 + ((elapsed * 95 + index * 17) % 27)
      x = margin - dx * distance - dy * offset
      y = margin - dy * distance + dx * offset
      end = (round(x - dx * 16), round(y - dy * 16))
      pygame.draw.line(effect, (130, 235, 255, 150),
                       (round(x), round(y)), end, 2)
  elif skill == "Giant":
    radius = player.radius + 8
    for index in range(4):
      start = elapsed * 1.5 + index * math.tau / 4
      points = [(round(margin + radius * math.cos(start + step * 0.09)),
                 round(margin + radius * math.sin(start + step * 0.09))) for step in range(8)]
      pygame.draw.lines(effect, (205, 175, 255, 170), False, points, 2)
  screen.blit(effect, (round(player.x) - margin, round(player.y) - margin))


def menu_stick_repeat(direction, previous, now):
  """Return a menu movement, whether it is a hold repeat, and its deadline."""
  if direction != previous.get("vertical", 0):
    return direction, False, now + MENU_STICK_REPEAT_DELAY if direction else None
  if not direction:
    return 0, False, None
  deadline = previous.get("vertical_repeat_at")
  if deadline is not None and now >= deadline:
    return direction, True, now + MENU_STICK_REPEAT_INTERVAL
  return 0, False, deadline


def move_menu_cursor(index, count, direction, repeated=False):
  if not direction or count <= 0:
    return index
  if repeated:
    return max(0, min(count - 1, index + direction))
  return (index + direction) % count


def online_roster_has_matchup(roster):
  roles = {member.get("room_role"): member.get("id") for member in roster}
  return isinstance(roles.get("1P"), int) and isinstance(roles.get("2P"), int)


def online_gameover_choices(is_owner, roster, disconnected, use_jp):
  if disconnected:
    return (("leave", "ルームメニューに戻る" if use_jp else "Back to room menu"),)
  choices = []
  if is_owner and online_roster_has_matchup(roster):
    choices.append(("rematch", "再試合" if use_jp else "Rematch"))
  choices.append(("lobby", "ロビーに戻る" if use_jp else "Return to room lobby"))
  choices.append(("leave", "ルームを退出" if use_jp else "Leave room"))
  return tuple(choices)


def sanitize_username_text(text):
  return "".join(ch for ch in str(text) if ch >= " " and ch not in "\r\n\t")


def append_username_text(current, incoming, max_len=24):
  cleaned = sanitize_username_text(incoming)
  if not cleaned:
    return current
  remaining = max(0, max_len - len(current))
  return current + cleaned[:remaining]


def validate_username(name, use_jp, max_len=24):
  trimmed = sanitize_username_text(name).strip()[:max_len]
  if not trimmed:
    return "", ("1文字以上入力してください" if use_jp else "Enter at least 1 character")
  return trimmed, ""


def lobby_leave_choices(use_jp):
  return (
      ("leave", "退出する" if use_jp else "Leave"),
      ("cancel", "キャンセル" if use_jp else "Cancel"),
  )


class ControllerManager:
  def __init__(self):
    self.devices = {}
    self.assignments = [None, None]
    self.previous = {}
    self.auto_assign = True

  def begin_assignment(self):
    self.assignments = [None, None]
    self.auto_assign = False

  def poll(self):
    if game_controller is None:
      return {}
    for device_id, controller in list(self.devices.items()):
      if not controller.attached():
        controller.quit()
        del self.devices[device_id]
        self.previous.pop(device_id, None)
        self.assignments = [
            None if assigned == device_id else assigned for assigned in self.assignments]
    for index in range(game_controller.get_count()):
      if not game_controller.is_controller(index):
        continue
      try:
        device_id = pygame.joystick.Joystick(index).get_instance_id()
        if device_id not in self.devices:
          self.devices[device_id] = game_controller.Controller(index)
      except pygame.error:
        continue
    if self.auto_assign:
      for device_id in self.devices:
        if device_id not in self.assignments and None in self.assignments:
          self.assignments[self.assignments.index(None)] = device_id

    inputs = {}
    for device_id, controller in self.devices.items():
      try:
        x = controller.get_axis(pygame.CONTROLLER_AXIS_LEFTX) / 32767.0
        y = controller.get_axis(pygame.CONTROLLER_AXIS_LEFTY) / 32767.0
        magnitude = math.hypot(x, y)
        strength = min(
            1.0, max(0.0, (magnitude - CONTROLLER_DEADZONE) / (1.0 - CONTROLLER_DEADZONE)))
        stick = (x / magnitude * strength, y / magnitude *
                 strength) if magnitude else (0.0, 0.0)
        current = {
            "skills": [
                bool(controller.get_button(i)) for i in (
                    pygame.CONTROLLER_BUTTON_X, pygame.CONTROLLER_BUTTON_Y,
                    pygame.CONTROLLER_BUTTON_B,
                    pygame.CONTROLLER_BUTTON_LEFTSHOULDER,
                    pygame.CONTROLLER_BUTTON_RIGHTSHOULDER,
                )
            ] + [
                controller.get_axis(pygame.CONTROLLER_AXIS_TRIGGERRIGHT) > 16384,
                controller.get_axis(pygame.CONTROLLER_AXIS_TRIGGERLEFT) > 16384,
            ],
            "confirm": bool(controller.get_button(pygame.CONTROLLER_BUTTON_A)),
            "dpad": [
                bool(controller.get_button(pygame.CONTROLLER_BUTTON_DPAD_UP)),
                bool(controller.get_button(pygame.CONTROLLER_BUTTON_DPAD_DOWN)),
                bool(controller.get_button(pygame.CONTROLLER_BUTTON_DPAD_LEFT)),
                bool(controller.get_button(pygame.CONTROLLER_BUTTON_DPAD_RIGHT)),
            ],
            "options": bool(controller.get_button(pygame.CONTROLLER_BUTTON_START)),
            "guide": bool(controller.get_button(pygame.CONTROLLER_BUTTON_GUIDE)),
            "vertical": -1 if y < -0.5 or controller.get_button(pygame.CONTROLLER_BUTTON_DPAD_UP) else 1 if y > 0.5 or controller.get_button(pygame.CONTROLLER_BUTTON_DPAD_DOWN) else 0,
            "horizontal": -1 if x < -0.5 or controller.get_button(pygame.CONTROLLER_BUTTON_DPAD_LEFT) else 1 if x > 0.5 or controller.get_button(pygame.CONTROLLER_BUTTON_DPAD_RIGHT) else 0,
            "stick": stick,
        }
      except pygame.error:
        continue
      previous = self.previous.get(device_id, {})
      current["skill_edges"] = [pressed and not old for pressed, old in zip(
          current["skills"], previous.get("skills", [False] * len(current["skills"]))) ]
      current["binding_buttons"] = current["skills"] + [current["confirm"]] + current["dpad"]
      current["binding_edges"] = [pressed and not old for pressed, old in zip(
          current["binding_buttons"], previous.get(
              "binding_buttons", [False] * len(current["binding_buttons"]))) ]
      current["back_chord"] = current["skills"][5] and current["skills"][6]
      current["back_chord_edge"] = current["back_chord"] and not previous.get("back_chord", False)
      for name in ("confirm", "options", "guide"):
        current[name +
                "_edge"] = current[name] and not previous.get(name, False)
      for name in ("vertical", "horizontal"):
        current[name +
                "_edge"] = current[name] if current[name] != previous.get(name, 0) else 0
      (current["vertical_edge"], current["vertical_repeated"],
       current["vertical_repeat_at"]) = menu_stick_repeat(current["vertical"], previous, time.monotonic())
      inputs[device_id] = current
      self.previous[device_id] = current
    return inputs

  def assign(self, device_id):
    if device_id not in self.assignments and None in self.assignments:
      self.assignments[self.assignments.index(None)] = device_id


async def main():
  global pygame, game_controller
  if pygame is None:
    try:
      import pygame as pygame_module
    except ModuleNotFoundError as exc:
      if exc.name != "pygame":
        raise
      raise RuntimeError("pygame is required to run the game client") from exc
    pygame = pygame_module
    try:
      from pygame._sdl2 import controller as game_controller
    except (ImportError, ModuleNotFoundError):
      game_controller = None
  pygame.init()
  if game_controller is not None:
    game_controller.init()
  controllers = ControllerManager()
  display = pygame.display.set_mode((WIDTH, HEIGHT), pygame.RESIZABLE)
  screen = pygame.Surface((WIDTH, HEIGHT))

  def set_game_canvas(doubles):
    nonlocal screen
    set_match_geometry(doubles)
    if screen.get_size() != (WIDTH, HEIGHT):
      screen = pygame.Surface((WIDTH, HEIGHT))

  pygame.display.set_caption("Air Hockey Skill Battle")
  window = None
  if sys.platform != "emscripten":
    try:
      from pygame._sdl2.video import Window
      window = Window.from_display_module()
      window.maximize()
    except (ImportError, AttributeError, pygame.error):
      pass
  clock = pygame.time.Clock()

  font_s, font_m, font_l, use_jp = setup_fonts()

  p1_img = load_image_or_none(
      "p1.png", (PLAYER_CORE_RADIUS * 2, PLAYER_CORE_RADIUS * 2))
  p2_img = load_image_or_none(
      "p2.png", (PLAYER_CORE_RADIUS * 2, PLAYER_CORE_RADIUS * 2))
  ball_img = load_image_or_none("ball.png", (BALL_RADIUS * 2, BALL_RADIUS * 2))
  smash_ball_img = load_image_or_none(
      "smash.png", (BALL_RADIUS * 2, BALL_RADIUS * 2))
  card_imgs = {
      "heal": load_image_or_none("card_heal.png", (110, 85)),
      "power": load_image_or_none("card_power.png", (110, 85)),
      "speed": load_image_or_none("card_speed.png", (110, 85)),
      "Smash Ball": load_image_or_none("card_smash.png", (110, 85)),
  }

  p2_is_cpu = True
  fixed_mode = False
  doubles_mode = False
  doubles_assignments = ["1P", "CPU", "2P", "CPU"]
  doubles_cpu_teams = [random.sample(CHARACTERS, 3) for _ in range(4)]
  doubles_cursor = 0
  extra_players = []
  online_mode = "--online" in sys.argv
  server_address = os.environ.get("SMASH_SERVER", "127.0.0.1:8765")
  if "--server" in sys.argv:
    server_index = sys.argv.index("--server")
    if server_index + 1 < len(sys.argv):
      server_address = sys.argv[server_index + 1]
  online_client = None
  online_message = ""
  room_action = "create"
  room_code = ""
  room_menu_selection = 0
  lobby_cursor = 0
  lobby_leave_confirm = False
  lobby_leave_selection = 1
  player_name = ""
  player_name_error = ""
  ime_text = ""
  text_input_active = False
  online_stock_limit = 1
  online_rematch_pending = False
  online_returned_to_lobby = False
  online_gameover_entered_at = 0.0
  teams = [["Power", "Rainbless", "Speed"], ["Power", "Rainbless", "Giant"]]
  cpu_team = random.sample(CHARACTERS, 3)
  cpu_level = 3
  menu_stage = "mode"
  menu_cursor = 0
  cpu_custom_slot = 0
  setup_player = 0
  setup_slot = 0
  setup_slots = [0, 0]
  setup_ready = [False, False]
  show_help_in_game = False
  match_elapsed = 0.0
  key_config = KeyConfig(pygame)

  def create_game():
    nonlocal match_elapsed, extra_players
    set_game_canvas(doubles_mode and not online_mode)
    match_elapsed = 0.0
    extra_players = []
    if doubles_mode and not online_mode:
      left_health, right_health = [MAX_HP], [MAX_HP]
      left_limit, right_limit = [MAX_HP], [MAX_HP]
      left_shields, right_shields = [], []
      seat_info = ((1, 1, 0.34), (3, 1, 0.66), (2, 2, 0.34), (4, 2, 0.66))
      double_players = []
      for seat, (pid, side, y_ratio) in enumerate(seat_info):
        role = doubles_assignments[seat]
        control = 1 if role == "1P" else 2 if role == "2P" else None
        key_map = ({"up": pygame.K_w, "down": pygame.K_s, "left": pygame.K_a, "right": pygame.K_d}
                   if control != 2 else {"up": pygame.K_i, "down": pygame.K_k, "left": pygame.K_j, "right": pygame.K_l})
        skill_keys = (key_config.keyboard_skill_keys.copy() if control == 1
                      else [pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4] if control is None
                      else [pygame.K_7, pygame.K_8, pygame.K_9, pygame.K_0])
        team = teams[control - 1] if control else doubles_cpu_teams[seat]
        img = p1_img if side == 1 else p2_img
        if img:
          diameter = max(2, round(PLAYER_CORE_RADIUS * 2 * DOUBLES_SCALE))
          img = pygame.transform.smoothscale(img, (diameter, diameter))
        player = Player(pid, FIELD_LEFT + 130 if side == 1 else FIELD_RIGHT - 130,
                        FIELD_TOP + (FIELD_BOTTOM - FIELD_TOP) * y_ratio,
                        BLUE if side == 1 else RED, key_map, skill_keys, img,
                        is_cpu=control is None, fixed_team=team, side=side,
                        scale=DOUBLES_SCALE, health=left_health if side == 1 else right_health,
                        control_id=control, shields=left_shields if side == 1 else right_shields,
                        health_limit=left_limit if side == 1 else right_limit)
        player.doubles = True
        player.cpu_level = cpu_level
        double_players.append(player)
      double_players[0].teammate, double_players[1].teammate = double_players[1], double_players[0]
      double_players[2].teammate, double_players[3].teammate = double_players[3], double_players[2]
      p1, p2 = double_players[0], double_players[2]
      extra_players = [double_players[1], double_players[3]]
      diameter = max(2, round(BALL_RADIUS * 2 * DOUBLES_SCALE))
      scaled_ball = pygame.transform.smoothscale(
          ball_img, (diameter, diameter)) if ball_img else None
      scaled_smash = pygame.transform.smoothscale(
          smash_ball_img, (diameter, diameter)) if smash_ball_img else None
      return p1, p2, Ball(scaled_ball, scaled_smash, scale=DOUBLES_SCALE,
                          level_growth=DOUBLES_LEVEL_GROWTH)
    p1 = Player(
        1, FIELD_LEFT + 140, (FIELD_TOP + FIELD_BOTTOM) // 2, BLUE,
        {"up": pygame.K_w, "down": pygame.K_s,
         "left": pygame.K_a, "right": pygame.K_d},
        key_config.keyboard_skill_keys.copy(),
        p1_img,
        is_cpu=False,
        fixed_team=teams[0] if fixed_mode or online_mode else None,
    )
    p2 = Player(
        2, FIELD_RIGHT - 140, (FIELD_TOP + FIELD_BOTTOM) // 2, RED,
        {"up": pygame.K_i, "down": pygame.K_k,
         "left": pygame.K_j, "right": pygame.K_l},
        [pygame.K_7, pygame.K_8, pygame.K_9, pygame.K_0],
        p2_img,
        is_cpu=p2_is_cpu and not online_mode,
        fixed_team=(
            cpu_team if p2_is_cpu and not online_mode else teams[1]) if fixed_mode or online_mode else None,
    )
    ball = Ball(ball_img, smash_ball_img)
    p2.cpu_level = cpu_level
    return p1, p2, ball

  def start_online():
    nonlocal online_client, online_message, p1, p2, ball, winner, state, show_help_in_game, online_rematch_pending, online_returned_to_lobby, lobby_leave_confirm, lobby_leave_selection
    online_rematch_pending = False
    online_returned_to_lobby = False
    lobby_leave_confirm = False
    lobby_leave_selection = 1
    try:
      online_client = OnlineClient(server_address, teams[0],
                                   room_code=room_code if room_action == "join" else None,
                                   create_room=room_action == "create",
                                   name=player_name)
      online_client.start()
    except (OSError, ValueError) as exc:
      if online_client is not None:
        online_client.close()
      online_client = None
      online_message = f"Connection failed: {exc}"
      return
    p1, p2, ball = create_game()
    p1.is_cpu = p2.is_cpu = False
    winner = None
    show_help_in_game = False
    online_message = "Waiting for opponent..."
    state = "connecting"

  def leave_online():
    nonlocal online_client, online_rematch_pending, online_returned_to_lobby, lobby_leave_confirm, lobby_leave_selection
    online_rematch_pending = False
    online_returned_to_lobby = False
    lobby_leave_confirm = False
    lobby_leave_selection = 1
    if online_client is not None:
      online_client.close()
      online_client = None

  def cycle_lobby_role():
    nonlocal online_message, lobby_cursor
    if (online_client is None or not online_client.is_owner
        or online_client.phase != "lobby" or not online_client.roster):
      return
    lobby_cursor %= len(online_client.roster)
    member = online_client.roster[lobby_cursor]
    member_id = member.get("id")
    if not isinstance(member_id, int):
      return
    roles = ("spectator", "1P", "2P")
    current_role = member.get("room_role", "spectator")
    next_role = roles[(roles.index(current_role) + 1) % len(roles)] if current_role in roles else "1P"
    try:
      online_client.set_member_role(member_id, next_role)
      online_message = ""
    except OSError as exc:
      online_message = f"Role update failed: {exc}"

  def start_lobby_match():
    nonlocal online_message
    if (online_client is None or not online_client.is_owner
        or online_client.phase != "lobby"):
      return
    roles = {member.get("room_role"): member.get("id")
             for member in online_client.roster}
    member_ids = [roles.get("1P"), roles.get("2P")]
    if not all(isinstance(member_id, int) for member_id in member_ids):
      online_message = ("1Pと2Pを1人ずつ設定してください。" if use_jp
                        else "Assign one participant to 1P and one to 2P.")
      return
    try:
      online_client.select_players(member_ids)
    except OSError as exc:
      online_message = f"Starting skill selection failed: {exc}"

  def submit_online_team():
    nonlocal online_message
    if online_client is None or online_client.role != "team_select":
      return
    setup_ready[0] = len(teams[0]) == 3 and team_is_valid(teams[0])
    if not setup_ready[0]:
      return
    try:
      online_client.submit_team(teams[0])
    except OSError as exc:
      setup_ready[0] = False
      online_message = f"Skill selection failed: {exc}"

  def back_to_title():
    nonlocal state, menu_stage, menu_cursor
    leave_online()
    state = "title"
    menu_stage, menu_cursor = "mode", 0

  def menu_choices():
    if menu_stage == "mode":
      return ("固定スキルモード", "カードモード", "ダブルスモード") if use_jp else ("Fixed skills", "Card mode", "Doubles")
    if menu_stage == "opponent":
      choices = ("対人戦", "CPU戦", "オンライン対戦") if use_jp and fixed_mode and not doubles_mode else (("対人戦", "CPU戦") if use_jp else (("Human", "CPU", "Online") if fixed_mode and not doubles_mode else ("Human", "CPU")))
    elif menu_stage == "level":
      choices = ("Lv1  初心者向け", "Lv2  やさしい", "Lv3  ふつう", "Lv4  強い") if use_jp else ("Lv1  Beginner", "Lv2  Easy", "Lv3  Normal", "Lv4  Strong")
    elif menu_stage == "cpu_team":
      choices = ("おすすめ構成", "CPUカスタム") if use_jp else ("Recommended team", "Customize CPU")
    else:
      choices = tuple(f"{('基礎1', '基礎2', '特殊')[i] if use_jp else ('Basic 1', 'Basic 2', 'Special')[i]}:  < {skill} >" for i, skill in enumerate(cpu_team)) + (("決定" if use_jp else "Confirm"),)
    return choices

  def proceed_to_setup():
    nonlocal state, setup_player, setup_slot, setup_slots, setup_ready, p1, p2, ball, winner, show_help_in_game, doubles_cpu_teams
    if doubles_mode:
      doubles_cpu_teams = [list(cpu_team) for _ in range(4)]
    if fixed_mode or doubles_mode:
      setup_player, setup_slot, setup_slots = 0, 0, [0, 0]
      setup_ready = [False, False]
      state = "setup"
    else:
      p1, p2, ball = create_game()
      winner, show_help_in_game, state = None, False, "playing"

  def menu_confirm():
    nonlocal menu_stage, menu_cursor, fixed_mode, doubles_mode, p2_is_cpu, online_mode, cpu_level, cpu_team, state, room_menu_selection, doubles_assignments
    if menu_stage == "mode":
      fixed_mode, doubles_mode = menu_cursor == 0, menu_cursor == 2
      menu_stage = "opponent"
    elif menu_stage == "opponent":
      p2_is_cpu = menu_cursor == 1
      online_mode = menu_cursor == 2
      if online_mode:
        room_menu_selection, state = 0, "room_menu"
      elif p2_is_cpu:
        if doubles_mode:
          doubles_assignments = ["1P", "CPU", "CPU", "CPU"]
        menu_stage = "level"
      else:
        if doubles_mode:
          doubles_assignments = ["1P", "CPU", "2P", "CPU"]
        proceed_to_setup()
    elif menu_stage == "level":
      cpu_level = menu_cursor + 1
      if fixed_mode or doubles_mode:
        menu_stage = "cpu_team"
      else:
        proceed_to_setup()
    elif menu_stage == "cpu_team":
      if menu_cursor == 0:
        cpu_team = ["Power", "Rainbless", "Giant"]
        proceed_to_setup()
      else:
        menu_stage = "cpu_custom"
    elif menu_cursor < 3:
      cpu_team[menu_cursor] = CHARACTERS[(CHARACTERS.index(cpu_team[menu_cursor]) + 1) % len(CHARACTERS)]
      return
    elif team_is_valid(cpu_team):
      proceed_to_setup()
    else:
      return
    menu_cursor = 0

  def menu_back():
    nonlocal menu_stage, menu_cursor
    menu_stage = {"opponent": "mode", "level": "opponent", "cpu_team": "level", "cpu_custom": "cpu_team"}.get(menu_stage, "mode")
    menu_cursor = 0

  def back_one_step():
    nonlocal state, menu_stage, menu_cursor, setup_ready
    if state == "title":
      menu_back()
    elif state == "options":
      state = options_return
    elif state == "pairing":
      state = pairing_return
    elif state == "room_code":
      state = "room_menu"
    elif state == "room_menu":
      state, menu_stage, menu_cursor = "title", "opponent", 0
    elif state in ("connecting", "room_lobby") or (state == "setup" and online_client is not None):
      leave_online()
      state = "room_menu"
    elif state == "setup":
      setup_ready = [False, False]
      state, menu_cursor = "title", 0
    elif state == "paused" and online_client is not None:
      leave_online()
      state = "room_menu"
    elif state in ("paused", "gameover"):
      if online_client is not None:
        leave_online()
        state = "room_menu"
      elif fixed_mode or doubles_mode:
        proceed_to_setup()
      else:
        state, menu_stage, menu_cursor = "title", ("level" if p2_is_cpu else "opponent"), 0
    elif state == "doubles_setup":
      state, menu_stage, menu_cursor = "title", "opponent", 0

  def activate_pause_choice():
    nonlocal state, pairing_return, p1, p2, ball, winner
    if pause_selection == 0:
      state = "playing"
    elif online_client is None and pause_selection == 1:
      p1, p2, ball = create_game()
      winner, state = None, "playing"
    elif pause_selection == (1 if online_client is not None else 2):
      pairing_return, state = "paused", "pairing"
      controllers.begin_assignment()
    elif pause_selection == (2 if online_client is not None else 3):
      back_one_step()
    else:
      back_to_title()

  def activate_gameover_choice():
    nonlocal p1, p2, ball, winner, state
    if gameover_selection == 0:
      p1, p2, ball = create_game()
      winner, state = None, "playing"
    elif gameover_selection in (1, 2):
      back_one_step()
    else:
      back_to_title()

  def current_online_gameover_choices():
    disconnected = (
        online_client is None
        or winner == "Server disconnected"
        or time.monotonic() - online_client.last_received > 5.0
    )
    roster = online_client.roster if online_client is not None else []
    is_owner = bool(online_client is not None and online_client.is_owner)
    return disconnected, online_gameover_choices(is_owner, roster, disconnected, use_jp)

  def activate_online_gameover_choice():
    nonlocal gameover_selection, online_rematch_pending, online_returned_to_lobby, online_message, winner, state
    if online_client is None:
      return
    _, choices = current_online_gameover_choices()
    gameover_selection = min(gameover_selection, len(choices) - 1)
    action, _ = choices[gameover_selection]
    if action == "rematch":
      if online_client.phase == "lobby":
        online_rematch_pending = False
        if online_roster_has_matchup(online_client.roster):
          start_lobby_match()
        else:
          online_message = ("1Pと2Pを1人ずつ設定してください。" if use_jp
                            else "Assign one participant to 1P and one to 2P.")
          online_returned_to_lobby = True
          winner = None
          state = "room_lobby"
      else:
        online_rematch_pending = True
        online_message = "再試合の準備中..." if use_jp else "Preparing rematch..."
    elif action == "lobby":
      online_rematch_pending = False
      online_returned_to_lobby = True
      online_message = ""
      winner = None
      state = "room_lobby"
    else:
      leave_online()
      state = "room_menu"

  def cycle_character(player_index, slot_index, direction):
    team = teams[player_index]
    index = CHARACTERS.index(team[slot_index])
    team[slot_index] = CHARACTERS[(index + direction) % len(CHARACTERS)]

  def cycle_doubles_assignment(index, direction):
    cycle_doubles_roles(doubles_assignments, index, direction)

  p1, p2, ball = create_game()
  state = "username"
  winner = None
  gameover_selection = 0
  pause_selection = 0
  options_selection = 0
  options_return = "title"
  pairing_return = "title"

  running = True
  frame_time_samples = deque(maxlen=180)
  frame_metrics = None
  next_frame_metrics_update = 0.0
  previous_frame_time = time.perf_counter()
  while running:
    clock.tick(FPS)
    frame_started_at = time.perf_counter()
    frame_time_ms = (frame_started_at - previous_frame_time) * 1000.0
    previous_frame_time = frame_started_at
    dt = min(frame_time_ms / 1000.0, 0.05)

    if online_client is not None and state in ("playing", "paused", "gameover"):
      frame_time_samples.append((frame_started_at, frame_time_ms))
      cutoff = frame_started_at - 2.0
      while frame_time_samples and frame_time_samples[0][0] < cutoff:
        frame_time_samples.popleft()
      if frame_started_at >= next_frame_metrics_update:
        frame_metrics = summarize_frame_times(frame_time_samples)
        next_frame_metrics_update = frame_started_at + 0.5
    else:
      frame_time_samples.clear()
      frame_metrics = None
      next_frame_metrics_update = 0.0

    if state == "username" and not text_input_active:
      pygame.key.start_text_input()
      pygame.key.set_text_input_rect(
          pygame.Rect(CENTER_X - 240, HEIGHT // 2 - 15, 480, 56))
      text_input_active = True
    elif state != "username" and text_input_active:
      pygame.key.stop_text_input()
      ime_text = ""
      text_input_active = False

    pairing_events = []
    for event in pygame.event.get():
      if event.type == pygame.QUIT:
        running = False
      elif state == "username" and event.type == pygame.TEXTEDITING:
        ime_text = event.text
      elif state == "username" and event.type == pygame.TEXTINPUT:
        ime_text = ""
        player_name = append_username_text(player_name, event.text, 24)
        player_name_error = ""
      elif (state == "pairing" and event.type == pygame.CONTROLLERBUTTONDOWN
            and event.button in (pygame.CONTROLLER_BUTTON_GUIDE, pygame.CONTROLLER_BUTTON_A)):
        pairing_events.append(
            getattr(event, "instance_id", getattr(event, "which", None)))
      elif event.type == pygame.KEYDOWN:
        if (event.key == pygame.K_TAB
            and state in ("playing", "paused", "title", "setup", "doubles_setup",
                          "gameover", "options", "connecting", "room_menu",
                          "room_code", "room_lobby")):
          if state == "room_lobby" and lobby_leave_confirm:
            continue
          if state == "options":
            state = options_return
          else:
            options_return, options_selection, state = state, 0, "options"
        elif state == "username":
          if ime_text:
            continue
          if event.key == pygame.K_BACKSPACE:
            player_name = player_name[:-1]
            player_name_error = ""
          elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            validated_name, player_name_error = validate_username(player_name, use_jp, 24)
            if not player_name_error:
              player_name = validated_name
              state = "title"
        elif state == "title":
          if event.key in (pygame.K_UP, pygame.K_w):
            menu_cursor = (menu_cursor - 1) % len(menu_choices())
          elif event.key in (pygame.K_DOWN, pygame.K_s):
            menu_cursor = (menu_cursor + 1) % len(menu_choices())
          elif menu_stage == "cpu_custom" and menu_cursor < 3 and event.key in (pygame.K_LEFT, pygame.K_a, pygame.K_RIGHT, pygame.K_d):
            delta = -1 if event.key in (pygame.K_LEFT, pygame.K_a) else 1
            cpu_team[menu_cursor] = CHARACTERS[(CHARACTERS.index(cpu_team[menu_cursor]) + delta) % len(CHARACTERS)]
          elif event.key == pygame.K_ESCAPE:
            menu_back()
          elif event.key in (pygame.K_SPACE, pygame.K_RETURN):
            menu_confirm()

        elif state == "doubles_setup":
          if event.key in (pygame.K_UP, pygame.K_w):
            doubles_cursor = (doubles_cursor - 1) % 4
          elif event.key in (pygame.K_DOWN, pygame.K_s):
            doubles_cursor = (doubles_cursor + 1) % 4
          elif event.key in (pygame.K_LEFT, pygame.K_a):
            cycle_doubles_assignment(doubles_cursor, -1)
          elif event.key in (pygame.K_RIGHT, pygame.K_d):
            cycle_doubles_assignment(doubles_cursor, 1)
          elif event.key == pygame.K_ESCAPE:
            back_one_step()
          elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
            p2_is_cpu = "2P" not in doubles_assignments
            doubles_cpu_teams = [random.sample(CHARACTERS, 3) for _ in range(4)]
            setup_player, setup_slot, setup_slots = 0, 0, [0, 0]
            setup_ready = [False, False]
            state = "setup"

        elif state == "room_menu":
          if event.key in (pygame.K_UP, pygame.K_w):
            room_menu_selection = (room_menu_selection - 1) % 2
          elif event.key in (pygame.K_DOWN, pygame.K_s):
            room_menu_selection = (room_menu_selection + 1) % 2
          elif event.key == pygame.K_ESCAPE:
            back_one_step()
          elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
            room_action = "create" if room_menu_selection == 0 else "join"
            if room_action == "create":
              start_online()
            else:
              room_code = ""
              state = "room_code"

        elif state == "room_code":
          if event.key == pygame.K_ESCAPE:
            state = "room_menu"
          elif event.key == pygame.K_BACKSPACE:
            room_code = room_code[:-1]
          elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            if len(room_code) == 6:
              room_action = "join"
              start_online()
          elif len(room_code) < 6 and event.unicode.upper() in "23456789ABCDEFGHJKLMNPQRSTUVWXYZ":
            room_code += event.unicode.upper()

        elif state == "room_lobby":
          if lobby_leave_confirm:
            if event.key in (pygame.K_LEFT, pygame.K_a, pygame.K_UP, pygame.K_w):
              lobby_leave_selection = (lobby_leave_selection - 1) % 2
            elif event.key in (pygame.K_RIGHT, pygame.K_d, pygame.K_DOWN, pygame.K_s):
              lobby_leave_selection = (lobby_leave_selection + 1) % 2
            elif event.key == pygame.K_ESCAPE:
              lobby_leave_confirm = False
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
              if lobby_leave_selection == 0:
                lobby_leave_confirm = False
                back_one_step()
              else:
                lobby_leave_confirm = False
          elif event.key == pygame.K_ESCAPE:
            lobby_leave_confirm = True
            lobby_leave_selection = 1
          elif online_client and online_client.phase == "lobby":
            if event.key in (pygame.K_UP, pygame.K_w) and online_client.roster:
              lobby_cursor = (lobby_cursor - 1) % len(online_client.roster)
            elif event.key in (pygame.K_DOWN, pygame.K_s) and online_client.roster:
              lobby_cursor = (lobby_cursor + 1) % len(online_client.roster)
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
              cycle_lobby_role()
            elif event.key == pygame.K_SPACE:
              start_lobby_match()

        elif state == "connecting":
          if event.key == pygame.K_ESCAPE:
            back_one_step()

        elif state == "setup":
          if online_mode and setup_ready[0] and event.key != pygame.K_ESCAPE:
            continue
          key_player = 1 if not online_mode and not p2_is_cpu and event.key in (
              pygame.K_i, pygame.K_k, pygame.K_j, pygame.K_l, pygame.K_7) else setup_player
          if not online_mode and not p2_is_cpu and event.key in (pygame.K_w, pygame.K_s, pygame.K_a, pygame.K_d, pygame.K_1):
            key_player = 0
          if event.key in (pygame.K_UP, pygame.K_w, pygame.K_i):
            setup_ready[key_player] = False
            setup_slots[key_player] = max(0, setup_slots[key_player] - 1)
          elif event.key in (pygame.K_DOWN, pygame.K_s, pygame.K_k):
            setup_ready[key_player] = False
            setup_slots[key_player] = min(2, setup_slots[key_player] + 1)
          elif event.key in (pygame.K_LEFT, pygame.K_a, pygame.K_j):
            setup_ready[key_player] = False
            cycle_character(key_player, setup_slots[key_player], -1)
          elif event.key in (pygame.K_RIGHT, pygame.K_d, pygame.K_l):
            setup_ready[key_player] = False
            cycle_character(key_player, setup_slots[key_player], 1)
          elif event.key == pygame.K_TAB and not online_mode and not p2_is_cpu:
            setup_player = 1 - setup_player
          elif event.key == pygame.K_ESCAPE:
            back_one_step()
          elif event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_1, pygame.K_7):
            setup_ready[key_player] = team_is_valid(teams[key_player])
            if setup_ready[key_player] and online_mode:
              submit_online_team()
            elif setup_ready[key_player] and (p2_is_cpu or all(setup_ready)):
              p1, p2, ball = create_game()
              winner = None
              show_help_in_game = False
              state = "playing"
            elif setup_ready[key_player] and event.key in (pygame.K_RETURN, pygame.K_SPACE):
              setup_player = 1 - key_player
          setup_slot = setup_slots[setup_player]

        elif state == "options":
          if event.key in (pygame.K_UP, pygame.K_w):
            options_selection = max(0, options_selection - 1)
          elif event.key in (pygame.K_DOWN, pygame.K_s):
            options_selection = min(3, options_selection + 1)
          elif event.key == pygame.K_ESCAPE:
            state = options_return
          elif event.key == pygame.K_RETURN:
            if options_selection == 0:
              pairing_return, state = "options", "pairing"
              controllers.begin_assignment()
            elif options_selection == 1:
              key_config.enter()
              state = "keybinds"
            elif options_selection == 2:
              back_one_step()
            else:
              back_to_title()

        elif state == "keybinds":
          if key_config.handle_keydown(event.key) == "back":
            state = "options"

        elif state == "pairing":
          if event.key in (pygame.K_ESCAPE, pygame.K_RETURN):
            state = pairing_return

        elif state == "playing":
          if event.key == pygame.K_SPACE and online_client is None:
            show_help_in_game = not show_help_in_game
          elif event.key == pygame.K_ESCAPE:
            p1, p2, ball = create_game()
            show_help_in_game = False
            back_to_title()
          elif not show_help_in_game and online_client is None:
            for player in (p1, p2, *extra_players):
              if not player.is_cpu:
                for idx, k in enumerate(player.skill_keys):
                  if event.key == k:
                    player.use_skill(idx, ball)

        elif state == "paused":
          if event.key in (pygame.K_UP, pygame.K_w):
            pause_selection = max(0, pause_selection - 1)
          elif event.key in (pygame.K_DOWN, pygame.K_s):
            pause_selection = min(
                3 if online_client is not None else 4, pause_selection + 1)
          elif event.key in (pygame.K_ESCAPE, pygame.K_SPACE):
            state = "playing"
          elif event.key == pygame.K_RETURN:
            activate_pause_choice()

        elif state == "gameover":
          if online_client is not None:
            _, choices = current_online_gameover_choices()
            gameover_selection = min(gameover_selection, len(choices) - 1)
            if event.key in (pygame.K_UP, pygame.K_w):
              gameover_selection = (gameover_selection - 1) % len(choices)
            elif event.key in (pygame.K_DOWN, pygame.K_s):
              gameover_selection = (gameover_selection + 1) % len(choices)
            elif time.monotonic() - online_gameover_entered_at >= 0.4:
              if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                activate_online_gameover_choice()
              elif event.key == pygame.K_ESCAPE:
                leave_online()
                state = "room_menu"
          elif event.key in (pygame.K_UP, pygame.K_w):
            gameover_selection = max(0, gameover_selection - 1)
          elif event.key in (pygame.K_DOWN, pygame.K_s):
            gameover_selection = min(3, gameover_selection + 1)
          elif event.key == pygame.K_RETURN:
            activate_gameover_choice()
          elif event.key == pygame.K_r:
            p1, p2, ball = create_game()
            winner = None
            state = "playing"
          elif event.key in (pygame.K_SPACE, pygame.K_ESCAPE):
            back_one_step()
    inputs = controllers.poll()
    sticks = [(0.0, 0.0), (0.0, 0.0)]
    if state == "pairing":
      for device_id in pairing_events:
        if device_id in inputs:
          controllers.assign(device_id)
      for device_id, data in inputs.items():
        if data["guide_edge"] or data["confirm_edge"]:
          controllers.assign(device_id)
        if data["options_edge"] or data["skill_edges"][2]:
          back_one_step()
          break
    else:
      for player_index, device_id in enumerate(controllers.assignments):
        if device_id not in inputs:
          continue
        data = inputs[device_id]
        sticks[player_index] = data["stick"]
        direction = data["vertical_edge"]
        repeated = data["vertical_repeated"]
        horizontal = data["horizontal_edge"]
        original_state = state
        if state == "username":
          continue
        if (data["skill_edges"][2] and state != "playing"
            and not (state == "keybinds"
                     and key_config.controller_waiting[player_index])):
          if state == "paused":
            state = "playing"
          elif state == "room_lobby":
            if lobby_leave_confirm:
              lobby_leave_confirm = False
            else:
              lobby_leave_confirm = True
              lobby_leave_selection = 1
          elif state == "gameover" and online_client is not None and time.monotonic() - online_gameover_entered_at < 0.4:
            pass
          else:
            back_one_step()
        elif data["options_edge"] and state in ("playing", "paused", "title", "setup", "doubles_setup", "gameover", "options", "connecting", "room_menu", "room_code", "room_lobby"):
          if state == "room_lobby" and lobby_leave_confirm:
            continue
          if state == "playing":
            show_help_in_game = False
            pause_selection, state = 0, "paused"
          elif state == "paused":
            state = "playing"
          elif state == "options":
            state = options_return
          else:
            options_return, options_selection, state = state, 0, "options"
        elif state == "options":
          if direction:
            options_selection = move_menu_cursor(options_selection, 4, direction, repeated)
          if data["confirm_edge"]:
            if options_selection == 0:
              pairing_return, state = "options", "pairing"
              controllers.begin_assignment()
            elif options_selection == 1:
              key_config.enter()
              state = "keybinds"
            elif options_selection == 2:
              back_one_step()
            else:
              back_to_title()
        elif state == "keybinds":
          if key_config.handle_controller_input(
              player_index, device_id, data, direction, repeated,
              move_menu_cursor) == "back":
            state = "options"
        elif state == "paused":
          if direction:
            pause_selection = move_menu_cursor(pause_selection, 4 if online_client is not None else 5, direction, repeated)
          if data["confirm_edge"]:
            activate_pause_choice()
        elif state == "gameover":
          if online_client is not None:
            _, choices = current_online_gameover_choices()
            gameover_selection = min(gameover_selection, len(choices) - 1)
            if direction:
              gameover_selection = move_menu_cursor(gameover_selection, len(choices), direction, repeated)
            if data["confirm_edge"] and time.monotonic() - online_gameover_entered_at >= 0.4:
              activate_online_gameover_choice()
          else:
            if direction:
              gameover_selection = move_menu_cursor(gameover_selection, 4, direction, repeated)
            if data["confirm_edge"]:
              activate_gameover_choice()
        elif state == "doubles_setup":
          if direction:
            doubles_cursor = move_menu_cursor(doubles_cursor, 4, direction, repeated)
          if horizontal:
            cycle_doubles_assignment(doubles_cursor, horizontal)
          if data["confirm_edge"]:
            p2_is_cpu = "2P" not in doubles_assignments
            doubles_cpu_teams = [random.sample(CHARACTERS, 3) for _ in range(4)]
            setup_player, setup_slot, setup_slots = 0, 0, [0, 0]
            setup_ready = [False, False]
            state = "setup"
        elif state == "room_menu":
          if direction:
            room_menu_selection = move_menu_cursor(room_menu_selection, 2, direction, repeated)
          if data["confirm_edge"]:
            room_action = "create" if room_menu_selection == 0 else "join"
            if room_action == "create":
              start_online()
            else:
              room_code = ""
              state = "room_code"
        elif state == "room_lobby":
          if lobby_leave_confirm:
            if direction or horizontal:
              lobby_leave_selection = move_menu_cursor(
                  lobby_leave_selection, 2, direction or horizontal, repeated)
            if data["confirm_edge"]:
              if lobby_leave_selection == 0:
                lobby_leave_confirm = False
                back_one_step()
              else:
                lobby_leave_confirm = False
          elif online_client and online_client.phase == "lobby" and online_client.roster and direction:
            lobby_cursor = move_menu_cursor(lobby_cursor, len(online_client.roster), direction, repeated)
          elif online_client and online_client.phase == "lobby" and data["confirm_edge"]:
            cycle_lobby_role()
          elif online_client and online_client.phase == "lobby" and data["skill_edges"][0]:
            start_lobby_match()
        elif state == "setup":
          if online_mode and setup_ready[0]:
            continue
          if player_index == 1 and (online_mode or p2_is_cpu):
            continue
          edit_player = (setup_player if player_index == 0 and not online_mode and not p2_is_cpu
                         and controllers.assignments[1] is None else player_index)
          if direction or horizontal:
            next_slot = move_menu_cursor(setup_slots[edit_player], 3, direction, repeated)
            if next_slot != setup_slots[edit_player] or horizontal:
              setup_ready[edit_player] = False
            setup_slots[edit_player] = next_slot
            if horizontal:
              cycle_character(edit_player, setup_slots[edit_player], horizontal)
          if data["skill_edges"][0] and not online_mode and not p2_is_cpu and controllers.assignments[1] is None:
            setup_player = 1 - setup_player
          elif data["confirm_edge"]:
            setup_ready[edit_player] = team_is_valid(teams[edit_player])
            if setup_ready[edit_player] and online_mode:
              submit_online_team()
            elif setup_ready[edit_player] and (p2_is_cpu or all(setup_ready)):
              p1, p2, ball = create_game()
              winner = None
              show_help_in_game = False
              state = "playing"
          setup_slot = setup_slots[setup_player]
        elif state == "title":
          if direction:
            menu_cursor = move_menu_cursor(menu_cursor, len(menu_choices()), direction, repeated)
          if menu_stage == "cpu_custom" and menu_cursor < 3 and horizontal:
            cpu_team[menu_cursor] = CHARACTERS[(CHARACTERS.index(cpu_team[menu_cursor]) + horizontal) % len(CHARACTERS)]
          if data["confirm_edge"]:
            menu_confirm()
        elif state == "playing" and not show_help_in_game and online_client is None:
          player = (next((p for p in (p1, p2, *extra_players) if p.control_id == player_index + 1), None)
                    if doubles_mode else (p1 if player_index == 0 else p2))
          if player is not None and not player.is_cpu:
            for idx, pressed in enumerate(key_config.controller_action_edges(device_id, data)):
              if pressed:
                player.use_skill(idx, ball)
        if state != original_state:
          break

    mouse_canvas_pos = None
    if state == "playing" and not show_help_in_game and pygame.mouse.get_pressed()[0]:
      display_width, display_height = pygame.display.get_surface().get_size()
      if display_width > 0 and display_height > 0:
        mouse_scale = min(display_width / WIDTH, display_height / HEIGHT)
        mouse_width = round(WIDTH * mouse_scale)
        mouse_height = round(HEIGHT * mouse_scale)
        mouse_left = (display_width - mouse_width) / 2
        mouse_top = (display_height - mouse_height) / 2
        mouse_x, mouse_y = pygame.mouse.get_pos()
        mouse_canvas_pos = (
            (mouse_x - mouse_left) / mouse_scale,
            (mouse_y - mouse_top) / mouse_scale,
        )

    if state in ("username", "title", "setup", "doubles_setup", "connecting", "room_menu", "room_code", "room_lobby"):
      set_game_canvas(False)
    elif state in ("playing", "paused", "gameover"):
      set_game_canvas(
          doubles_mode and online_client is None and len(extra_players) == 2)

    if online_client is not None:
      try:
        packet = online_client.poll()
        if packet and packet.get("type") == "status":
          if packet.get("mode") != "fixed":
            raise ValueError(
                "Server does not support fixed skills; update server.py and main.py")
          online_message = packet.get("message", "")
          if online_client.phase == "lobby":
            if (state != "room_lobby"
                or online_client.phase_changed_from == "team_select"):
              setup_ready = [False, False]
            lobby_cursor = min(lobby_cursor, max(
                0, len(online_client.roster) - 1))
            if state == "gameover" and online_rematch_pending:
              online_rematch_pending = False
              if online_roster_has_matchup(online_client.roster):
                start_lobby_match()
              else:
                online_message = ("1Pと2Pを1人ずつ設定してください。" if use_jp
                                  else "Assign one participant to 1P and one to 2P.")
                online_returned_to_lobby = True
                winner = None
                state = "room_lobby"
            elif state != "gameover":
              state = "room_lobby"
              winner = None
          elif online_client.phase == "team_select":
            online_rematch_pending = False
            online_returned_to_lobby = False
            lobby_leave_confirm = False
            if online_client.role == "team_select":
              if state != "setup":
                setup_player, setup_slot = 0, 0
                setup_slots = [0, 0]
                setup_ready = [False, False]
              state = "setup"
            else:
              state = "room_lobby"
          elif online_client.phase == "playing" and state in ("connecting", "room_lobby", "setup", "gameover"):
            online_rematch_pending = False
            online_returned_to_lobby = False
            lobby_leave_confirm = False
            state = "playing"
            winner = None
          elif online_client.phase == "finished":
            if state != "gameover" and not online_returned_to_lobby:
              winner = online_client.last_result or "Match finished"
              gameover_selection = 0
              online_rematch_pending = False
              online_gameover_entered_at = time.monotonic()
              state = "gameover"
        elif packet and packet.get("type") == "error":
          if packet.get("code") == "INVALID_PHASE" and state in ("playing", "paused", "gameover"):
            pass
          else:
            online_message = packet.get("message", "Online error")
            if state not in ("room_lobby", "setup", "gameover"):
              back_to_title()
        elif packet and packet.get("type") == "snapshot":
          snapshot = packet.get("state", {})
          if (isinstance(snapshot, dict) and isinstance(snapshot.get("players"), list)
                  and len(snapshot["players"]) == 2 and isinstance(snapshot.get("ball"), dict)):
            if snapshot.get("mode") != "fixed":
              raise ValueError(
                  "Server does not support fixed skills; update server.py and main.py")
            online_stock_limit = max(
                1, min(MAX_SMASH_STOCK, int(snapshot.get("max_smash_stock", 1))))
            old_curve = ball.curve_rate
            apply_online_snapshot((p1, p2), ball, snapshot)
            if online_client.pid in (1, 2):
              local_player = p1 if online_client.pid == 1 else p2
              # スナップショット時点のサーバー確認済み位置を描画補正の基準として保存
              online_client.server_confirmed_x = local_player.x
              online_client.server_confirmed_y = local_player.y
              for _, input_x, input_y, input_dt in online_client.pending_inputs:
                predict_online_player(
                    local_player, (input_x, input_y), input_dt)
              # 再生後の位置差から実際の予測移動速度を計算
              if online_client.pending_inputs:
                total_dt = sum(item[3] for item in online_client.pending_inputs)
                if total_dt > 0:
                  online_client.player_lead_dt = total_dt
                else:
                  online_client.player_lead_dt = 0.0
              else:
                online_client.player_lead_dt = 0.0
            if "spin_elapsed" not in snapshot["ball"] and (not ball.curve_rate or not old_curve):
              ball.spin_elapsed = 0.0
            match_elapsed = ball.elapsed
            online_message = ""
            if not snapshot.get("winner") and state in ("connecting", "room_lobby", "setup", "gameover"):
              online_rematch_pending = False
              online_returned_to_lobby = False
              state = "playing"
              winner = None
            if snapshot.get("winner") and state in ("playing", "paused"):
              winner = snapshot["winner"]
              gameover_selection = 0
              online_rematch_pending = False
              online_returned_to_lobby = False
              online_gameover_entered_at = time.monotonic()
              state = "gameover"
        if online_client is not None:
          online_client.phase_changed_from = None
          if state in ("connecting", "room_lobby", "setup") and time.monotonic() - online_client.last_received > 5.0:
            online_message = "Server not responding. Check address and UDP port."
          elif state in ("playing", "paused") and time.monotonic() - online_client.last_received > 5.0:
            winner = "Server disconnected"
            gameover_selection = 0
            online_rematch_pending = False
            online_gameover_entered_at = time.monotonic()
            state = "gameover"
          ball.spin_elapsed += dt if ball.curve_rate else 0.0
          if state == "playing":
            if online_client.role == "player":
              keys = pygame.key.get_pressed()
              move = (float(keys[pygame.K_d] - keys[pygame.K_a]) + sticks[0][0],
                      float(keys[pygame.K_s] - keys[pygame.K_w]) + sticks[0][1])
              local_player = p1 if online_client.pid == 1 else p2
              mouse_controlled = mouse_canvas_pos is not None
              if mouse_controlled:
                move = mouse_move_input(
                    (local_player.x, local_player.y), mouse_canvas_pos)
              else:
                length = math.hypot(*move)
                if length > 1.0:
                  move = (move[0] / length, move[1] / length)
              skills = [i for i, key in enumerate(key_config.keyboard_skill_keys) if keys[key]]
              local_controller = inputs.get(controllers.assignments[0])
              if local_controller:
                skills.extend(i for i, down in enumerate(key_config.controller_actions_down(
                    controllers.assignments[0], local_controller)) if down)
              online_client.send_input(move, skills, dt)
              if local_player.dash_timer > 0:
                pass  # ダッシュ中はサーバーが位置を管理
              else:
                predict_online_player(local_player, move, dt)
            else:
              online_client.send_input((0, 0), [], dt)
          elif state != "gameover" or winner != "Server disconnected":
            online_client.send_input((0, 0), [], dt)
        if (online_client.phase == "playing"
                and state in ("playing", "paused")):
          local_pid = online_client.pid if online_client.role == "player" else None
          online_client.update_interpolation_delay(dt)
          # pending_inputs の合計時間分だけローカルプレイヤーは先行予測されている。
          # ボールの補間 tick をその分だけ未来へずらし、プレイヤーとボールの
          # 時間軸のずれを補正してすり抜けを防ぐ。
          player_lead_dt = sum(item[3] for item in online_client.pending_inputs)
          player_lead_ticks = player_lead_dt * SNAPSHOT_TICK_RATE
          interpolate_online_state(
              (p1, p2), ball, online_client.snapshot_history, local_pid,
              time.monotonic(), online_client.interpolation_delay_ticks,
              player_lead_ticks)
      except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        online_message = f"Connection error: {exc}"
        leave_online()
        state = "title"

    if state == "playing" and not show_help_in_game and online_client is None:
      match_elapsed += dt
      keys = pygame.key.get_pressed()
      if doubles_mode:
        p1.update_shields(dt)
        p2.update_shields(dt)
        for player in (p1, p2, *extra_players):
          player_stick = sticks[player.control_id -
                                1] if player.control_id else (0.0, 0.0)
          mouse_move = (mouse_move_input((player.x, player.y), mouse_canvas_pos)
                        if mouse_canvas_pos is not None and player.control_id == 1 else None)
          player.update(dt, keys, ball, player_stick, move_override=mouse_move)
      else:
        mouse_move = (mouse_move_input((p1.x, p1.y), mouse_canvas_pos)
                      if mouse_canvas_pos is not None else None)
        p1.update(dt, keys, ball, sticks[0], move_override=mouse_move)
        p2.update(dt, keys, ball, sticks[1])
      ball.update(dt, p1, p2, extra_players)

      winner_pid = determine_winner(p1, p2)
      if winner_pid is not None:
        if doubles_mode:
          winner = "RED TEAM WIN!" if winner_pid == 2 else "BLUE TEAM WIN!"
        elif winner_pid == 2 and p2.is_cpu:
          winner = "2P (CPU) WIN!"
        else:
          winner = f"{winner_pid}P WIN!"
        gameover_selection = 0
        state = "gameover"

    if online_client is not None or state != "playing":
      ball.advance_damage_popups(dt)

    # ==========================================
    # 描画処理
    # ==========================================
    screen.fill(BLACK)

    pygame.draw.rect(screen, DARK_GRAY, (FIELD_LEFT, FIELD_TOP,
                     FIELD_RIGHT - FIELD_LEFT, FIELD_BOTTOM - FIELD_TOP))
    pygame.draw.rect(screen, WHITE, (FIELD_LEFT, FIELD_TOP,
                     FIELD_RIGHT - FIELD_LEFT, FIELD_BOTTOM - FIELD_TOP), 2)
    for x in (LEFT_MOVE_LIMIT, RIGHT_MOVE_LIMIT):
      pygame.draw.line(screen, GRAY, (x, FIELD_TOP), (x, FIELD_BOTTOM), 2)

    pygame.draw.rect(screen, BLUE, (FIELD_LEFT - 18,
                     FIELD_TOP, 18, FIELD_BOTTOM - FIELD_TOP))
    pygame.draw.rect(screen, RED, (FIELD_RIGHT, FIELD_TOP,
                     18, FIELD_BOTTOM - FIELD_TOP))

    for p in (p1, p2, *extra_players):
      if p.haste_warp_trail is not None:
        x1, y1, x2, y2, remaining = p.haste_warp_trail
        opacity = max(0.0, min(1.0, remaining / HASTE_WARP_TRAIL_DURATION))
        effect = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        pygame.draw.line(effect, (200, 140, 255, round(100 * opacity)),
                         (round(x1), round(y1)), (round(x2), round(y2)), max(1, round(7 * p.scale)))
        for index in range(6):
          fraction = index / 5
          center = (round(x1 + (x2 - x1) * fraction), round(y1 + (y2 - y1) * fraction))
          pygame.draw.circle(effect, (215, 175, 255, round((55 + 65 * fraction) * opacity)),
                             center, max(2, round(p.core_radius * (0.65 + 0.35 * fraction))))
        screen.blit(effect, (0, 0))
      if p.haste_rift is not None:
        rift_x, rift_y = p.haste_rift
        rift_rect = pygame.Rect(round(rift_x - 12 * p.scale), round(rift_y - 29 * p.scale),
                                round(24 * p.scale), round(58 * p.scale))
        pygame.draw.ellipse(screen, (130, 65, 205), rift_rect, 3)
        pygame.draw.line(screen, (225, 190, 255), rift_rect.midtop, rift_rect.midbottom, 2)
      if p.haste_slash is not None:
        slash_x, slash_y, remaining = p.haste_slash[:3]
        slash_scale = p.scale * haste_slash_size(remaining)
        direction = 1 if p.side == 1 else -1
        outer_left, outer_right, inner_left, inner_right = [], [], [], []
        for step in range(25):
          fraction = -1.0 + step / 12.0
          x = slash_x + direction * slash_scale * (HASTE_SLASH_TIP_OFFSET - HASTE_SLASH_CURVE * fraction * fraction)
          y = slash_y + fraction * HASTE_SLASH_HALF_HEIGHT * slash_scale
          dx = -2 * direction * HASTE_SLASH_CURVE * fraction
          dy = HASTE_SLASH_HALF_HEIGHT
          length = math.hypot(dx, dy)
          nx, ny = dy / length, -dx / length
          width = 7 * slash_scale * (1 - abs(fraction) ** 1.5)
          for left, right, half_width in ((outer_left, outer_right, width),
                                          (inner_left, inner_right, width * 0.3)):
            left.append((round(x + nx * half_width), round(y + ny * half_width)))
            right.append((round(x - nx * half_width), round(y - ny * half_width)))
        pygame.draw.polygon(screen, (180, 95, 245), outer_left + outer_right[::-1])
        pygame.draw.polygon(screen, (245, 225, 255), inner_left + inner_right[::-1])
      
      # オンライン時、ローカルプレイヤーの描画位置を補正
      # サーバー確認済み位置へ向けてスムージングしながら近づけることで、
      # ボールとの時間軸ずれを軽減しつつ動き始めの急変も防ぐ
      draw_x, draw_y = p.x, p.y
      if (online_client is not None and online_client.role == "player"
          and online_client.pid in (1, 2) and p.pid == online_client.pid
          and hasattr(online_client, 'server_confirmed_x')):
        # サーバー確認済み位置と予測位置の中間を描画位置とする
        # alpha=0: サーバー位置のまま（ずれ最小・入力遅延感あり）
        # alpha=1: 予測位置のまま（入力遅延なし・すり抜けあり）
        # 0.5 付近が両者のバランス点
        alpha = 0.5
        draw_x = online_client.server_confirmed_x + (p.x - online_client.server_confirmed_x) * alpha
        draw_y = online_client.server_confirmed_y + (p.y - online_client.server_confirmed_y) * alpha

      pos = (int(draw_x), int(draw_y))
      draw_special_effect(screen, p, match_elapsed)
      if p.dash_timer > 0:
        trail = pygame.Surface(
            (p.core_radius * 2 + 4, p.core_radius * 2 + 4), pygame.SRCALPHA)
        for distance, alpha in ((32, 35), (20, 65), (9, 95)):
          trail.fill((0, 0, 0, 0))
          pygame.draw.circle(trail, (*p.color, alpha),
                             (p.core_radius + 2, p.core_radius + 2), p.core_radius)
          trail_x = pos[0] - p.dash_direction[0] * distance - p.core_radius - 2
          trail_y = pos[1] - p.dash_direction[1] * distance - p.core_radius - 2
          screen.blit(trail, (round(trail_x), round(trail_y)))
      aura = pygame.Surface(
          (p.radius * 2 + 2, p.radius * 2 + 2), pygame.SRCALPHA)
      aura_color = GRAY if p.is_broken else p.color
      pygame.draw.circle(aura, (*aura_color, 105),
                         (p.radius + 1, p.radius + 1), p.radius)
      pygame.draw.circle(aura, (*aura_color, 245),
                         (p.radius + 1, p.radius + 1), p.radius, 1)
      screen.blit(aura, (pos[0] - p.radius - 1, pos[1] - p.radius - 1))
      if p.img:
        rect = p.img.get_rect(center=pos)
        screen.blit(p.img, rect)
      else:
        draw_col = GRAY if p.is_broken else p.color
        pygame.draw.circle(screen, draw_col, pos, p.core_radius)
        pygame.draw.circle(screen, WHITE, pos, p.core_radius, 2)

      if doubles_mode and not online_mode:
        role = doubles_player_label(p)
        label = font_s.render(role, True, WHITE)
        screen.blit(label, label.get_rect(
            center=(pos[0], pos[1] - p.radius - 14)))
        draw_doubles_stamina(screen, p)

      if p.is_broken:
        txt = font_s.render(f"BREAK {p.break_timer:.1f}s", True, YELLOW)
        screen.blit(txt, (pos[0] - txt.get_width() // 2, pos[1] - 45))
      else:
        if p.power_timer > 0:
          pygame.draw.circle(screen, RED, pos, p.radius + 5, 2)
        if p.speed_timer > 0:
          pygame.draw.circle(screen, CYAN, pos, p.radius + 9, 2)
        if p.haste_mag_timer > 0:
          pygame.draw.circle(screen, SKILL_COLORS["Haste"], pos, p.radius + 13, 2)

    b_pos = (int(ball.x), int(ball.y))
    if ball.haste_strength() > 0:
      pygame.draw.circle(screen, SKILL_COLORS["Haste"], b_pos, ball.radius + 9, 3)
    draw_power_ball_effect(
        screen, ball, (p1, p2, *extra_players), match_elapsed)
    if ball.curve_rate:
      # Two rotating streaks and arrowheads show spin without recoloring the ball.
      direction = 1 if ball.curve_rate > 0 else -1
      intensity = min(1.0, abs(ball.curve_rate) / 0.9)
      phase = direction * ball.spin_elapsed * (4.0 + 5.0 * intensity)
      orbit = ball.radius + 12
      margin = orbit + 12
      effect = pygame.Surface((margin * 2 + 1, margin * 2 + 1), pygame.SRCALPHA)
      for streak in range(2):
        head_angle = phase + streak * math.pi
        for segment in range(10):
          start_angle = head_angle - direction * (10 - segment) * 0.12
          end_angle = head_angle - direction * (9 - segment) * 0.12
          start = (round(margin + orbit * math.cos(start_angle)),
                   round(margin + orbit * math.sin(start_angle)))
          end = (round(margin + orbit * math.cos(end_angle)),
                 round(margin + orbit * math.sin(end_angle)))
          alpha = int((35 + segment * 19) * (0.55 + 0.45 * intensity))
          pygame.draw.line(effect, (150, 230, 255, alpha),
                           start, end, 2 + int(intensity > 0.55))
        head = (margin + orbit * math.cos(head_angle),
                margin + orbit * math.sin(head_angle))
        tangent = (-math.sin(head_angle) * direction,
                   math.cos(head_angle) * direction)
        normal = (math.cos(head_angle), math.sin(head_angle))
        tip = (head[0] + tangent[0] * 5, head[1] + tangent[1] * 5)
        for side in (-1, 1):
          wing = (head[0] - tangent[0] * 3 + normal[0] * side * 4,
                  head[1] - tangent[1] * 3 + normal[1] * side * 4)
          pygame.draw.line(effect, (225, 250, 255, 230), tip, wing, 2)
      screen.blit(effect, (b_pos[0] - margin, b_pos[1] - margin))
    if ball.is_smashed:
      if ball.smash_img:
        rect = ball.smash_img.get_rect(center=b_pos)
        screen.blit(ball.smash_img, rect)
      elif ball.img:
        rect = ball.img.get_rect(center=b_pos)
        screen.blit(ball.img, rect)
        pygame.draw.circle(screen, RED, b_pos, ball.radius + 4, 3)
      else:
        pygame.draw.circle(screen, YELLOW, b_pos, ball.radius)
        pygame.draw.circle(screen, RED, b_pos, ball.radius + 4, 3)
    else:
      if ball.img:
        rect = ball.img.get_rect(center=b_pos)
        screen.blit(ball.img, rect)
      else:
        pygame.draw.circle(screen, WHITE, b_pos, ball.radius)

    draw_booom_bomb(screen, ball, match_elapsed, font_s)
    draw_booom_blast(screen, ball.booom_blast)

    # 上部UI
    def draw_player_hud(p, base_x, align_right=False):
      bar_w = 260
      bx = base_x - bar_w if align_right else base_x
      accent = BLUE if p.side == 1 else RED
      panel = pygame.Rect(bx - 12, 10, bar_w + 24, 82)
      pygame.draw.rect(screen, PANEL_BG, panel, border_radius=9)
      pygame.draw.rect(screen, accent, panel, 1, border_radius=9)
      countdown = corrosion_countdown(ball.zone_hold_time[p.side - 1])
      if countdown is not None and p.corrosion_flash <= 0:
        warning = font_m.render(f"CORROSION IN {countdown}", True, (255, 195, 80))
        screen.blit(warning, warning.get_rect(center=(bx + bar_w // 2, 105)))
      if p.corrosion_flash > 0:
        pygame.draw.rect(screen, (255, 65, 75), panel.inflate(6, 6), 3, border_radius=10)
        alert = font_m.render("CORROSION!", True, (255, 105, 115))
        alert_x = bx + bar_w // 2
        screen.blit(alert, alert.get_rect(center=(alert_x, 105)))
      total_hp = draw_health_bar(screen, p, bx, 18, bar_w, 22)
      is_doubles_hud = doubles_mode and online_client is None and len(
          extra_players) == 2
      label = ("BLUE" if p.side ==
               1 else "RED") if is_doubles_hud else f"{p.pid}P(CPU)" if p.is_cpu else f"{p.pid}P"
      stat = f"{label} HP: {math.ceil(total_hp)}/{math.ceil(p.max_hp)}"
      if p.shield_amount > 0:
        stat += f" (+{math.ceil(p.shield_amount)})"
      if not is_doubles_hud:
        stat += f"  ATK: {p.current_atk}"
      hp_txt = font_s.render(stat, True, WHITE)
      screen.blit(hp_txt, (bx, 19))

      if is_doubles_hud:
        teammate = extra_players[0] if p.side == 1 else extra_players[1]
        draw_doubles_sp_gauge(screen, p, bx, font_s)
        draw_doubles_sp_gauge(screen, teammate, bx + 138, font_s)
        return

      st_ratio = p.stamina / MAX_STAMINA
      pygame.draw.rect(screen, DARK_GRAY, (bx, 46, bar_w, 16))
      pygame.draw.rect(screen, YELLOW if p.is_broken else CYAN,
                       (bx, 46, int(bar_w * st_ratio), 16))
      st_txt = font_s.render(
          f"ST: {int(p.stamina)}/{int(MAX_STAMINA)}", True, WHITE)
      screen.blit(st_txt, (bx, 45))

      stock_limit = online_stock_limit if online_client is not None else MAX_SMASH_STOCK
      status_str = f"SP: {int(p.sp % MAX_SP) if p.sp < MAX_SP * stock_limit else int(MAX_SP)}/{int(MAX_SP)}"
      if not p.fixed_team:
        status_str += f"  Deck: {len(p.deck)}"
      info_txt = font_s.render(
          status_str, True, YELLOW if p.sp >= MAX_SP else WHITE)
      screen.blit(info_txt, (bx, 70))

    draw_player_hud(p1, FIELD_LEFT, align_right=False)
    draw_player_hud(p2, FIELD_RIGHT, align_right=True)

    if online_client is not None and state in ("playing", "paused", "gameover"):
      role_label = (f"YOU: {online_client.pid}P" if online_client.pid in (1, 2)
                    else "SPECTATING")
      jitter_ms = max(online_client.jitter_ms or 0.0,
                      online_client.snapshot_jitter_ms)
      buffer_ms = (online_client.interpolation_delay_ticks
                   * 1000.0 / SNAPSHOT_TICK_RATE)
      rtt_label = "--" if online_client.rtt_ms is None else f"{online_client.rtt_ms:.0f}ms"
      network_label = (
          f"{role_label}  ·  RTT {rtt_label}  ·  JIT {jitter_ms:.0f}ms"
          f"  ·  BUF {buffer_ms:.0f}ms")
      if frame_metrics is None:
        performance_label = "FPS --  ·  FT --  ·  P95 --  ·  MAX --"
      else:
        performance_label = (
            f"FPS {frame_metrics['fps']:.1f}  ·  "
            f"FT {frame_metrics['average_ms']:.1f}ms  ·  "
            f"P95 {frame_metrics['p95_ms']:.1f}ms  ·  "
            f"MAX {frame_metrics['max_ms']:.1f}ms")
      status_panel = pygame.Rect(CENTER_X - 260, 61, 520, 43)
      pygame.draw.rect(screen, PANEL_BG, status_panel, border_radius=8)
      pygame.draw.rect(screen, (76, 105, 125), status_panel, 1, border_radius=8)
      network_text = font_s.render(network_label, True, CYAN)
      screen.blit(network_text, network_text.get_rect(
          center=(CENTER_X, status_panel.y + 11)))
      performance_text = font_s.render(performance_label, True, GREEN)
      screen.blit(performance_text, performance_text.get_rect(
          center=(CENTER_X, status_panel.y + 32)))

    if state in ("playing", "paused", "gameover"):
      elapsed_seconds = int(match_elapsed)
      timer_bg = pygame.Rect(CENTER_X - 88, 5, 176, 52)
      pygame.draw.rect(screen, PANEL_BG, timer_bg, border_radius=9)
      pygame.draw.rect(screen, CYAN, timer_bg, 2, border_radius=9)
      timer_txt = font_l.render(f"{elapsed_seconds}s", True, WHITE)
      screen.blit(timer_txt, timer_txt.get_rect(center=timer_bg.center))

    if state == "playing":
      if online_client is not None and online_client.role == "spectator":
        opponents = [member.get("name", "") for member in online_client.roster
                     if member.get("in_match")]
        if len(opponents) == 2:
          matchup = " vs ".join(opponents)
          hint_str = (f"観戦中: {matchup} / [ESC] ルーム退出" if use_jp
                      else f"Watching: {matchup} / [ESC] Leave room")
        else:
          hint_str = "観戦中 / [ESC] ルーム退出" if use_jp else "SPECTATING / [ESC] Leave room"
      else:
        hint_str = "[SPACE] ポーズ・遊び方 / [ESC] タイトル" if use_jp else "[SPACE] Pause / [ESC] Title"
      hint = font_s.render(hint_str, True, GRAY)
      hint_y = HEIGHT - hint.get_height() if online_client is not None else 66
      screen.blit(hint, (CENTER_X - hint.get_width() // 2, hint_y))

    # 下部UI（スキルスロット4枠）
    key_labels_1p = ["1", "2", "3", "4/R2/A"]
    key_labels_2p = ["7", "8", "9", "0/R2/A"]
    if online_client is not None and online_client.pid == 2:
      key_labels_2p = key_labels_1p

    def draw_slots(p, start_x, labels):
      card_w, card_h = 110, 85
      gap = 12
      y = FIELD_BOTTOM + 22
      for i in range(4):
        x = start_x + i * (card_w + gap)
        sk = p.slots[i]
        cd = p.slot_cooldowns[i] if p.fixed_team and i < 3 else p.skill_cooldown
        remote_ready = (p.fixed_team and i == 2 and sk == "Booom"
                        and ball.booom_owner == p.pid
                        and cd <= FIXED_COOLDOWNS[2] - BOOOM_REMOTE_DELAY)

        if sk and card_imgs.get(sk):
          screen.blit(card_imgs[sk], (x, y))
        else:
          col = SKILL_COLORS.get(sk, GRAY)
          pygame.draw.rect(screen, col, (x, y, card_w, card_h), border_radius=8)

        if sk == "Smash Ball":
          dark_height = int(card_h * (1.0 - min(1.0, p.sp / MAX_SP)))
          if dark_height > 0:
            overlay = pygame.Surface((card_w, dark_height), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 200))
            screen.blit(overlay, (x, y))
          if p.sp_flash_timer > 0:
            flash = pygame.Surface((card_w, card_h), pygame.SRCALPHA)
            alpha = int(210 * p.sp_flash_timer / SP_READY_FLASH_DURATION)
            flash.fill((255, 255, 255, alpha))
            screen.blit(flash, (x, y))

        pygame.draw.rect(screen, WHITE, (x, y, card_w, card_h),
                         2, border_radius=8)

        label_color = WHITE if sk == "Smash Ball" and p.sp < MAX_SP else BLACK
        k_txt = font_s.render(f"[{labels[i]}]", True, label_color)
        screen.blit(k_txt, (x + 6, y + 4))
        skill_label = (f"Haste {'2' if p.haste_rift is not None and cd <= 0 else '1'}"
                       if sk == "Haste" and i == 2 else sk if sk else "-")
        if sk == "Booom" and i == 2:
          skill_label = "DETONATE!" if remote_ready else f"Booom {p.booom_stacks}/3"
        n_txt = font_s.render(skill_label, True, label_color)
        screen.blit(n_txt, (x + 8, y + 32))

        if p.fixed_team and i < 3:
          role = font_s.render(
              "SPECIAL" if i == 2 else f"BASIC {p.basic_uses_label(i)}", True, BLACK)
          screen.blit(role, (x + 8, y + 59))
        if sk == "Smash Ball":
          for stock in range(online_stock_limit if online_client is not None else MAX_SMASH_STOCK):
            center = (x + 23 + stock * 27, y + 66)
            points = [(center[0], center[1] - 8), (center[0] + 8, center[1]),
                      (center[0], center[1] + 8), (center[0] - 8, center[1])]
            pygame.draw.polygon(screen, YELLOW if p.sp >= (
                stock + 1) * MAX_SP else GRAY, points)
            pygame.draw.polygon(screen, WHITE, points, 1)

        exhausted = p.fixed_team and i < 2 and not p.has_basic_uses(i)
        if (cd > 0 and sk != "Smash Ball" and not remote_ready) or exhausted:
          overlay = pygame.Surface((card_w, card_h), pygame.SRCALPHA)
          overlay.fill((0, 0, 0, 170))
          screen.blit(overlay, (x, y))
          cd_txt = font_m.render(
              "OUT" if exhausted else f"{cd:.1f}s", True, WHITE)
          screen.blit(cd_txt, (x + card_w // 2 -
                      cd_txt.get_width() // 2, y + 28))
        if p.fixed_team and sk == "Booom" and i == 2:
          draw_booom_stacks(screen, x + card_w // 2, y, p.booom_stacks)

    if doubles_mode and online_client is None and len(extra_players) == 2:
      def draw_doubles_slots(player, x, y):
        role = doubles_player_label(player)
        label = font_s.render(role, True, WHITE)
        screen.blit(label, (x, y + 3))
        keys = key_labels_1p if player.control_id == 1 else key_labels_2p
        for index, skill in enumerate(player.slots[:3]):
          rect = pygame.Rect(x + 52 + index * 95, y, 90, 48)
          pygame.draw.rect(screen, SKILL_COLORS.get(
              skill, GRAY), rect, border_radius=5)
          pygame.draw.rect(screen, WHITE, rect, 2, border_radius=5)
          text_color = BLACK
          role_text = "SPECIAL" if index == 2 else f"BASIC {player.basic_uses_label(index)}"
          top = (f"[{keys[index]}] " if player.control_id else "") + role_text
          key = font_s.render(top, True, text_color)
          screen.blit(key, (rect.x + 4, rect.y + 2))
          skill_label = (f"Haste {'2' if player.haste_rift is not None and player.slot_cooldowns[2] <= 0 else '1'}"
                         if skill == "Haste" and index == 2 else skill)
          remote_ready = (skill == "Booom" and index == 2 and ball.booom_owner == player.pid
                          and player.slot_cooldowns[2] <= FIXED_COOLDOWNS[2] - BOOOM_REMOTE_DELAY)
          if remote_ready:
            skill_label = "BOOM!"
          text = font_s.render(skill_label, True, text_color)
          screen.blit(text, (rect.x + 4, rect.y + 24))
          cooldown = player.slot_cooldowns[index]
          exhausted = index < 2 and not player.has_basic_uses(index)
          if (cooldown > 0 and not remote_ready) or exhausted:
            shade = pygame.Surface(rect.size, pygame.SRCALPHA)
            shade.fill((0, 0, 0, 170))
            screen.blit(shade, rect.topleft)
            cd_text = font_m.render(
                "OUT" if exhausted else f"{cooldown:.1f}s", True, WHITE)
            screen.blit(cd_text, cd_text.get_rect(center=rect.center))
          if skill == "Booom" and index == 2:
            draw_booom_stacks(screen, rect.centerx, rect.top, player.booom_stacks, size=4)
      draw_doubles_slots(p1, FIELD_LEFT, FIELD_BOTTOM + 5)
      draw_doubles_slots(extra_players[0], FIELD_LEFT, FIELD_BOTTOM + 60)
      draw_doubles_slots(p2, 665, FIELD_BOTTOM + 5)
      draw_doubles_slots(extra_players[1], 665, FIELD_BOTTOM + 60)
    else:
      draw_slots(p1, FIELD_LEFT, key_labels_1p)
      draw_slots(p2, FIELD_RIGHT - (110 * 4 + 12 * 3), key_labels_2p)

    # ==========================================
    # オーバーレイ（タイトル / 試合中ポーズ / 決着）
    # ==========================================
    if state == "username":
      overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
      overlay.fill((0, 0, 0, 230))
      screen.blit(overlay, (0, 0))
      title = font_l.render("PLAYER NAME", True, CYAN)
      screen.blit(title, title.get_rect(center=(CENTER_X, HEIGHT // 2 - 145)))
      prompt = ("オンライン対戦で使うユーザーネームを入力してください" if use_jp
                else "Enter your username for online play")
      prompt_txt = font_m.render(prompt, True, WHITE)
      screen.blit(prompt_txt, prompt_txt.get_rect(center=(CENTER_X, HEIGHT // 2 - 75)))
      box_rect = pygame.Rect(CENTER_X - 240, HEIGHT // 2 - 15, 480, 56)
      pygame.draw.rect(screen, PANEL_BG, box_rect, border_radius=8)
      pygame.draw.rect(screen, RED if player_name_error else CYAN, box_rect, 2, border_radius=8)
      display_name = player_name + ime_text
      if len(display_name) < 24 and not ime_text:
        display_name += "_"
      name_txt = font_m.render(display_name, True, YELLOW if ime_text else WHITE)
      screen.blit(name_txt, name_txt.get_rect(center=box_rect.center))
      count_txt = font_s.render(f"{len(player_name)}/24", True, GRAY)
      screen.blit(count_txt, count_txt.get_rect(topright=(box_rect.right, box_rect.bottom + 8)))
      if player_name_error:
        err_txt = font_s.render(player_name_error, True, RED)
        screen.blit(err_txt, err_txt.get_rect(center=(CENTER_X, HEIGHT // 2 + 78)))
      hint = ("文字を入力 / Backspaceで削除 / Enterで決定" if use_jp
              else "Type your name / Backspace to delete / Enter to confirm")
      hint_txt = font_s.render(hint, True, YELLOW)
      screen.blit(hint_txt, hint_txt.get_rect(center=(CENTER_X, HEIGHT // 2 + 125)))

    elif state == "title":
      overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
      overlay.fill((0, 0, 0, 220))
      screen.blit(overlay, (0, 0))
      titles = {"mode": ("モードを選択", "Choose a mode"), "opponent": ("対戦相手を選択", "Choose an opponent"), "level": ("CPUレベルを選択", "Choose CPU level"), "cpu_team": ("CPUのスキル構成", "CPU skill team"), "cpu_custom": ("CPUスキルをカスタム", "Customize CPU skills")}
      heading = font_l.render(titles[menu_stage][0 if use_jp else 1], True, WHITE)
      screen.blit(heading, heading.get_rect(center=(CENTER_X, 100)))
      for index, label in enumerate(menu_choices()):
        rect = pygame.Rect(CENTER_X - 280, 140 + index * 67, 560, 56)
        selected = index == menu_cursor
        invalid = menu_stage == "cpu_custom" and index == 3 and not team_is_valid(cpu_team)
        pygame.draw.rect(screen, (65, 105, 130) if selected else PANEL_BG, rect, border_radius=10)
        pygame.draw.rect(screen, RED if invalid else CYAN if selected else GRAY, rect, 3 if selected else 2, border_radius=10)
        text = font_m.render(("▶  " if selected else "") + label, True, RED if invalid else WHITE)
        screen.blit(text, text.get_rect(center=rect.center))
      hint = ("上下: 選択 / 左右: 変更 / 下ボタン: 決定 / 右ボタン: 戻る" if use_jp else "Up/down: Select   Left/right: Change   A: Confirm   B: Back")
      hint_text = font_s.render(hint, True, YELLOW)
      screen.blit(hint_text, hint_text.get_rect(center=(CENTER_X, 565)))
      if menu_stage == "cpu_custom" and not team_is_valid(cpu_team):
        warning = font_s.render("スキルが重複しています" if use_jp else "Choose three different skills", True, RED)
        screen.blit(warning, warning.get_rect(center=(CENTER_X, 605)))

    elif state == "room_menu":
      overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
      overlay.fill((0, 0, 0, 220))
      screen.blit(overlay, (0, 0))
      title = font_l.render("ONLINE ROOM", True, CYAN)
      screen.blit(title, title.get_rect(center=(CENTER_X, HEIGHT // 2 - 150)))
      choices = ("ルームを作成", "ルームコードで参加") if use_jp else (
          "Create a room", "Join with a room code")
      for index, label in enumerate(choices):
        rect = pygame.Rect(CENTER_X - 220, HEIGHT //
                           2 - 65 + index * 75, 440, 56)
        selected = index == room_menu_selection
        pygame.draw.rect(screen, (75, 95, 120)
                         if selected else PANEL_BG, rect, border_radius=8)
        pygame.draw.rect(screen, CYAN if selected else GRAY,
                         rect, 2, border_radius=8)
        text = font_m.render(label, True, WHITE)
        screen.blit(text, text.get_rect(center=rect.center))
      hint = "上下で選択 / Enter・下ボタンで決定 / Escで戻る" if use_jp else "Up/down to select / Enter or bottom button / Esc to back"
      text = font_s.render(hint, True, YELLOW)
      screen.blit(text, text.get_rect(center=(CENTER_X, HEIGHT // 2 + 125)))
      name_label = (f"ユーザー名: {player_name}" if use_jp else f"Username: {player_name}")
      name_txt = font_s.render(name_label, True, WHITE)
      screen.blit(name_txt, name_txt.get_rect(center=(CENTER_X, HEIGHT // 2 + 165)))

    elif state == "room_code":
      overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
      overlay.fill((0, 0, 0, 220))
      screen.blit(overlay, (0, 0))
      title = font_l.render("JOIN ROOM", True, CYAN)
      screen.blit(title, title.get_rect(center=(CENTER_X, HEIGHT // 2 - 125)))
      prompt = "6文字のルームコードを入力" if use_jp else "Enter the 6-character room code"
      text = font_m.render(prompt, True, WHITE)
      screen.blit(text, text.get_rect(center=(CENTER_X, HEIGHT // 2 - 45)))
      code_text = font_l.render(room_code.ljust(6, "_"), True, YELLOW)
      screen.blit(code_text, code_text.get_rect(
          center=(CENTER_X, HEIGHT // 2 + 20)))
      hint = "英数字を入力 / Backspaceで修正 / Enterで決定 / Escで戻る" if use_jp else "Type the code / Backspace to edit / Enter to confirm / Esc to back"
      text = font_s.render(hint, True, WHITE)
      screen.blit(text, text.get_rect(center=(CENTER_X, HEIGHT // 2 + 105)))

    elif state == "room_lobby":
      overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
      overlay.fill((0, 0, 0, 220))
      screen.blit(overlay, (0, 0))
      title = font_l.render(f"ROOM {online_client.room_code}", True, CYAN)
      screen.blit(title, title.get_rect(center=(CENTER_X, 85)))
      if online_client.phase == "finished":
        hint = ("試合終了処理中... まもなくロビーに戻ります" if use_jp
                else "Finishing match... returning to lobby shortly")
      elif online_client.phase == "team_select":
        hint = ("選ばれた2人がスキルを編成中です" if use_jp
                else "The selected players are choosing their skills")
      elif online_client.is_owner:
        hint = ("参加者に1P・2P・観戦を設定し、Spaceで進む" if use_jp
                else "Assign 1P, 2P or spectator, then press Space")
      else:
        hint = ("ルーム作成者が参加者のロールを設定しています" if use_jp
                else "Waiting for the room creator to assign roles")
      text = font_m.render(hint, True, WHITE)
      screen.blit(text, text.get_rect(center=(CENTER_X, 135)))
      for index, member in enumerate(online_client.roster):
        rect = pygame.Rect(CENTER_X - 300, 175 + index * 45, 600, 38)
        selected = online_client.is_owner and index == lobby_cursor
        pygame.draw.rect(screen, (75, 95, 120)
                         if selected else PANEL_BG, rect, border_radius=6)
        pygame.draw.rect(screen, CYAN if selected else GRAY,
                         rect, 2, border_radius=6)
        labels = [member.get("name", f"Player {member.get('id', '?')}")]
        if member.get("id") == online_client.member_id:
          labels.append("YOU" if not use_jp else "自分")
        if member.get("owner"):
          labels.append("HOST" if not use_jp else "作成者")
        role = member.get("room_role", "spectator")
        if role in ("1P", "2P"):
          labels.append(role)
        else:
          labels.append("観戦" if use_jp else "SPECTATE")
        if member.get("ready"):
          labels.append("準備OK" if use_jp else "READY")
        row = font_m.render("   ".join(labels), True, WHITE)
        screen.blit(row, row.get_rect(center=rect.center))
      if online_client.phase == "finished":
        controls = ("しばらくお待ちください (Esc/B: 退出)" if use_jp
                    else "Please wait (Esc/B: leave)")
      elif online_client.phase == "team_select":
        controls = ("対戦者のスキル編成が終わるまでお待ちください" if use_jp
                    else "Waiting for both selected players to finish skill selection")
      elif online_client.is_owner:
        controls = ("上下・左スティック: 選択 / Enter・A:ロール変更 / Space・X:スキル選択へ / B:退出" if use_jp
                    else "Up/down or stick: select / Enter/A: change role / Space/X: choose skills / B: leave")
      else:
        controls = ("試合中は観戦できます。対戦開始までお待ちください。" if use_jp
                    else "You can spectate the match. Waiting for the next round.")
      text = font_s.render(controls, True, YELLOW)
      screen.blit(text, text.get_rect(center=(CENTER_X, 565)))
      if online_client.last_result:
        result = font_m.render(f"前回の結果: {online_client.last_result}" if use_jp
                               else f"Last result: {online_client.last_result}", True, GREEN)
        screen.blit(result, result.get_rect(center=(CENTER_X, 610)))
      if online_message:
        status = font_s.render(online_message, True, WHITE)
        screen.blit(status, status.get_rect(center=(CENTER_X, 650)))
      if lobby_leave_confirm:
        modal_bg = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        modal_bg.fill((0, 0, 0, 170))
        screen.blit(modal_bg, (0, 0))
        modal_rect = pygame.Rect(CENTER_X - 270, HEIGHT // 2 - 110, 540, 220)
        pygame.draw.rect(screen, PANEL_BG, modal_rect, border_radius=12)
        pygame.draw.rect(screen, CYAN, modal_rect, 2, border_radius=12)
        question = ("本当にルームから退出しますか？" if use_jp
                    else "Really leave this room?")
        q_txt = font_m.render(question, True, WHITE)
        screen.blit(q_txt, q_txt.get_rect(center=(CENTER_X, HEIGHT // 2 - 50)))
        for index, (_, label) in enumerate(lobby_leave_choices(use_jp)):
          btn_rect = pygame.Rect(CENTER_X - 210 + index * 220, HEIGHT // 2 + 5, 200, 48)
          selected = index == lobby_leave_selection
          pygame.draw.rect(screen, (85, 105, 135) if selected else (30, 36, 48),
                           btn_rect, border_radius=8)
          pygame.draw.rect(screen, WHITE if selected else GRAY,
                           btn_rect, 2, border_radius=8)
          btn_txt = font_m.render(label, True, WHITE if selected else (170, 175, 185))
          screen.blit(btn_txt, btn_txt.get_rect(center=btn_rect.center))
        modal_hint = ("左右・上下: 選択 / Enter・下ボタン: 決定 / Esc・B: キャンセル" if use_jp
                      else "Move: Select / Enter or bottom: Confirm / Esc or B: Cancel")
        m_hint_txt = font_s.render(modal_hint, True, YELLOW)
        screen.blit(m_hint_txt, m_hint_txt.get_rect(center=(CENTER_X, HEIGHT // 2 + 80)))

    elif state == "doubles_setup":
      overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
      overlay.fill((0, 0, 0, 225))
      screen.blit(overlay, (0, 0))
      heading = font_l.render("DOUBLES TEAM SETUP", True, WHITE)
      screen.blit(heading, heading.get_rect(center=(CENTER_X, 95)))
      for side, label in ((0, "BLUE TEAM"), (1, "RED TEAM")):
        text = font_m.render(label, True, BLUE if side == 0 else RED)
        screen.blit(text, text.get_rect(center=(330 + side * 540, 155)))
      for index, role in enumerate(doubles_assignments):
        side, row = divmod(index, 2)
        rect = pygame.Rect(100 + side * 540, 195 + row * 105, 460, 80)
        selected = index == doubles_cursor
        pygame.draw.rect(screen, (75, 95, 120)
                         if selected else PANEL_BG, rect, border_radius=8)
        pygame.draw.rect(screen, CYAN if selected else GRAY,
                         rect, 2, border_radius=8)
        text = font_m.render(f"{row + 1}  < {role} >", True, WHITE)
        screen.blit(text, text.get_rect(center=rect.center))
      hint = "上下: 枠  左右: 1P・2P・CPU  下ボタン: スキル編成へ" if use_jp else "Up/down: seat  Left/right: 1P, 2P or CPU  Bottom: skills"
      text = font_m.render(hint, True, YELLOW)
      screen.blit(text, text.get_rect(center=(CENTER_X, 465)))
      hint = "1Pは必須。2Pは0人または1人。" if use_jp else "1P is required; 2P is optional."
      text = font_s.render(hint, True, WHITE)
      screen.blit(text, text.get_rect(center=(CENTER_X, 510)))

    elif state == "connecting":
      overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
      overlay.fill((0, 0, 0, 220))
      screen.blit(overlay, (0, 0))
      title = font_l.render("ONLINE", True, CYAN)
      screen.blit(title, title.get_rect(center=(CENTER_X, HEIGHT // 2 - 95)))
      message = font_m.render(
          online_message or "Waiting for opponent...", True, WHITE)
      screen.blit(message, message.get_rect(
          center=(CENTER_X, HEIGHT // 2 - 15)))
      address = font_s.render(
          f"{server_address}   [ESC / Options: Back]", True, YELLOW)
      screen.blit(address, address.get_rect(
          center=(CENTER_X, HEIGHT // 2 + 35)))
      if online_client and online_client.room_code:
        room_label = (f"ルームコード: {online_client.room_code}" if use_jp
                      else f"Room code: {online_client.room_code}")
        room_text = font_m.render(room_label, True, YELLOW)
        screen.blit(room_text, room_text.get_rect(
            center=(CENTER_X, HEIGHT // 2 + 82)))

    elif state == "setup":
      overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
      overlay.fill((0, 0, 0, 225))
      screen.blit(overlay, (0, 0))
      heading = "固定スキル編成" if use_jp else "FIXED SKILL TEAM"
      heading_txt = font_l.render(heading, True, WHITE)
      screen.blit(heading_txt, heading_txt.get_rect(center=(CENTER_X, 100)))
      roles = ("基礎1 / 左ボタン", "基礎2 / 上ボタン", "特殊 / 右ボタン") if use_jp else (
          "BASIC 1 / LEFT", "BASIC 2 / TOP", "SPECIAL / RIGHT")
      descriptions = {
          "Power": (f"ATK +{BASIC_POWER_ATK_BONUS} / 4s", f"ATK +{POWER_ATK_BONUS} & enemy ST drain / 4s"),
          "Rainbless": (f"HP +{BASIC_HEAL_AMOUNT} & shield for 2s", "HP +40 over 5s"),
          "Speed": (f"Dash / ST -{15 if doubles_mode and not online_mode else 10} / unlimited", "Speed x2 / 4s"),
          "Giant": ((f"ST +{DOUBLES_BASIC_STAMINA_RECOVERY:.1f}" if doubles_mode and not online_mode else "ST +12.5"), "Aura x3, ST cost -25%, instant regen / 4s"),
          "Haste": (f"Smash damage +{HASTE_MAG_BONUS} / 4s", "Set rift; after 3s return and launch a slash"),
          "Booom": ("Enemy ST recovery delay x1.5 / 4s", "1 charge +1/4s; press again after 1s to detonate"),
      }
      if use_jp:
        descriptions = {
            "Power": (f"攻撃力+{BASIC_POWER_ATK_BONUS} / 4秒", f"攻撃力+{POWER_ATK_BONUS}・相手ST消費増 / 4秒"),
            "Rainbless": (f"HPを{BASIC_HEAL_AMOUNT}回復＋2秒シールド", "5秒かけてHPを合計40回復"),
            "Speed": (f"入力方向へダッシュ / ST-{15 if doubles_mode and not online_mode else 10} / 回数無制限", "速度2倍 / 4秒（Break解除なし）"),
            "Giant": ((f"STを約{DOUBLES_BASIC_STAMINA_RECOVERY:.1f}回復" if doubles_mode and not online_mode else "STを12.5回復"), "オーラ3倍・ST消費減・回復待ちなし / 4秒"),
            "Haste": (f"スマッシュダメージ+{HASTE_MAG_BONUS} / 4秒", "裂け目を設置、3秒後に帰還して斬撃"),
            "Booom": ("相手のST回復待機1.5倍 / 4秒", "準備時1発・4秒ごとに追加 / 1秒後に再使用で起爆"),
        }
      single_setup = online_mode or p2_is_cpu
      for player_index in range(1 if single_setup else 2):
        panel_width = 640 if single_setup else 520
        panel_x = CENTER_X - \
            320 if single_setup else (50 if player_index == 0 else 630)
        valid = team_is_valid(teams[player_index])
        if online_mode and setup_ready[player_index]:
          status = "準備OK・相手を待機中" if use_jp else "READY - WAITING FOR OPPONENT"
        elif not valid:
          status = "重複あり・決定不可" if use_jp else "DUPLICATE - NOT READY"
        else:
          status = ("決定済み" if setup_ready[player_index] else "選択中") if use_jp else (
              "READY" if setup_ready[player_index] else "SELECTING")
        status_color = RED if not valid else GREEN if setup_ready[player_index] else CYAN
        player_name = (
            "自分" if use_jp else "YOUR TEAM") if online_mode else f"{player_index + 1}P"
        player_txt = font_m.render(
            f"{player_name}   {status}", True, status_color)
        screen.blit(player_txt, player_txt.get_rect(
            center=(panel_x + panel_width // 2, 155)))
        for index, character in enumerate(teams[player_index]):
          rect = pygame.Rect(panel_x, 195 + index * 100, panel_width, 85)
          selected = index == setup_slots[player_index]
          pygame.draw.rect(screen, (75, 95, 120)
                           if selected else PANEL_BG, rect, border_radius=8)
          duplicate = teams[player_index].count(character) > 1
          pygame.draw.rect(
              screen, RED if duplicate else CYAN if selected else GRAY, rect, 2, border_radius=8)
          label = font_m.render(
              f"{roles[index]}    < {character} >", True, WHITE)
          screen.blit(label, (rect.x + 15, rect.y + 8))
          cooldown_label = (f"{HASTE_RIFT_DELAY:.0f}s / {HASTE_SPECIAL_COOLDOWN:.0f}s" if character == "Haste" and index == 2
                            else f"{FIXED_COOLDOWNS[index]:.0f}s")
          detail = font_s.render(
              f"{descriptions[character][1 if index == 2 else 0]}   CD {cooldown_label}", True, YELLOW)
          screen.blit(detail, (rect.x + 15, rect.y + 48))
      if online_mode:
        if setup_ready[0]:
          instructions = ("対戦相手のスキル選択が終わるまでお待ちください" if use_jp
                          else "Waiting for the other player to finish skill selection")
        else:
          instructions = "上下: 枠  左右: キャラ  下ボタン: 決定" if use_jp else "Up/down: slot   Left/right: character   Bottom: ready"
      elif not p2_is_cpu:
        instructions = "各自のスティック: 編成  下ボタン: 決定  動かすと決定解除" if use_jp else "Each stick: select   Bottom: ready   Move to change"
      else:
        instructions = "上下: 枠  左右: キャラ  下ボタン: 開始" if use_jp else "Up/down: slot   Left/right: character   Bottom: start"
      text = font_m.render(instructions, True, WHITE)
      screen.blit(text, text.get_rect(center=(CENTER_X, 550)))
      if online_mode and online_message:
        message_text = font_s.render(online_message, True, RED)
        screen.blit(message_text, message_text.get_rect(center=(CENTER_X, 590)))
      elif doubles_mode and not online_mode:
        cpu_hint = f"CPU Lv{cpu_level}: {' / '.join(cpu_team)}"
        cpu_label = font_s.render(cpu_hint, True, CYAN)
        screen.blit(cpu_label, cpu_label.get_rect(center=(CENTER_X, 590)))
      elif p2_is_cpu and not online_mode:
        cpu_label = font_s.render(
            f"CPU Lv{cpu_level}: {cpu_team[0]} / {cpu_team[1]} / {cpu_team[2]} (SPECIAL)", True, CYAN)
        screen.blit(cpu_label, cpu_label.get_rect(center=(CENTER_X, 590)))
      elif not online_mode:
        keyboard_hint = "キーボード: 1P WASD・1 / 2P IJKL・7　1台操作: 左ボタンで切替" if use_jp else "Keyboard: 1P WASD / 1, 2P IJKL / 7   One pad: X switches player"
        keyboard_text = font_s.render(keyboard_hint, True, WHITE)
        screen.blit(keyboard_text, keyboard_text.get_rect(
            center=(CENTER_X, 590)))
      cooldown_hint = "基礎スキルはクールタイムを共有" if use_jp else "Basic skills share a cooldown"
      cooldown_text = font_s.render(cooldown_hint, True, YELLOW)
      screen.blit(cooldown_text, cooldown_text.get_rect(center=(CENTER_X, 620)))

    elif state == "playing" and show_help_in_game:
      overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
      overlay.fill((0, 0, 0, 195))
      screen.blit(overlay, (0, 0))
      pause_str = "PAUSE - [SPACE] キーで試合に戻る" if use_jp else "PAUSED - Press [SPACE] to Resume"
      p_txt = font_l.render(pause_str, True, YELLOW)
      screen.blit(p_txt, (CENTER_X - p_txt.get_width() // 2, 130))
      draw_howto_panel(screen, font_s, font_m, use_jp)

    elif state == "options":
      overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
      overlay.fill((0, 0, 0, 220))
      screen.blit(overlay, (0, 0))
      title = font_l.render("OPTIONS", True, YELLOW)
      screen.blit(title, title.get_rect(center=(CENTER_X, HEIGHT // 2 - 130)))
      choices = ("コントローラー接続", "キー設定", "前の画面に戻る", "ホームに戻る") if use_jp else (
          "Controller connection", "Key settings", "Back to previous screen", "Back to home")
      for index, label in enumerate(choices):
        rect = pygame.Rect(CENTER_X - 180, HEIGHT //
                           2 - 100 + index * 58, 360, 50)
        selected = index == options_selection
        pygame.draw.rect(screen, (85, 105, 135)
                         if selected else PANEL_BG, rect, border_radius=8)
        pygame.draw.rect(screen, WHITE if selected else GRAY,
                         rect, 2, border_radius=8)
        text = font_m.render(
            label, True, WHITE if selected else (170, 175, 185))
        screen.blit(text, text.get_rect(center=rect.center))

    elif state == "keybinds":
      key_config.draw(screen, controllers, font_s, font_m, font_l,
                      WIDTH, HEIGHT, CENTER_X, PANEL_BG, WHITE, GRAY, CYAN,
                      YELLOW, use_jp)

    elif state == "pairing":
      overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
      overlay.fill((0, 0, 0, 225))
      screen.blit(overlay, (0, 0))
      title = font_l.render("CONTROLLER CONNECTION", True, WHITE)
      screen.blit(title, title.get_rect(center=(CENTER_X, 180)))
      hint = "ホームボタンを1P、2Pの順に押してください" if use_jp else "Press Home on the 1P controller, then 2P"
      hint_text = font_m.render(hint, True, YELLOW)
      screen.blit(hint_text, hint_text.get_rect(center=(CENTER_X, 260)))
      fallback = "反応しない場合は下ボタンでも登録できます" if use_jp else "If Home is unavailable, use the bottom button"
      fallback_text = font_m.render(fallback, True, WHITE)
      screen.blit(fallback_text, fallback_text.get_rect(center=(CENTER_X, 300)))
      for index, device_id in enumerate(controllers.assignments):
        connected = device_id in controllers.devices
        status = ("登録済み" if connected else "待機中") if use_jp else (
            "CONNECTED" if connected else "WAITING")
        label = font_l.render(f"{index + 1}P: {status}",
                              True, CYAN if connected else GRAY)
        screen.blit(label, label.get_rect(center=(CENTER_X, 380 + index * 65)))
      back = "Options / Enter: 戻る" if use_jp else "Options / Enter: Back"
      back_text = font_m.render(back, True, WHITE)
      screen.blit(back_text, back_text.get_rect(center=(CENTER_X, 550)))

    elif state == "paused":
      overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
      overlay.fill((0, 0, 0, 195))
      screen.blit(overlay, (0, 0))
      title = font_l.render(
          "ONLINE MENU" if online_client is not None else "PAUSE", True, YELLOW)
      screen.blit(title, title.get_rect(center=(CENTER_X, HEIGHT // 2 - 170)))
      if online_client is not None:
        choices = ("試合に戻る", "コントローラー接続", "切断してルーム選択へ", "ホームに戻る") if use_jp else (
            "Return to match", "Controller connection", "Disconnect to room menu", "Back to home")
      else:
        choices = ("再開する", "対戦をやり直す", "コントローラー接続", "対戦設定に戻る", "ホームに戻る") if use_jp else (
            "Resume", "Restart match", "Controller connection", "Back to match setup", "Back to home")
      for index, label in enumerate(choices):
        rect = pygame.Rect(CENTER_X - 220, HEIGHT //
                           2 - 120 + index * 57, 440, 48)
        selected = index == pause_selection
        pygame.draw.rect(screen, (85, 105, 135)
                         if selected else PANEL_BG, rect, border_radius=8)
        pygame.draw.rect(screen, WHITE if selected else GRAY,
                         rect, 2, border_radius=8)
        text = font_m.render(
            label, True, WHITE if selected else (170, 175, 185))
        screen.blit(text, text.get_rect(center=rect.center))
      hint = (("オンラインではメニュー中も試合が進みます" if use_jp else "The online match continues while this menu is open") if online_client is not None else
              ("左スティック上下: 選択 / 下ボタン: 決定 / Options: 再開" if use_jp else "Left stick: Select / Bottom button: Confirm / Options: Resume"))
      hint_txt = font_s.render(hint, True, WHITE)
      screen.blit(hint_txt, hint_txt.get_rect(
          center=(CENTER_X, HEIGHT // 2 + 185)))

    elif state == "gameover":
      overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
      overlay.fill((0, 0, 0, 180))
      screen.blit(overlay, (0, 0))

      w_txt = font_l.render(winner or "", True, YELLOW)
      screen.blit(w_txt, (CENTER_X - w_txt.get_width() // 2, HEIGHT // 2 - 125))
      if online_client is not None:
        disconnected, choices = current_online_gameover_choices()
        gameover_selection = min(gameover_selection, len(choices) - 1)
        if disconnected:
          status = ("サーバーとの接続が切れました" if use_jp
                    else "Disconnected from server")
        elif online_rematch_pending:
          status = ("再試合の準備中..." if use_jp else "Preparing rematch...")
        elif online_client.is_owner and online_roster_has_matchup(online_client.roster):
          status = ("次の操作を選択してください" if use_jp
                    else "Choose what to do next")
        elif online_client.is_owner:
          status = ("対戦相手が退出したためロビーに戻ってください" if use_jp
                    else "Opponent left. Return to the lobby.")
        else:
          status = ("ホストの操作を待つか、ロビーに戻れます" if use_jp
                    else "Wait for the host or return to the lobby")
        text = font_m.render(status, True, WHITE)
        screen.blit(text, text.get_rect(center=(CENTER_X, HEIGHT // 2 - 60)))
        for index, (_, label) in enumerate(choices):
          rect = pygame.Rect(CENTER_X - 220, HEIGHT // 2 - 15 + index * 55, 440, 46)
          selected = index == gameover_selection
          pygame.draw.rect(screen, (85, 105, 135) if selected else PANEL_BG, rect, border_radius=8)
          pygame.draw.rect(screen, WHITE if selected else GRAY, rect, 2, border_radius=8)
          text = font_m.render(label, True, WHITE if selected else (170, 175, 185))
          screen.blit(text, text.get_rect(center=rect.center))
        hint = ("上下・左スティック: 選択 / Enter・下ボタン: 決定 / Esc: 退出" if use_jp
                else "Up/down or stick: Select / Enter or bottom button: Confirm / Esc: Leave")
      else:
        choices = (("再戦する", "スキルを変更して再戦" if fixed_mode or doubles_mode else "モードを選んで再戦", "対戦設定に戻る", "ホームに戻る") if use_jp else
                   ("Rematch", "Change skills and rematch" if fixed_mode or doubles_mode else "Choose mode and rematch", "Back to match setup", "Back to home"))
        for index, label in enumerate(choices):
          rect = pygame.Rect(CENTER_X - 220, HEIGHT //
                             2 - 25 + index * 55, 440, 46)
          selected = index == gameover_selection
          pygame.draw.rect(screen, (85, 105, 135)
                           if selected else PANEL_BG, rect, border_radius=8)
          pygame.draw.rect(screen, WHITE if selected else GRAY,
                           rect, 2, border_radius=8)
          text = font_m.render(
              label, True, WHITE if selected else (170, 175, 185))
          screen.blit(text, text.get_rect(center=rect.center))
        hint = "左スティック上下: 選択 / 下ボタン: 決定" if use_jp else "Left stick: Select / Bottom button: Confirm"
      hint_txt = font_s.render(hint, True, WHITE)
      screen.blit(hint_txt, hint_txt.get_rect(
          center=(CENTER_X, HEIGHT // 2 + 210)))

    if state in ("playing", "paused", "gameover"):
      draw_damage_popups(screen, ball, font_l)

    display = pygame.display.get_surface()
    display_width, display_height = display.get_size()
    if display_width > 0 and display_height > 0:
      scale = min(display_width / WIDTH, display_height / HEIGHT)
      scaled_size = (max(1, round(WIDTH * scale)),
                     max(1, round(HEIGHT * scale)))
      display.fill(BLACK)
      scaled_screen = pygame.transform.scale(screen, scaled_size)
      display.blit(scaled_screen, scaled_screen.get_rect(
          center=(display_width // 2, display_height // 2)))
      pygame.display.flip()
    await asyncio.sleep(0)

  leave_online()
  set_match_geometry(False)
  pygame.quit()


if __name__ == "__main__":
  asyncio.run(main())
