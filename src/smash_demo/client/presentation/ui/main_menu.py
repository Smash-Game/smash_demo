"""ユーザー名入力・タイトル・ローカル編成画面。"""
import math
import time
from functools import lru_cache

from smash_demo.client.app.state import (
    SETUP_DUPLICATE_MESSAGE_DURATION,
    SETUP_DUPLICATE_SHAKE_DURATION,
    SETUP_ORDER, SETUP_CHOICES, RANDOM_PICK,
    lobby_leave_choices, team_selection_valid,
    menu_choices,
)
from smash_demo.client.presentation.theme import CYAN, GRAY, GREEN, PANEL_BG, RED, SKILL_COLORS, WHITE, YELLOW, character_display_name
from smash_demo.client.presentation.hud_renderer import _skill_motif
from smash_demo.client.presentation.ui.menu_common import _make_overlay
from smash_demo.shared.rules.characters import BASE_CHARACTER_STATS, CHARACTER_STATS
from smash_demo.shared.rules import (
    CHARACTERS,
    BASIC_HEAL_AMOUNT,
    BASIC_POWER_ATK_BONUS,
    BOOOM_BASIC_REGEN_DELAY_MULTIPLIER,
    DOUBLES_BASIC_STAMINA_RECOVERY,
    FIXED_COOLDOWNS,
    GIANT_AURA_MULTIPLIER,
    GIANT_MAIN_COOLDOWN,
    HASTE_MAG_BONUS,
    HASTE_RIFT_DELAY,
    HASTE_SPECIAL_COOLDOWN,
    POWER_MAIN_ATK_MULTIPLIER,
    team_is_valid,
)


def _draw_username(pygame_mod, screen, geom, app_state, assets, _controllers) -> None:
  screen.blit(_make_overlay(pygame_mod, geom, 230), (0, 0))
  cx, cy = geom.center_x, geom.height // 2
  title = assets.font_l.render("PLAYER NAME", True, CYAN)
  screen.blit(title, title.get_rect(center=(cx, cy - 145)))
  prompt = (
      "プレイヤーネームを入力してください"
      if assets.use_jp
      else "Enter your player name"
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

  label(assets.font_l, ("レーティングモード" if jp else "Rating mode") if app.rating_mode else
        ("ローカルカスタムマッチ" if jp else "Local custom match"), cx, 77)
  modes = {"fixed": ("固定スキル", "Fixed skills"), "card": ("カード", "Cards"),
           "doubles": ("ダブルス", "Doubles")}
  mode = modes[app.local_mode][0 if jp else 1]
  humans = sum(v <= 0 for v in app.levels)
  if app.picker == "level" and app.levels[app.picker_seat] <= 0:
    humans -= 1
  status = (f"プレイヤー {humans}    CPU {len(app.levels)-humans}" if humans
            else "CPU同士の観戦") if jp else (
            f"Players {humans}    CPU {len(app.levels)-humans}" if humans else "CPU vs CPU")
  label(assets.font_m, f"{mode}     /     {status}", cx, 125, CYAN)
  per_side = len(app.levels) // 2
  active = app.picker_seat if app.picker else app.menu_cursor
  height = 49 if app.doubles_mode else 60
  y = 166 if app.doubles_mode else 184
  for seat in range(len(app.levels) + 1):
    last = seat == len(app.levels)
    selected = seat == active
    accent = GREEN if last else CYAN if seat < per_side else (255, 151, 122)
    box = pg.Rect(cx - 300, y, 600, height - 6)
    pg.draw.rect(screen, (36, 62, 85) if selected else PANEL_BG, box, border_radius=9)
    pg.draw.rect(screen, accent if selected else (60, 78, 98), box, 2 if selected else 1, border_radius=9)
    if last:
      label(assets.font_m, choices[-1] if not app.picker else
            (("次へ" if jp else "Next") if app.local_mode != "card" else
             ("開始" if jp else "Start")), cx, box.centery, GREEN)
      break
    side = "LEFT" if seat < per_side else "RIGHT"
    if per_side == 2:
      side += f"  {seat % 2 + 1}"
    label(assets.font_m, side, cx - 190, box.centery, accent)
    label(assets.font_m, "CPU" if selected and app.picker == "level" else app.seat_label(seat, jp),
          cx + 48, box.centery)
    if app.rating_mode and seat == 0:
      label(assets.font_s, '固定' if jp else 'FIXED', cx + 245, box.centery, muted)
    else:
      pg.draw.lines(screen, accent if selected else muted, False,
                    [(cx+247, box.centery-3), (cx+254, box.centery+4), (cx+261, box.centery-3)], 2)
    y += height
    if selected and app.picker:
      for n, name in enumerate(choices):
        focus = n == app.menu_cursor
        rect = pg.Rect(cx-258, y, 516, 34)
        pg.draw.rect(screen, (30, 82, 101) if focus else (21, 32, 47), rect, border_radius=6)
        if focus:
          pg.draw.rect(screen, CYAN, rect, 2, border_radius=6)
        if app.picker == "role" and n < 2 and -n in app.levels and app.levels[seat] != -n:
          name += "   /   入れ替え" if jp else "   /   Swap"
        label(assets.font_m, name, cx, rect.centery, WHITE if focus else muted)
        y += 37
      y += 4
  hint = (("1P固定・CPUのレベルを選択    途中退出は敗北扱い" if jp else
           "1P fixed / choose CPU level    Quitting counts as a loss") if app.rating_mode else
          ("上下で選択    Enter / A  決定    Esc / B  戻る" if jp else
           "Up / Down to select     Enter / A to confirm     Esc / B to go back"))
  label(assets.font_s, hint, cx, 638, muted)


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
  if getattr(app_state, "rating_mode", False):
    label = "RATE: 途中退出・強制終了は敗北、参加費を失います" if assets.use_jp else "RATE: quitting or forced exit counts as a loss and costs the fee"
    note = assets.font_s.render(label, True, YELLOW)
    screen.blit(note, note.get_rect(center=(cx, 640)))
  if getattr(app_state, "rating_error", ""):
    note = assets.font_s.render(app_state.rating_error, True, RED)
    screen.blit(note, note.get_rect(center=(cx, 615)))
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
  screen.blit(hint_text, hint_text.get_rect(center=(cx, 625 if app_state.menu_stage == "mode" else 565)))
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
  base = BASE_CHARACTER_STATS[character] if character == "Grim Reaper" else CHARACTER_STATS[character]
  label = "メイン時" if assets.use_jp else "MAIN"
  if character == "Grim Reaper":
    label = "基礎" if assets.use_jp else "BASE"
  stats = (f"{label}  HP {base.max_hp:g}  ST {base.max_stamina:g}  SPD {base.speed:g}"
           f"  ATK {base.atk}  DEF {base.defense}  MAG {base.mag}  UPR {base.upr}%")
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
  if character == "Grim Reaper":
    real = CHARACTER_STATS[character]
    label = "メイン常時 全6種−2pt後" if assets.use_jp else "MAIN passive −2pt each"
    effects = (f"{label}  HP {real.max_hp:g}  ST {real.max_stamina:g}  ATK {real.atk}"
               f"  DEF {real.defense}  MAG {real.mag}  UPR {real.upr}%")
  elif character == "Poisoner":
    effects = "常時ATK−5 / 命中時MAG÷4切捨て×4、CT30秒" if assets.use_jp else "Passive ATK -5; on hit floor(MAG/4) x4, CD30s"
  elif character == "Shrine Maiden":
    effects = "力 ATK+10  守 DEF+10  癒 HP毎秒2%" if assets.use_jp else "ATK +10 / DEF +10 / HP +2% per sec"
  else:
    return
  if effects:
    text = assets.font_s.render(effects, True, CYAN)
    if text.get_width() > panel_width - 24:
      text = pygame_mod.transform.smoothscale(text, (panel_width - 24, text.get_height()))
    screen.blit(text, text.get_rect(center=(rect.centerx, 294)))


def _draw_setup(pygame_mod, screen, geom, app_state, assets, _controllers) -> None:
  screen.blit(_make_overlay(pygame_mod, geom, 225), (0, 0))
  cx = geom.center_x
  cy = geom.height // 2
  heading = "固定スキル編成" if assets.use_jp else "FIXED SKILL TEAM"
  if app_state.custom_match and app_state.doubles_mode:
    heading += f"   {app_state.setup_page + 1} / 2"
  heading_txt = assets.font_l.render(heading, True, WHITE)
  screen.blit(heading_txt, heading_txt.get_rect(center=(cx, 100)))
  if getattr(app_state, "rating_error", ""):
    text = assets.font_s.render(app_state.rating_error, True, RED)
    screen.blit(text, text.get_rect(center=(cx, 630)))
  if getattr(app_state, "rating_mode", False) and app_state.mastery_store is not None:
    from smash_demo.client.app.mastery import entry_fee, rank_progress, streak_multiplier
    profile = app_state.mastery_store.profile()
    main = app_state.teams[0][2]
    character = app_state.mastery_store.character(main) if main != RANDOM_PICK else None
    mr, progress, width = rank_progress(character["points"]) if character else (0, 0, 0)
    fee = entry_fee(character["points"], app_state.cpu_level) if character else None
    multiplier = streak_multiplier(character["streak"] + 1) if character and app_state.cpu_level >= 5 else 1
    from fractions import Fraction
    multiplier = Fraction(multiplier)
    thousandths = (multiplier.numerator * 2000 + multiplier.denominator) // (2 * multiplier.denominator)
    fixed = sum(choice != RANDOM_PICK for choice in app_state.teams[1])
    mastery = (f"MR {mr}  MP {character['points']:,}  NEXT {width-progress:,}  "
               f"FEE {'FREE' if not fee else format(fee, ',')}  STREAK {character['streak']}  "
               f"x{thousandths // 1000}.{thousandths % 1000:03d}") if character else (
                   'メインおまかせ / MR・参加費は開始時に決定' if assets.use_jp else 'MAIN RANDOM / MR & FEE DETERMINED AT START')
    selection = f"CPU指定 {fixed}枠 / 報酬 {100-fixed*10}%" if assets.use_jp else f"CPU FIXED {fixed} / REWARD {100-fixed*10}%"
    info = f"PR {profile['pr']}  CPU {app_state.cpu_level}  {selection}  {mastery}"
    text = assets.font_s.render(info, True, YELLOW)
    if text.get_width() > geom.width - 20:
      text = pygame_mod.transform.smoothscale(text, (geom.width - 20, text.get_height()))
    screen.blit(text, text.get_rect(center=(cx, 70)))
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
            f"攻撃力×{POWER_MAIN_ATK_MULTIPLIER}・相手ST消費増 / 4秒",
        ),
        "Rainbless": (f"HPを{BASIC_HEAL_AMOUNT}回復＋2秒シールド", "5秒かけてHPを合計30回復"),
        "Speed": (
            f"移動速度に応じてダッシュ / ST-{15 if is_local_doubles else 10}",
            "速度2倍 3秒・CT10秒（Break解除なし）",
        ),
        "Giant": (
            f"STを約{DOUBLES_BASIC_STAMINA_RECOVERY:.1f}回復"
            if is_local_doubles
            else "STを17.5回復",
            f"オーラ{GIANT_AURA_MULTIPLIER}倍・ST消費20%減・回復待ちなし / 4秒・CT{GIANT_MAIN_COOLDOWN:g}秒",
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
        "Poisoner": ("6秒以内の次の城命中にMAG÷5の毒×3", "7秒間全6ステ+1pt・毒×2・毒ガス / CT21秒"),
        "Grim Reaper": ("ATK+3・HPダメージの30%回復 / 4秒", "Lv1から15秒強化 / スマッシュ2回で再使用"),
    }
  else:
    descriptions = {
        "Power": (
            f"ATK +{BASIC_POWER_ATK_BONUS} / 4s",
            f"ATK ×{POWER_MAIN_ATK_MULTIPLIER} & enemy ST drain / 4s",
        ),
        "Rainbless": (f"HP +{BASIC_HEAL_AMOUNT} & shield for 2s", "HP +30 over 5s"),
        "Speed": (
            f"Speed-based dash / ST -{15 if is_local_doubles else 10}",
            "Speed x2 3s / CD 10s",
        ),
        "Giant": (
            f"ST +{DOUBLES_BASIC_STAMINA_RECOVERY:.1f}"
            if is_local_doubles
            else "ST +17.5",
            f"Aura x{GIANT_AURA_MULTIPLIER}, ST cost -20%, instant regen / 4s, CD {GIANT_MAIN_COOLDOWN:g}s",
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
        "Poisoner": ("Next castle hit within 6s: floor(MAG/5) x3", "7s all six stats +1pt, poison x2, gas / CD21s"),
        "Grim Reaper": ("ATK +3; heal 30% of HP damage / 4s", "Level 1+: 15s buff / recharge with 2 smashes"),
    }
  single_setup = app_state.online_mode or app_state.p2_is_cpu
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
    valid = team_is_valid(app_state.selection_team(player_index)) if app_state.online_mode else team_selection_valid(app_state.selection_team(player_index))
    status = ("READY" if ready else "SELECTING") if valid else "DUPLICATE"
    title = f"{'YOUR TEAM' if app_state.online_mode else str(player_index + 1) + 'P'}  {status}"
    focused = not app_state.custom_match or app_state.setup_player == player_index
    if app_state.custom_match:
      seat = app_state.panel_seat(player_index)
      title = f"{app_state.seat_label(seat, assets.use_jp)}   /   {status}"
      if focused:
        title = ">   " + title
    text = assets.font_m.render(title, True, GREEN if ready else CYAN if valid else RED)
    screen.blit(text, text.get_rect(center=(center, 132)))
    labels = (["クイックセレクト", "メイン", "サブ2", "サブ1", "決定 / 開始"] if assets.use_jp
              else ["QUICK SELECT", "MAIN", "SUB 2", "SUB 1", "READY / START"])
    if app_state.custom_match:
      labels[4] = "決定" if assets.use_jp else "Ready"
      if min(app_state.levels) > 0 and (not app_state.doubles_mode or app_state.setup_page):
        labels[4] = "決定 / 両側決定で観戦" if assets.use_jp else "Ready / Watch when both ready"
    for row in range(5):
      rect = pygame_mod.Rect(slot_x, 151 + row * 34, slot_width, 30)
      selected = mode == "top" and cursor == row and not ready
      if app_state.custom_match and app_state.panel_owner(0) == app_state.panel_owner(1):
        selected = selected and focused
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
        guide = ("試合開始時に重複なしで抽選" if assets.use_jp else "Drawn without duplicates at match start") if not app_state.online_mode else ("3回連続OK！ 重複なしで抽選" if assets.use_jp else "Pick up to 3 times. No duplicates.")
        if mode == "replace":
          guide = ("試合開始時に未選択から抽選" if assets.use_jp else "Draw an unused character at match start") if not app_state.online_mode else ("未選択のキャラから抽選" if assets.use_jp else "Random unused character")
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
    if app_state.custom_match:
      hint = ("Q / X  左右切替    片側を決定すると自動切替" if assets.use_jp else
              "Q / X switches sides    Ready switches automatically")
      if app_state.panel_owner(0) != app_state.panel_owner(1):
        hint = "1P  WASD / 1     2P  IJKL / 7     Q / X  " + ("左右切替" if assets.use_jp else "Switch sides")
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


