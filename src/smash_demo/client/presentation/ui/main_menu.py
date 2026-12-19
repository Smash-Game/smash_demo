"""ユーザー名入力・タイトル・ローカル編成画面。"""
import math
import time
from functools import lru_cache

from smash_demo.client.app.state import (
    SETUP_DUPLICATE_MESSAGE_DURATION,
    SETUP_DUPLICATE_SHAKE_DURATION,
    SETUP_ORDER, SETUP_CHOICES, RANDOM_PICK,
    lobby_leave_choices,
    menu_choices,
)
from smash_demo.client.presentation.theme import CYAN, GRAY, GREEN, PANEL_BG, RED, SKILL_COLORS, WHITE, YELLOW, character_display_name
from smash_demo.client.presentation.hud_renderer import _skill_motif
from smash_demo.client.presentation.ui.menu_common import _make_overlay
from smash_demo.shared.rules.characters import CHARACTER_STATS
from smash_demo.shared.rules import (
    CHARACTERS,
    BASIC_HEAL_AMOUNT,
    BASIC_POWER_ATK_BONUS,
    BOOOM_BASIC_REGEN_DELAY_MULTIPLIER,
    DOUBLES_BASIC_STAMINA_RECOVERY,
    FIXED_COOLDOWNS,
    GIANT_AURA_MULTIPLIER,
    HASTE_MAG_BONUS,
    HASTE_RIFT_DELAY,
    HASTE_SPECIAL_COOLDOWN,
    POWER_ATK_BONUS,
    team_is_valid,
)


def _draw_username(pygame_mod, screen, geom, app_state, assets, _controllers) -> None:
  screen.blit(_make_overlay(pygame_mod, geom, 230), (0, 0))
  cx, cy = geom.center_x, geom.height // 2
  title = assets.font_l.render("PLAYER NAME", True, CYAN)
  screen.blit(title, title.get_rect(center=(cx, cy - 145)))
  prompt = (
      "オンライン対戦で使うユーザーネームを入力してください"
      if assets.use_jp
      else "Enter your username for online play"
  )
  screen.blit(assets.font_m.render(prompt, True, WHITE), assets.font_m.render(prompt, True, WHITE).get_rect(center=(cx, cy - 75)))
  box_rect = pygame_mod.Rect(cx - 240, cy - 15, 480, 56)
  pygame_mod.draw.rect(screen, PANEL_BG, box_rect, border_radius=8)
  pygame_mod.draw.rect(
      screen, RED if app_state.player_name_error else CYAN, box_rect, 2, border_radius=8
  )
  display_name = app_state.player_name + app_state.ime_text
  placeholder = not display_name
  if placeholder:
    display_name = "Player"
  elif len(display_name) < 24 and not app_state.ime_text:
    display_name += "_"
  name_txt = assets.font_m.render(
      display_name, True, GRAY if placeholder else YELLOW if app_state.ime_text else WHITE
  )
  screen.blit(name_txt, name_txt.get_rect(center=box_rect.center))
  count_txt = assets.font_s.render(f"{len(app_state.player_name)}/24", True, GRAY)
  screen.blit(count_txt, count_txt.get_rect(topright=(box_rect.right, box_rect.bottom + 8)))
  if app_state.player_name_error:
    err_txt = assets.font_s.render(app_state.player_name_error, True, RED)
    screen.blit(err_txt, err_txt.get_rect(center=(cx, cy + 78)))
  hint = (
      "文字を入力 / Backspaceで削除 / Enter・下ボタンで決定"
      if assets.use_jp
      else "Type your name / Backspace to delete / Enter or bottom button to confirm"
  )
  hint_txt = assets.font_s.render(hint, True, YELLOW)
  screen.blit(hint_txt, hint_txt.get_rect(center=(cx, cy + 125)))


def _draw_local(pg, screen, geom, app, assets):
  jp = assets.use_jp
  cx = geom.center_x
  screen.blit(_make_overlay(pg, geom, 236), (0, 0))
  choices = menu_choices(app, jp)
  muted = (169, 189, 212)
  def label(font, value, x, y, color=WHITE):
    image = font.render(value, True, color)
    screen.blit(image, image.get_rect(center=(x, y)))

  label(assets.font_l, "ローカルカスタムマッチ" if jp else "Local custom match", cx, 77)
  modes = {"fixed": ("固定スキル", "Fixed skills"), "card": ("カード", "Cards"),
           "doubles": ("ダブルス", "Doubles")}
  mode = modes[app.local_mode][0 if jp else 1]
  humans = app.levels.count(0)
  status = (f"プレイヤー {humans}    CPU {len(app.levels)-humans}" if humans
            else "CPU同士の観戦") if jp else (
            f"Players {humans}    CPU {len(app.levels)-humans}" if humans else "CPU vs CPU")
  label(assets.font_m, f"{mode}     /     {status}", cx, 125, CYAN)
  per_side = len(app.levels) // 2
  for seat in range(len(app.levels)):
    side, row = divmod(seat, per_side)
    x = cx + (265 if side else -265)
    accent = (255, 149, 126) if side else (98, 211, 255)
    if row == 0:
      label(assets.font_m, "RIGHT" if side else "LEFT", x, 183, accent)
    selected = app.menu_cursor == seat
    y = 209 + row * 132 if app.doubles_mode else 250
    h = 120 if app.doubles_mode else 164
    box = pg.Rect(x - 226, y, 452, h)
    pg.draw.rect(screen, (40, 64, 88) if selected else (25, 37, 56), box, border_radius=14)
    pg.draw.rect(screen, accent if selected else (65, 82, 104), box, 3 if selected else 1, border_radius=14)
    top = box.centery if app.local_mode == "card" else y + h // 4
    label(assets.font_s, f"0{seat+1}", box.left + 28, top, accent)
    label(assets.font_m, choices[seat], x, top)
    for sign in (-1, 1):
      ax = x + sign * 153
      pg.draw.lines(screen, accent if selected else muted, False,
                    [(ax, top - 6), (ax + sign*7, top), (ax, top + 6)], 2)
    if app.local_mode != "card":
      pg.draw.line(screen, (70, 88, 106), (x-200, box.centery-7), (x+200, box.centery-7))
      for column, slot in enumerate(SETUP_ORDER):
        name = app.local_teams[app.local_mode][seat][slot]
        tx = x + (column - 1)*139
        icon = _setup_skill_icon(pg, name, 25, colored=True)
        screen.blit(icon, icon.get_rect(center=(tx, box.centery + 13)))
        label(assets.font_s, name, tx, box.centery + 38, WHITE if not column else muted)
  label(assets.font_m, "VS", cx, 333, muted)
  for i in range(len(app.levels), len(choices)):
    active = app.menu_cursor == i
    button = pg.Rect(cx-215, 526 - 55*(len(choices)-1-i), 430, 46)
    pg.draw.rect(screen, (24, 91, 91) if active else PANEL_BG, button, border_radius=10)
    pg.draw.rect(screen, GREEN if active else GRAY, button, 3 if active else 1, border_radius=10)
    label(assets.font_m, choices[i], cx, button.centery, GREEN if active else WHITE)
  label(assets.font_s, "上下で枠を選択     左右でプレイヤー・CPUレベルを変更" if jp else
        "Up / Down   Select seat       Left / Right   Player or CPU level", cx, 611, WHITE)
  edit = ("決定で編成を変更" if jp else "Confirm a seat to edit skills") if app.local_mode != "card" else ""
  label(assets.font_s, edit + ("      Enter / A  決定     Esc / B  戻る" if jp else
                              "      Enter / A   Confirm      Esc / B   Back"), cx, 641, muted)


def _draw_title(pygame_mod, screen, geom, app_state, assets, _controllers) -> None:
  if app_state.menu_stage == "local":
    return _draw_local(pygame_mod, screen, geom, app_state, assets)
  screen.blit(_make_overlay(pygame_mod, geom, 220), (0, 0))
  cx = geom.center_x
  titles = {
      "mode": ("モードを選択", "Choose a mode"),
      "opponent": ("対戦相手を選択", "Choose an opponent"),
      "level": ("CPUレベルを選択", "Choose CPU level"),
      "cpu_team": ("CPUのスキル構成", "CPU skill team"),
      "cpu_custom": ("CPUスキルをカスタム", "Customize CPU skills"),
  }
  heading = assets.font_l.render(
      titles[app_state.menu_stage][0 if assets.use_jp else 1], True, WHITE
  )
  screen.blit(heading, heading.get_rect(center=(cx, 100)))
  for index, label in enumerate(menu_choices(app_state, assets.use_jp)):
    rect = pygame_mod.Rect(cx - 280, 140 + index * 67, 560, 56)
    selected = index == app_state.menu_cursor
    invalid = (
        app_state.menu_stage == "cpu_custom"
        and index == 3
        and not team_is_valid(app_state.cpu_team)
    )
    pygame_mod.draw.rect(
        screen, (65, 105, 130) if selected else PANEL_BG, rect, border_radius=10
    )
    pygame_mod.draw.rect(
        screen,
        RED if invalid else CYAN if selected else GRAY,
        rect,
        3 if selected else 2,
        border_radius=10,
    )
    text = assets.font_m.render(
        ("▶  " if selected else "") + label, True, RED if invalid else WHITE
    )
    screen.blit(text, text.get_rect(center=rect.center))
  hint = (
      "上下: 選択 / 左右: 変更 / 下ボタン: 決定 / 右ボタン: 戻る"
      if assets.use_jp
      else "Up/down: Select   Left/right: Change   A: Confirm   B: Back"
  )
  hint_text = assets.font_s.render(hint, True, YELLOW)
  screen.blit(hint_text, hint_text.get_rect(center=(cx, 565)))
  if app_state.menu_stage == "cpu_custom" and not team_is_valid(app_state.cpu_team):
    warning = assets.font_s.render(
        "スキルが重複しています" if assets.use_jp else "Choose three different skills",
        True,
        RED,
    )
    screen.blit(warning, warning.get_rect(center=(cx, 605)))


def _draw_doubles_setup(pygame_mod, screen, geom, app_state, assets, _controllers) -> None:
  screen.blit(_make_overlay(pygame_mod, geom, 225), (0, 0))
  cx = geom.center_x
  heading = assets.font_l.render("DOUBLES TEAM SETUP", True, WHITE)
  screen.blit(heading, heading.get_rect(center=(cx, 95)))
  for side, label in ((0, "LEFT TEAM"), (1, "RIGHT TEAM")):
    text = assets.font_m.render(label, True, WHITE)
    screen.blit(text, text.get_rect(center=(330 + side * 540, 155)))
  for index, role in enumerate(app_state.doubles_assignments):
    side, row = divmod(index, 2)
    rect = pygame_mod.Rect(100 + side * 540, 195 + row * 105, 460, 80)
    selected = index == app_state.doubles_cursor
    pygame_mod.draw.rect(
        screen, (75, 95, 120) if selected else PANEL_BG, rect, border_radius=8
    )
    pygame_mod.draw.rect(screen, CYAN if selected else GRAY, rect, 2, border_radius=8)
    text = assets.font_m.render(f"{row + 1}  < {role} >", True, WHITE)
    screen.blit(text, text.get_rect(center=rect.center))
  hint = (
      "上下: 枠  左右: 1P・2P・CPU  下ボタン: スキル編成へ"
      if assets.use_jp
      else "Up/down: seat  Left/right: 1P, 2P or CPU  Bottom: skills"
  )
  screen.blit(assets.font_m.render(hint, True, YELLOW), assets.font_m.render(hint, True, YELLOW).get_rect(center=(cx, 465)))
  hint2 = (
      "1Pは必須。2Pは0人または1人。"
      if assets.use_jp
      else "1P is required; 2P is optional."
  )
  screen.blit(assets.font_s.render(hint2, True, WHITE), assets.font_s.render(hint2, True, WHITE).get_rect(center=(cx, 510)))


def _draw_setup_character_details(pygame_mod, screen, assets, panel_x, panel_width,
                                  character, descriptions, main_selected):
  rect = pygame_mod.Rect(panel_x, 151, panel_width, 166)
  pygame_mod.draw.rect(screen, PANEL_BG, rect, border_radius=8)
  pygame_mod.draw.rect(screen, CYAN, rect, 2, border_radius=8)
  heading = assets.font_m.render(character_display_name(character), True, WHITE)
  screen.blit(heading, heading.get_rect(center=(rect.centerx, 180)))
  base = CHARACTER_STATS[character]
  label = "メイン時" if assets.use_jp else "MAIN"
  stats = (f"{label}  HP {base.max_hp:g}  ST {base.max_stamina:g}  SPD {base.speed:g}"
           f"  ATK {base.atk}  DEF {base.defense}  MAG {base.mag}")
  stat_text = assets.font_s.render(stats, True, CYAN)
  if stat_text.get_width() > panel_width - 24:
    stat_text = pygame_mod.transform.smoothscale(stat_text, (panel_width - 24, stat_text.get_height()))
  screen.blit(stat_text, stat_text.get_rect(center=(rect.centerx, 204)))
  lines = (
      (("メイン" if assets.use_jp else "MAIN"), descriptions[1], main_selected),
      (("サブ" if assets.use_jp else "SUB"), descriptions[0], not main_selected),
  )
  for index, (label, description, selected) in enumerate(lines):
    text = assets.font_s.render(f"{label}: {description}", True, YELLOW if selected else WHITE)
    if text.get_width() > panel_width - 24:
      text = pygame_mod.transform.smoothscale(text, (panel_width - 24, text.get_height()))
    screen.blit(text, text.get_rect(midleft=(panel_x + 12, 230 + index * 36)))
  if character == "Shrine Maiden":
    effects = "力 ATK+10  守 DEF+10  癒 HP毎秒2%" if assets.use_jp else "ATK +10 / DEF +10 / HP +2% per sec"
    text = assets.font_s.render(effects, True, CYAN)
    if text.get_width() > panel_width - 24:
      text = pygame_mod.transform.smoothscale(text, (panel_width - 24, text.get_height()))
    screen.blit(text, text.get_rect(center=(rect.centerx, 294)))


def _draw_setup(pygame_mod, screen, geom, app_state, assets, _controllers) -> None:
  screen.blit(_make_overlay(pygame_mod, geom, 225), (0, 0))
  cx = geom.center_x
  cy = geom.height // 2
  heading = "固定スキル編成" if assets.use_jp else "FIXED SKILL TEAM"
  heading_txt = assets.font_l.render(heading, True, WHITE)
  screen.blit(heading_txt, heading_txt.get_rect(center=(cx, 100)))
  roles = (
      ("サブ1 / 左ボタン", "サブ2 / 上ボタン", "メイン / 右ボタン")
      if assets.use_jp
      else ("SUB 1 / LEFT", "SUB 2 / TOP", "MAIN / RIGHT")
  )
  is_local_doubles = app_state.doubles_mode and not app_state.online_mode
  if assets.use_jp:
    descriptions = {
        "Power": (
            f"攻撃力+{BASIC_POWER_ATK_BONUS} / 4秒",
            f"攻撃力+{POWER_ATK_BONUS}・相手ST消費増 / 4秒",
        ),
        "Rainbless": (f"HPを{BASIC_HEAL_AMOUNT}回復＋2秒シールド", "5秒かけてHPを合計40回復"),
        "Speed": (
            f"移動速度に応じてダッシュ / ST-{15 if is_local_doubles else 10}",
            "速度2倍 / 4秒（Break解除なし）",
        ),
        "Giant": (
            f"STを約{DOUBLES_BASIC_STAMINA_RECOVERY:.1f}回復"
            if is_local_doubles
            else "STを17.5回復",
            f"オーラ{GIANT_AURA_MULTIPLIER}倍・ST消費減・回復待ちなし / 4秒",
        ),
        "Haste": (
            f"MAG+{HASTE_MAG_BONUS}（スマッシュダメージ+{HASTE_MAG_BONUS * 2}）/ 4秒",
            "3秒後に帰還・斬撃 / 斬撃中スマッシュ不可・スマッシュ中2段階目不可",
        ),
        "Booom": (
            f"相手のST回復待機{BOOOM_BASIC_REGEN_DELAY_MULTIPLIER:g}倍 / 4秒",
            "準備時1発・4秒ごとに追加 / 1秒後に再使用で起爆",
        ),
        "Drinker": ("水: HP+8・ST+10", "酒瓶3本・8秒で補充 / 飲酒で一時シールド"),
        "Shrine Maiden": ("ランダムな加護 / 8秒", "次の加護を表示 / 15秒、再使用も15秒"),
        "Grim Reaper": ("ATK+3・HPダメージの30%回復 / 4秒", "Lv1から15秒強化 / スマッシュ2回で再使用"),
    }
  else:
    descriptions = {
        "Power": (
            f"ATK +{BASIC_POWER_ATK_BONUS} / 4s",
            f"ATK +{POWER_ATK_BONUS} & enemy ST drain / 4s",
        ),
        "Rainbless": (f"HP +{BASIC_HEAL_AMOUNT} & shield for 2s", "HP +40 over 5s"),
        "Speed": (
            f"Speed-based dash / ST -{15 if is_local_doubles else 10}",
            "Speed x2 / 4s",
        ),
        "Giant": (
            f"ST +{DOUBLES_BASIC_STAMINA_RECOVERY:.1f}"
            if is_local_doubles
            else "ST +17.5",
            f"Aura x{GIANT_AURA_MULTIPLIER}, ST cost -25%, instant regen / 4s",
        ),
        "Haste": (
            f"MAG +{HASTE_MAG_BONUS} (smash damage +{HASTE_MAG_BONUS * 2}) / 4s",
            "Return after 3s; slash blocks smash, own smash blocks stage 2",
        ),
        "Booom": (
            f"Enemy ST recovery delay x{BOOOM_BASIC_REGEN_DELAY_MULTIPLIER:g} / 4s",
            "1 charge +1/4s; press again after 1s to detonate",
        ),
        "Drinker": ("Water: HP +8, ST +10", "3 bottles, +1/8s; drink for temporary shield"),
        "Shrine Maiden": ("Random blessing / 8s", "Shown blessing / 15s, 15s cooldown"),
        "Grim Reaper": ("ATK +3; heal 30% of HP damage / 4s", "Level 1+: 15s buff / recharge with 2 smashes"),
    }
  editing = app_state.editing_seat
  single_setup = editing is not None or app_state.online_mode or app_state.p2_is_cpu
  random_label = "おまかせ" if assets.use_jp else "Random"
  for player_index in range(1 if single_setup else 2):
    panel_width = 640 if single_setup else 540
    panel_x = cx - panel_width // 2 if single_setup else (45 if player_index == 0 else geom.width - 45 - panel_width)
    center = panel_x + panel_width // 2
    slot_width = 540
    slot_x = center - slot_width // 2
    mode = app_state.setup_modes[player_index]
    cursor = app_state.setup_slots[player_index]
    picks = app_state.setup_picks[player_index]
    ready = app_state.setup_ready[player_index]
    valid = team_is_valid(app_state.selection_team(player_index))
    status = ("READY" if ready else "SELECTING") if valid else "DUPLICATE"
    title = f"{'YOUR TEAM' if app_state.online_mode else str(player_index + 1) + 'P'}  {status}"
    if editing is not None:
      side = "LEFT" if editing < len(app_state.levels)//2 else "RIGHT"
      title = f"{side}  /  {app_state.seat_label(editing)}"
    text = assets.font_m.render(title, True, GREEN if ready else CYAN if valid else RED)
    screen.blit(text, text.get_rect(center=(center, 132)))
    labels = (["クイックセレクト", "メイン", "サブ2", "サブ1", "決定 / 開始"] if assets.use_jp
              else ["QUICK SELECT", "MAIN", "SUB 2", "SUB 1", "READY / START"])
    if editing is not None:
      labels[4] = "保存して戻る" if assets.use_jp else "Save and return"
    for row in range(5):
      rect = pygame_mod.Rect(slot_x, 151 + row * 34, slot_width, 30)
      selected = mode == "top" and cursor == row and not ready
      value = labels[row]
      character = None
      if 1 <= row <= 3:
        slot = SETUP_ORDER[row - 1]
        character = app_state.selection_team(player_index)[slot]
        if mode == "quick":
          character = picks[row - 1] if len(picks) >= row else "---"
        value += "   " + (random_label if character == RANDOM_PICK else character_display_name(character))
      color = SKILL_COLORS.get(character)
      pygame_mod.draw.rect(screen, (75, 95, 120) if selected else PANEL_BG, rect, border_radius=5)
      pygame_mod.draw.rect(screen, CYAN if selected else GRAY, rect, 2, border_radius=5)
      if color:
        icon = _setup_skill_icon(pygame_mod, character, 22, colored=True)
        screen.blit(icon, icon.get_rect(center=(rect.right - 25, rect.centery)))
      rendered = assets.font_s.render(value, True, WHITE)
      max_text_width = rect.width - (55 if color else 24)
      if rendered.get_width() > max_text_width:
        rendered = pygame_mod.transform.smoothscale(rendered, (max_text_width, rendered.get_height()))
      screen.blit(rendered, rendered.get_rect(midleft=(rect.x + 12, rect.centery)))
    grid_y = 365
    if mode == "quick":
      prompt = (f"{labels[len(picks) + 1]} を選択 ({len(picks)}/3)" if assets.use_jp
                else f"Choose {labels[len(picks) + 1]} ({len(picks)}/3)")
    elif mode == "replace":
      prompt = ("キャラクターを選択" if assets.use_jp else "Choose a character")
    else:
      prompt = ("決定してキャラクターを選択" if assets.use_jp else "Confirm a slot to choose")
    text = assets.font_s.render(prompt, True, YELLOW)
    screen.blit(text, text.get_rect(center=(center, 344)))
    cell_w = (panel_width - 18) // 4
    for index, character in enumerate(SETUP_CHOICES):
      selected = mode != "top" and app_state.setup_grid[player_index] == index
      duplicate = mode == "quick" and character != RANDOM_PICK and character in picks
      now = time.monotonic()
      shake_until = (app_state.setup_error_until[player_index]
                     - SETUP_DUPLICATE_MESSAGE_DURATION + SETUP_DUPLICATE_SHAKE_DURATION)
      shake = int(5 * math.sin(now * 45)) if selected and now < shake_until else 0
      rect = pygame_mod.Rect(panel_x + (index % 4) * (cell_w + 6) + shake, grid_y + (index // 4) * 57, cell_w, 51)
      color = SKILL_COLORS.get(character, YELLOW)
      shade = 0.12 if duplicate else 0.26 if selected else 0.18
      background = tuple(min(255, round(18 + channel * shade)) for channel in color)
      pygame_mod.draw.rect(screen, background, rect, border_radius=6)
      pygame_mod.draw.rect(screen, RED if duplicate else CYAN if selected else color, rect, 3 if selected else 2, border_radius=6)
      icon = (assets.font_m.render("?", True, YELLOW) if character == RANDOM_PICK
              else _setup_skill_icon(pygame_mod, character, 28))
      screen.blit(icon, icon.get_rect(center=(rect.right - 22, rect.centery)))
      text = assets.font_s.render(random_label if character == RANDOM_PICK else character_display_name(character), True, RED if duplicate else WHITE)
      if text.get_width() > rect.width - 46:
        text = pygame_mod.transform.smoothscale(
            text, (rect.width - 46, max(1, round(text.get_height() * (rect.width - 46) / text.get_width())))
        )
      screen.blit(text, text.get_rect(midleft=(rect.x + 10, rect.y + (15 if duplicate else 25))))
      if duplicate:
        text = assets.font_s.render(labels[picks.index(character) + 1], True, RED)
        screen.blit(text, text.get_rect(midleft=(rect.x + 10, rect.y + 37)))
    if mode != "top":
      character = SETUP_CHOICES[app_state.setup_grid[player_index]]
      role = (len(picks) == 0) if mode == "quick" else cursor == 1
      if character == RANDOM_PICK:
        guide = ("3回連続OK！ 重複なしで抽選" if assets.use_jp else "Pick up to 3 times. No duplicates.")
        if mode == "replace":
          guide = "未選択のキャラから抽選" if assets.use_jp else "Random unused character"
        note = assets.font_s.render(guide, True, CYAN)
        screen.blit(note, note.get_rect(center=(center, 548)))
      else:
        _draw_setup_character_details(
            pygame_mod, screen, assets, slot_x, slot_width,
            character, descriptions[character], role,
        )
    else:
      message = "サブスキルはクールタイムを共有" if assets.use_jp else "Sub skills share a cooldown"
      text = assets.font_s.render(message, True, YELLOW)
      screen.blit(text, text.get_rect(center=(center, 548)))
    if time.monotonic() < app_state.setup_error_until[player_index] and mode == "quick":
      message = "すでに選択しています" if assets.use_jp else "Already selected"
      text = assets.font_s.render(message, True, RED)
      screen.blit(text, text.get_rect(center=(center, 548)))
  instructions = ("上下左右: 選択   決定: 選ぶ   戻る: 解除・戻る" if assets.use_jp
                  else "Move: select   Confirm: choose   Back: undo")
  text = assets.font_s.render(instructions, True, WHITE)
  screen.blit(text, text.get_rect(center=(cx, 578)))
  if app_state.online_mode and app_state.online_message:
    text = assets.font_s.render(app_state.online_message, True, RED)
    screen.blit(text, text.get_rect(center=(cx, 608)))
  elif not single_setup:
    hint = ("1P: WASD / 1   2P: IJKL / 7   1台操作: 左ボタンで切替" if assets.use_jp
            else "1P: WASD / 1   2P: IJKL / 7   One pad: X switches player")
    text = assets.font_s.render(hint, True, WHITE)
    screen.blit(text, text.get_rect(center=(cx, 608)))

  if app_state.lobby_leave_confirm and app_state.online_client is not None:
    modal_bg = _make_overlay(pygame_mod, geom, 170)
    screen.blit(modal_bg, (0, 0))
    modal_rect = pygame_mod.Rect(cx - 270, cy - 110, 540, 220)
    pygame_mod.draw.rect(screen, PANEL_BG, modal_rect, border_radius=12)
    pygame_mod.draw.rect(screen, CYAN, modal_rect, 2, border_radius=12)
    question = (
        "本当にルームから退出しますか？" if assets.use_jp else "Really leave this room?"
    )
    q_txt = assets.font_m.render(question, True, WHITE)
    screen.blit(q_txt, q_txt.get_rect(center=(cx, cy - 50)))
    for index, (_, label) in enumerate(lobby_leave_choices(assets.use_jp)):
      btn_rect = pygame_mod.Rect(cx - 210 + index * 220, cy + 5, 200, 48)
      selected = index == app_state.lobby_leave_selection
      pygame_mod.draw.rect(
          screen,
          (85, 105, 135) if selected else (30, 36, 48),
          btn_rect,
          border_radius=8,
      )
      pygame_mod.draw.rect(
          screen, WHITE if selected else GRAY, btn_rect, 2, border_radius=8
      )
      btn_txt = assets.font_m.render(
          label, True, WHITE if selected else (170, 175, 185)
      )
      screen.blit(btn_txt, btn_txt.get_rect(center=btn_rect.center))
    modal_hint = (
        "左右・上下: 選択 / Enter・下ボタン: 決定 / Esc・B: キャンセル"
        if assets.use_jp
        else "Move: Select / Enter or bottom: Confirm / Esc or B: Cancel"
    )
    m_hint_txt = assets.font_s.render(modal_hint, True, YELLOW)
    screen.blit(m_hint_txt, m_hint_txt.get_rect(center=(cx, cy + 80)))


@lru_cache(maxsize=32)
def _setup_skill_icon(pygame_mod, character, size, colored=False):
  icon = pygame_mod.transform.smoothscale(_skill_motif(pygame_mod, character), (size, size))
  if colored:
    icon.fill((*SKILL_COLORS[character], 255), special_flags=pygame_mod.BLEND_RGBA_MULT)
  return icon


