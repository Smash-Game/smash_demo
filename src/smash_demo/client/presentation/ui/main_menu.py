"""ユーザー名入力・タイトル・ローカル編成画面。"""
from smash_demo.client.app.state import lobby_leave_choices, menu_choices
from smash_demo.client.presentation.theme import BLUE, CYAN, GRAY, GREEN, PANEL_BG, RED, WHITE, YELLOW
from smash_demo.client.presentation.ui.menu_common import _make_overlay
from smash_demo.shared.rules import (
    BASIC_HEAL_AMOUNT,
    BASIC_POWER_ATK_BONUS,
    BOOOM_BASIC_REGEN_DELAY_MULTIPLIER,
    DOUBLES_BASIC_STAMINA_RECOVERY,
    FIXED_COOLDOWNS,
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
  if len(display_name) < 24 and not app_state.ime_text:
    display_name += "_"
  name_txt = assets.font_m.render(
      display_name, True, YELLOW if app_state.ime_text else WHITE
  )
  screen.blit(name_txt, name_txt.get_rect(center=box_rect.center))
  count_txt = assets.font_s.render(f"{len(app_state.player_name)}/24", True, GRAY)
  screen.blit(count_txt, count_txt.get_rect(topright=(box_rect.right, box_rect.bottom + 8)))
  if app_state.player_name_error:
    err_txt = assets.font_s.render(app_state.player_name_error, True, RED)
    screen.blit(err_txt, err_txt.get_rect(center=(cx, cy + 78)))
  hint = (
      "文字を入力 / Backspaceで削除 / Enterで決定"
      if assets.use_jp
      else "Type your name / Backspace to delete / Enter to confirm"
  )
  hint_txt = assets.font_s.render(hint, True, YELLOW)
  screen.blit(hint_txt, hint_txt.get_rect(center=(cx, cy + 125)))


def _draw_title(pygame_mod, screen, geom, app_state, assets, _controllers) -> None:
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
  for side, label in ((0, "BLUE TEAM"), (1, "RED TEAM")):
    text = assets.font_m.render(label, True, BLUE if side == 0 else RED)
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
            else "STを12.5回復",
            "オーラ3倍・ST消費減・回復待ちなし / 4秒",
        ),
        "Haste": (
            f"スマッシュダメージ+{HASTE_MAG_BONUS} / 4秒",
            "裂け目を設置、3秒後に帰還して斬撃",
        ),
        "Booom": (
            f"相手のST回復待機{BOOOM_BASIC_REGEN_DELAY_MULTIPLIER:g}倍 / 4秒",
            "準備時1発・4秒ごとに追加 / 1秒後に再使用で起爆",
        ),
        "Drinker": ("水: HP+6・ST+10", "酒瓶3本・8秒で補充 / 飲酒で一時シールド"),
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
            else "ST +12.5",
            "Aura x3, ST cost -25%, instant regen / 4s",
        ),
        "Haste": (
            f"Smash damage +{HASTE_MAG_BONUS} / 4s",
            "Set rift; after 3s return and launch a slash",
        ),
        "Booom": (
            f"Enemy ST recovery delay x{BOOOM_BASIC_REGEN_DELAY_MULTIPLIER:g} / 4s",
            "1 charge +1/4s; press again after 1s to detonate",
        ),
        "Drinker": ("Water: HP +6, ST +10", "3 bottles, +1/8s; drink for temporary shield"),
    }
  single_setup = app_state.online_mode or app_state.p2_is_cpu
  for player_index in range(1 if single_setup else 2):
    panel_width = 640 if single_setup else 520
    panel_x = cx - 320 if single_setup else (50 if player_index == 0 else 630)
    valid = team_is_valid(app_state.teams[player_index])
    if app_state.online_mode and app_state.setup_ready[player_index]:
      status = (
          "準備OK・相手を待機中" if assets.use_jp else "READY - WAITING FOR OPPONENT"
      )
    elif not valid:
      status = "重複あり・決定不可" if assets.use_jp else "DUPLICATE - NOT READY"
    else:
      status = (
          ("決定済み" if app_state.setup_ready[player_index] else "選択中")
          if assets.use_jp
          else ("READY" if app_state.setup_ready[player_index] else "SELECTING")
      )
    status_color = (
        RED if not valid else GREEN if app_state.setup_ready[player_index] else CYAN
    )
    player_label = (
        ("自分" if assets.use_jp else "YOUR TEAM")
        if app_state.online_mode
        else f"{player_index + 1}P"
    )
    player_txt = assets.font_m.render(f"{player_label}   {status}", True, status_color)
    screen.blit(
        player_txt, player_txt.get_rect(center=(panel_x + panel_width // 2, 155))
    )
    for index, character in enumerate(app_state.teams[player_index]):
      rect = pygame_mod.Rect(panel_x, 195 + index * 100, panel_width, 85)
      selected = index == app_state.setup_slots[player_index]
      pygame_mod.draw.rect(
          screen, (75, 95, 120) if selected else PANEL_BG, rect, border_radius=8
      )
      duplicate = app_state.teams[player_index].count(character) > 1
      pygame_mod.draw.rect(
          screen,
          RED if duplicate else CYAN if selected else GRAY,
          rect,
          2,
          border_radius=8,
      )
      label = assets.font_m.render(
          f"{roles[index]}    < {character} >", True, WHITE
      )
      screen.blit(label, (rect.x + 15, rect.y + 8))
      cooldown_label = (
          f"{HASTE_RIFT_DELAY:.0f}s / {HASTE_SPECIAL_COOLDOWN:.0f}s"
          if character == "Haste" and index == 2
          else "0s / 8s stock" if character == "Drinker" and index == 2
          else f"{FIXED_COOLDOWNS[index]:.0f}s"
      )
      detail = assets.font_s.render(
          f"{descriptions[character][1 if index == 2 else 0]}   CD {cooldown_label}",
          True,
          YELLOW,
      )
      screen.blit(detail, (rect.x + 15, rect.y + 48))
  if app_state.online_mode:
    if app_state.setup_ready[0]:
      instructions = (
          "対戦相手のスキル選択が終わるまでお待ちください"
          if assets.use_jp
          else "Waiting for the other player to finish skill selection"
      )
    else:
      instructions = (
          "上下: 枠  左右: キャラ  下ボタン: 決定"
          if assets.use_jp
          else "Up/down: slot   Left/right: character   Bottom: ready"
      )
  elif not app_state.p2_is_cpu:
    instructions = (
        "各自のスティック: 編成  下ボタン: 決定  動かすと決定解除"
        if assets.use_jp
        else "Each stick: select   Bottom: ready   Move to change"
    )
  else:
    instructions = (
        "上下: 枠  左右: キャラ  下ボタン: 開始"
        if assets.use_jp
        else "Up/down: slot   Left/right: character   Bottom: start"
    )
  text = assets.font_m.render(instructions, True, WHITE)
  screen.blit(text, text.get_rect(center=(cx, 550)))
  if app_state.online_mode and app_state.online_message:
    msg_txt = assets.font_s.render(app_state.online_message, True, RED)
    screen.blit(msg_txt, msg_txt.get_rect(center=(cx, 590)))
  elif is_local_doubles:
    cpu_hint = f"CPU Lv{app_state.cpu_level}: {' / '.join(app_state.cpu_team)}"
    cpu_label = assets.font_s.render(cpu_hint, True, CYAN)
    screen.blit(cpu_label, cpu_label.get_rect(center=(cx, 590)))
  elif app_state.p2_is_cpu and not app_state.online_mode:
    cpu_label = assets.font_s.render(
        f"CPU Lv{app_state.cpu_level}: {app_state.cpu_team[0]} / {app_state.cpu_team[1]} / {app_state.cpu_team[2]} ({'メイン' if assets.use_jp else 'MAIN'})",
        True,
        CYAN,
    )
    screen.blit(cpu_label, cpu_label.get_rect(center=(cx, 590)))
  elif not app_state.online_mode:
    keyboard_hint = (
        "キーボード: 1P WASD・1 / 2P IJKL・7　1台操作: 左ボタンで切替"
        if assets.use_jp
        else "Keyboard: 1P WASD / 1, 2P IJKL / 7   One pad: X switches player"
    )
    keyboard_text = assets.font_s.render(keyboard_hint, True, WHITE)
    screen.blit(keyboard_text, keyboard_text.get_rect(center=(cx, 590)))
  cooldown_hint = (
      "サブスキルはクールタイムを共有"
      if assets.use_jp
      else "Sub skills share a cooldown"
  )
  cooldown_text = assets.font_s.render(cooldown_hint, True, YELLOW)
  screen.blit(cooldown_text, cooldown_text.get_rect(center=(cx, 620)))
  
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


