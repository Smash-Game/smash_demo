"""タイトル・ユーザー名・ロビー・編成・ポーズ・ゲームオーバー等のオーバーレイ画面描画。"""
from smash_demo.client.app.state import (
    current_online_gameover_choices,
    lobby_leave_choices,
    menu_choices,
    online_roster_has_matchup,
)
from smash_demo.client.presentation.theme import (
    BLUE,
    CYAN,
    GRAY,
    GREEN,
    PANEL_BG,
    RED,
    WHITE,
    YELLOW,
)
from smash_demo.shared.rules import (
    BASIC_HEAL_AMOUNT,
    BASIC_POWER_ATK_BONUS,
    BOOOM_BASIC_REGEN_DELAY_MULTIPLIER,
    CENTER_X,
    DOUBLES_BASIC_STAMINA_RECOVERY,
    FIXED_COOLDOWNS,
    HASTE_MAG_BONUS,
    HASTE_RIFT_DELAY,
    HASTE_SPECIAL_COOLDOWN,
    POWER_ATK_BONUS,
    team_is_valid,
)


def draw_howto_panel(
    screen, font_s, font_m, use_jp, pygame_mod=None, center_x: int = CENTER_X
) -> None:
  if pygame_mod is None:
    import pygame as pygame_mod
  panel_w, panel_h = 980, 390
  px = center_x - panel_w // 2
  py = 255
  pygame_mod.draw.rect(screen, PANEL_BG, (px, py, panel_w, panel_h), border_radius=12)
  pygame_mod.draw.rect(screen, CYAN, (px, py, panel_w, panel_h), 2, border_radius=12)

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
        ("  [power] 4秒間 ATK+20 ＆ 相手の接触ST削り増", RED),
        ("          （山札に power, speed 追加）", WHITE),
        ("  [speed] Break即解除・ST全快・4秒間 速度2倍", CYAN),
        ("          （山札に heal, speed 追加）", WHITE),
        ("", WHITE),
        ("■ SP と スマッシュボール（4枠目）", YELLOW),
        ("  ボール接触で削れたスタミナ分だけSPが溜まる！", WHITE),
        ("  SPが50（100%）溜まると [4] / [0] で発動可能！", YELLOW),
        ("  次にヒットするまで ボール速度2倍 ＆ ダメージ2倍！", RED),
    ]
  else:
    header = font_m.render("[ HOW TO PLAY & RULES ]", True, YELLOW)
    left_lines = [
        ("WIN CONDITION", YELLOW),
        ("  Hit the ball into the opponent's castle (side wall).", WHITE),
        ("  Reduce the opponent's HP (120) to 0 to win!", WHITE),
        ("", WHITE),
        ("CONTROLS", YELLOW),
        ("  1P: WASD or Hold Left Click to move / 1-4 Skills", WHITE),
        ("      Move faster the further the cursor is", WHITE),
        ("  2P: IJKL to move / 7, 8, 9, 0 Skills", WHITE),
        ("", WHITE),
        ("STAMINA & BREAK (STUN)", YELLOW),
        ("  Hit costs 4 ST (13 vs Smash), aura costs 5/s.", WHITE),
        ("  Recovers +4/s after 1s away. Spin also costs ST.", WHITE),
        ("  At 0 ST: Break for 3s (0.1x speed, no aura!)", RED),
    ]
    right_lines = [
        ("SKILL CARDS (Adds new cards to deck)", YELLOW),
        ("  [heal]  Restore 40 HP (Adds heal, power)", GREEN),
        ("  [power] +20 ATK & enemy ST drain / 4s", RED),
        ("          (Adds power, speed)", WHITE),
        ("  [speed] Cure Break, Max ST, 2x Speed / 4s", CYAN),
        ("          (Adds heal, speed)", WHITE),
        ("", WHITE),
        ("SP & SMASH BALL (Slot 4)", YELLOW),
        ("  Gain SP equal to Stamina spent on ball hits!", WHITE),
        ("  At 50 SP (100%), press [4] or [0] to activate!", YELLOW),
        ("  2x Ball Speed & 2x Damage until next hit!", RED),
    ]

  screen.blit(header, (center_x - header.get_width() // 2, py + 15))
  for idx, (text, col) in enumerate(left_lines):
    surf = font_s.render(text, True, col)
    screen.blit(surf, (px + 24, py + 56 + idx * 22))
  for idx, (text, col) in enumerate(right_lines):
    surf = font_s.render(text, True, col)
    screen.blit(surf, (center_x + 24, py + 56 + idx * 26))


def _make_overlay(pygame_mod, geom, alpha: int):
  overlay = pygame_mod.Surface((geom.width, geom.height), pygame_mod.SRCALPHA)
  overlay.fill((0, 0, 0, alpha))
  return overlay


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


def _draw_room_menu(pygame_mod, screen, geom, app_state, assets, _controllers) -> None:
  screen.blit(_make_overlay(pygame_mod, geom, 220), (0, 0))
  cx, cy = geom.center_x, geom.height // 2
  title = assets.font_l.render("ONLINE ROOM", True, CYAN)
  screen.blit(title, title.get_rect(center=(cx, cy - 150)))
  choices = (
      ("ルームを作成", "ルームコードで参加")
      if assets.use_jp
      else ("Create a room", "Join with a room code")
  )
  for index, label in enumerate(choices):
    rect = pygame_mod.Rect(cx - 220, cy - 65 + index * 75, 440, 56)
    selected = index == app_state.room_menu_selection
    pygame_mod.draw.rect(
        screen, (75, 95, 120) if selected else PANEL_BG, rect, border_radius=8
    )
    pygame_mod.draw.rect(screen, CYAN if selected else GRAY, rect, 2, border_radius=8)
    text = assets.font_m.render(label, True, WHITE)
    screen.blit(text, text.get_rect(center=rect.center))
  hint = (
      "上下で選択 / Enter・下ボタンで決定 / Escで戻る"
      if assets.use_jp
      else "Up/down to select / Enter or bottom button / Esc to back"
  )
  text = assets.font_s.render(hint, True, YELLOW)
  screen.blit(text, text.get_rect(center=(cx, cy + 125)))
  name_label = (
      f"ユーザー名: {app_state.player_name}"
      if assets.use_jp
      else f"Username: {app_state.player_name}"
  )
  name_txt = assets.font_s.render(name_label, True, WHITE)
  screen.blit(name_txt, name_txt.get_rect(center=(cx, cy + 165)))


def _draw_room_code(pygame_mod, screen, geom, app_state, assets, _controllers) -> None:
  screen.blit(_make_overlay(pygame_mod, geom, 220), (0, 0))
  cx, cy = geom.center_x, geom.height // 2
  title = assets.font_l.render("JOIN ROOM", True, CYAN)
  screen.blit(title, title.get_rect(center=(cx, cy - 125)))
  prompt = (
      "6文字のルームコードを入力" if assets.use_jp else "Enter the 6-character room code"
  )
  text = assets.font_m.render(prompt, True, WHITE)
  screen.blit(text, text.get_rect(center=(cx, cy - 45)))
  code_text = assets.font_l.render(app_state.room_code.ljust(6, "_"), True, YELLOW)
  screen.blit(code_text, code_text.get_rect(center=(cx, cy + 20)))
  hint = (
      "英数字を入力 / Backspaceで修正 / Enterで決定 / Escで戻る"
      if assets.use_jp
      else "Type the code / Backspace to edit / Enter to confirm / Esc to back"
  )
  text = assets.font_s.render(hint, True, WHITE)
  screen.blit(text, text.get_rect(center=(cx, cy + 105)))


def _draw_room_lobby(pygame_mod, screen, geom, app_state, assets, _controllers) -> None:
  screen.blit(_make_overlay(pygame_mod, geom, 220), (0, 0))
  cx, cy = geom.center_x, geom.height // 2
  client = app_state.online_client
  title = assets.font_l.render(f"ROOM {client.room_code}", True, CYAN)
  screen.blit(title, title.get_rect(center=(cx, 85)))
  if client.phase == "finished":
    hint = (
        "試合終了処理中... まもなくロビーに戻ります"
        if assets.use_jp
        else "Finishing match... returning to lobby shortly"
    )
  elif client.phase == "team_select":
    hint = (
        "選ばれた2人がスキルを編成中です"
        if assets.use_jp
        else "The selected players are choosing their skills"
    )
  elif client.is_owner:
    hint = (
        "参加者に1P・2P・観戦を設定し、Spaceで進む"
        if assets.use_jp
        else "Assign 1P, 2P or spectator, then press Space"
    )
  else:
    hint = (
        "ルーム作成者が参加者のロールを設定しています"
        if assets.use_jp
        else "Waiting for the room creator to assign roles"
    )
  text = assets.font_m.render(hint, True, WHITE)
  screen.blit(text, text.get_rect(center=(cx, 135)))
  for index, member in enumerate(client.roster):
    rect = pygame_mod.Rect(cx - 300, 175 + index * 45, 600, 38)
    selected = client.is_owner and index == app_state.lobby_cursor
    pygame_mod.draw.rect(
        screen, (75, 95, 120) if selected else PANEL_BG, rect, border_radius=6
    )
    pygame_mod.draw.rect(screen, CYAN if selected else GRAY, rect, 2, border_radius=6)
    labels = [member.get("name", f"Player {member.get('id', '?')}")]
    if member.get("id") == client.member_id:
      labels.append("YOU" if not assets.use_jp else "自分")
    if member.get("owner"):
      labels.append("HOST" if not assets.use_jp else "作成者")
    role = member.get("room_role", "spectator")
    if role in ("1P", "2P"):
      labels.append(role)
    else:
      labels.append("観戦" if assets.use_jp else "SPECTATE")
    if member.get("ready"):
      labels.append("準備OK" if assets.use_jp else "READY")
    row = assets.font_m.render("   ".join(labels), True, WHITE)
    screen.blit(row, row.get_rect(center=rect.center))
  if client.phase == "finished":
    controls = (
        "しばらくお待ちください (Esc/B: 退出)"
        if assets.use_jp
        else "Please wait (Esc/B: leave)"
    )
  elif client.phase == "team_select":
    controls = (
        "対戦者のスキル編成が終わるまでお待ちください"
        if assets.use_jp
        else "Waiting for both selected players to finish skill selection"
    )
  elif client.is_owner:
    controls = (
        "上下・左スティック: 選択 / Enter・A:ロール変更 / Space・X:スキル選択へ / B:退出"
        if assets.use_jp
        else "Up/down or stick: select / Enter/A: change role / Space/X: choose skills / B: leave"
    )
  else:
    controls = (
        "試合中は観戦できます。対戦開始までお待ちください。"
        if assets.use_jp
        else "You can spectate the match. Waiting for the next round."
    )
  text = assets.font_s.render(controls, True, YELLOW)
  screen.blit(text, text.get_rect(center=(cx, 565)))
  if client.last_result:
    result = assets.font_m.render(
        f"前回の結果: {client.last_result}"
        if assets.use_jp
        else f"Last result: {client.last_result}",
        True,
        GREEN,
    )
    screen.blit(result, result.get_rect(center=(cx, 610)))
  if app_state.online_message:
    status = assets.font_s.render(app_state.online_message, True, WHITE)
    screen.blit(status, status.get_rect(center=(cx, 650)))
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


def _draw_connecting(pygame_mod, screen, geom, app_state, assets, _controllers) -> None:
  screen.blit(_make_overlay(pygame_mod, geom, 220), (0, 0))
  cx, cy = geom.center_x, geom.height // 2
  title = assets.font_l.render("ONLINE", True, CYAN)
  screen.blit(title, title.get_rect(center=(cx, cy - 95)))
  message = assets.font_m.render(
      app_state.online_message or "Waiting for opponent...", True, WHITE
  )
  screen.blit(message, message.get_rect(center=(cx, cy - 15)))
  address = assets.font_s.render(
      f"{app_state.server_address}   [ESC / Options: Back]", True, YELLOW
  )
  screen.blit(address, address.get_rect(center=(cx, cy + 35)))
  client = app_state.online_client
  if client and client.room_code:
    room_label = (
        f"ルームコード: {client.room_code}"
        if assets.use_jp
        else f"Room code: {client.room_code}"
    )
    room_text = assets.font_m.render(room_label, True, YELLOW)
    screen.blit(room_text, room_text.get_rect(center=(cx, cy + 82)))


def _draw_setup(pygame_mod, screen, geom, app_state, assets, _controllers) -> None:
  screen.blit(_make_overlay(pygame_mod, geom, 225), (0, 0))
  cx = geom.center_x
  cy = geom.height // 2
  heading = "固定スキル編成" if assets.use_jp else "FIXED SKILL TEAM"
  heading_txt = assets.font_l.render(heading, True, WHITE)
  screen.blit(heading_txt, heading_txt.get_rect(center=(cx, 100)))
  roles = (
      ("基礎1 / 左ボタン", "基礎2 / 上ボタン", "特殊 / 右ボタン")
      if assets.use_jp
      else ("BASIC 1 / LEFT", "BASIC 2 / TOP", "SPECIAL / RIGHT")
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
        f"CPU Lv{app_state.cpu_level}: {app_state.cpu_team[0]} / {app_state.cpu_team[1]} / {app_state.cpu_team[2]} (SPECIAL)",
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
      "基礎スキルはクールタイムを共有"
      if assets.use_jp
      else "Basic skills share a cooldown"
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


def _draw_help_overlay(pygame_mod, screen, geom, _app_state, assets, _controllers) -> None:
  screen.blit(_make_overlay(pygame_mod, geom, 195), (0, 0))
  pause_str = (
      "PAUSE - [SPACE] キーで試合に戻る"
      if assets.use_jp
      else "PAUSED - Press [SPACE] to Resume"
  )
  p_txt = assets.font_l.render(pause_str, True, YELLOW)
  screen.blit(p_txt, (geom.center_x - p_txt.get_width() // 2, 130))
  draw_howto_panel(
      screen,
      assets.font_s,
      assets.font_m,
      assets.use_jp,
      pygame_mod=pygame_mod,
      center_x=geom.center_x,
  )


def _draw_options(pygame_mod, screen, geom, app_state, assets, _controllers) -> None:
  screen.blit(_make_overlay(pygame_mod, geom, 220), (0, 0))
  cx, cy = geom.center_x, geom.height // 2
  title = assets.font_l.render("OPTIONS", True, YELLOW)
  screen.blit(title, title.get_rect(center=(cx, cy - 130)))
  choices = (
      ("コントローラー接続", "キー設定", "前の画面に戻る", "ホームに戻る")
      if assets.use_jp
      else ("Controller connection", "Key settings", "Back to previous screen", "Back to home")
  )
  for index, label in enumerate(choices):
    rect = pygame_mod.Rect(cx - 180, cy - 100 + index * 58, 360, 50)
    selected = index == app_state.options_selection
    pygame_mod.draw.rect(
        screen, (85, 105, 135) if selected else PANEL_BG, rect, border_radius=8
    )
    pygame_mod.draw.rect(screen, WHITE if selected else GRAY, rect, 2, border_radius=8)
    text = assets.font_m.render(
        label, True, WHITE if selected else (170, 175, 185)
    )
    screen.blit(text, text.get_rect(center=rect.center))


def _draw_pairing(pygame_mod, screen, geom, _app_state, assets, controllers) -> None:
  screen.blit(_make_overlay(pygame_mod, geom, 225), (0, 0))
  cx = geom.center_x
  title = assets.font_l.render("CONTROLLER CONNECTION", True, WHITE)
  screen.blit(title, title.get_rect(center=(cx, 180)))
  hint = (
      "ホームボタンを1P、2Pの順に押してください"
      if assets.use_jp
      else "Press Home on the 1P controller, then 2P"
  )
  hint_text = assets.font_m.render(hint, True, YELLOW)
  screen.blit(hint_text, hint_text.get_rect(center=(cx, 260)))
  fallback = (
      "反応しない場合は下ボタンでも登録できます"
      if assets.use_jp
      else "If Home is unavailable, use the bottom button"
  )
  fallback_text = assets.font_m.render(fallback, True, WHITE)
  screen.blit(fallback_text, fallback_text.get_rect(center=(cx, 300)))
  for index, device_id in enumerate(controllers.assignments):
    connected = device_id in controllers.devices
    status = (
        ("登録済み" if connected else "待機中")
        if assets.use_jp
        else ("CONNECTED" if connected else "WAITING")
    )
    label = assets.font_l.render(
        f"{index + 1}P: {status}", True, CYAN if connected else GRAY
    )
    screen.blit(label, label.get_rect(center=(cx, 380 + index * 65)))
  back = "Options / Enter: 戻る" if assets.use_jp else "Options / Enter: Back"
  back_text = assets.font_m.render(back, True, WHITE)
  screen.blit(back_text, back_text.get_rect(center=(cx, 550)))


def _draw_paused(pygame_mod, screen, geom, app_state, assets, _controllers) -> None:
  screen.blit(_make_overlay(pygame_mod, geom, 195), (0, 0))
  cx, cy = geom.center_x, geom.height // 2
  is_online = app_state.online_client is not None
  title = assets.font_l.render("ONLINE MENU" if is_online else "PAUSE", True, YELLOW)
  screen.blit(title, title.get_rect(center=(cx, cy - 170)))
  if is_online:
    choices = (
        ("ゲーム再開", "再戦する", "キー設定", "タイトルへ戻る")
        if assets.use_jp
        else ("Resume match", "Rematch", "Key settings", "Return to title")
    )
  else:
    choices = (
        ("再開する", "対戦をやり直す", "コントローラー接続", "対戦設定に戻る", "ホームに戻る")
        if assets.use_jp
        else (
            "Resume",
            "Restart match",
            "Controller connection",
            "Back to match setup",
            "Back to home",
        )
    )
  for index, label in enumerate(choices):
    rect = pygame_mod.Rect(cx - 220, cy - 120 + index * 57, 440, 48)
    selected = index == app_state.pause_selection
    pygame_mod.draw.rect(
        screen, (85, 105, 135) if selected else PANEL_BG, rect, border_radius=8
    )
    pygame_mod.draw.rect(screen, WHITE if selected else GRAY, rect, 2, border_radius=8)
    text = assets.font_m.render(
        label, True, WHITE if selected else (170, 175, 185)
    )
    screen.blit(text, text.get_rect(center=rect.center))
  if is_online and not app_state.online_client.is_pause_owner:
    hint = "ポーズした側の操作を待っています" if assets.use_jp else "Waiting for the player who paused"
  elif is_online:
    hint = "上下で選択 / 決定で実行" if assets.use_jp else "Use Up/Down to choose, Confirm to apply"
  else:
    hint = (
        "左スティック上下: 選択 / 下ボタン: 決定 / Options: 再開"
        if assets.use_jp
        else "Left stick: Select / Bottom button: Confirm / Options: Resume"
    )
  hint_txt = assets.font_s.render(hint, True, WHITE)
  screen.blit(hint_txt, hint_txt.get_rect(center=(cx, cy + 185)))


def _draw_gameover(pygame_mod, screen, geom, app_state, assets, _controllers) -> None:
  screen.blit(_make_overlay(pygame_mod, geom, 180), (0, 0))
  cx, cy = geom.center_x, geom.height // 2
  w_txt = assets.font_l.render(app_state.winner or "", True, YELLOW)
  screen.blit(w_txt, (cx - w_txt.get_width() // 2, cy - 125))
  client = app_state.online_client
  if client is not None:
    disconnected, choices = current_online_gameover_choices(app_state, assets.use_jp)
    app_state.gameover_selection = min(app_state.gameover_selection, len(choices) - 1)
    if disconnected:
      status = (
          "サーバーとの接続が切れました"
          if assets.use_jp
          else "Disconnected from server"
      )
    elif app_state.online_rematch_pending:
      status = "再試合の準備中..." if assets.use_jp else "Preparing rematch..."
    elif client.is_owner and online_roster_has_matchup(client.roster):
      status = "次の操作を選択してください" if assets.use_jp else "Choose what to do next"
    elif client.is_owner:
      status = (
          "対戦相手が退出したためロビーに戻ってください"
          if assets.use_jp
          else "Opponent left. Return to the lobby."
      )
    else:
      status = (
          "ホストの操作を待つか、ロビーに戻れます"
          if assets.use_jp
          else "Wait for the host or return to the lobby"
      )
    text = assets.font_m.render(status, True, WHITE)
    screen.blit(text, text.get_rect(center=(cx, cy - 60)))
    for index, (_, label) in enumerate(choices):
      rect = pygame_mod.Rect(cx - 220, cy - 15 + index * 55, 440, 46)
      selected = index == app_state.gameover_selection
      pygame_mod.draw.rect(
          screen, (85, 105, 135) if selected else PANEL_BG, rect, border_radius=8
      )
      pygame_mod.draw.rect(screen, WHITE if selected else GRAY, rect, 2, border_radius=8)
      txt = assets.font_m.render(
          label, True, WHITE if selected else (170, 175, 185)
      )
      screen.blit(txt, txt.get_rect(center=rect.center))
    hint = (
        "上下・左スティック: 選択 / Enter・下ボタン: 決定 / Esc: 退出"
        if assets.use_jp
        else "Up/down or stick: Select / Enter or bottom button: Confirm / Esc: Leave"
    )
  else:
    has_setup = app_state.fixed_mode or app_state.doubles_mode
    choices = (
        (
            "再戦する",
            "スキルを変更して再戦" if has_setup else "モードを選んで再戦",
            "対戦設定に戻る",
            "ホームに戻る",
        )
        if assets.use_jp
        else (
            "Rematch",
            "Change skills and rematch" if has_setup else "Choose mode and rematch",
            "Back to match setup",
            "Back to home",
        )
    )
    for index, label in enumerate(choices):
      rect = pygame_mod.Rect(cx - 220, cy - 25 + index * 55, 440, 46)
      selected = index == app_state.gameover_selection
      pygame_mod.draw.rect(
          screen, (85, 105, 135) if selected else PANEL_BG, rect, border_radius=8
      )
      pygame_mod.draw.rect(screen, WHITE if selected else GRAY, rect, 2, border_radius=8)
      txt = assets.font_m.render(
          label, True, WHITE if selected else (170, 175, 185)
      )
      screen.blit(txt, txt.get_rect(center=rect.center))
    hint = (
        "左スティック上下: 選択 / 下ボタン: 決定"
        if assets.use_jp
        else "Left stick: Select / Bottom button: Confirm"
    )
  hint_txt = assets.font_s.render(hint, True, WHITE)
  screen.blit(hint_txt, hint_txt.get_rect(center=(cx, cy + 210)))
  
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


_OVERLAY_RENDERERS = {
    "username": _draw_username,
    "title": _draw_title,
    "room_menu": _draw_room_menu,
    "room_code": _draw_room_code,
    "room_lobby": _draw_room_lobby,
    "doubles_setup": _draw_doubles_setup,
    "connecting": _draw_connecting,
    "setup": _draw_setup,
    "options": _draw_options,
    "pairing": _draw_pairing,
    "paused": _draw_paused,
    "gameover": _draw_gameover,
}


def draw_overlay(pygame_mod, screen, geom, app_state, assets, controllers) -> None:
  if app_state.state == "playing" and app_state.show_help_in_game:
    _draw_help_overlay(pygame_mod, screen, geom, app_state, assets, controllers)
    return
  if app_state.state == "keybinds":
    client = app_state.online_client
    if client is not None and app_state.key_config_return == "paused":
      local_device_id = controllers.assignments[0]
      app_state.key_config.draw_online(
          screen, client.pid, client.pause_key_config_bindings, local_device_id,
          assets.font_s, assets.font_m, assets.font_l, geom.width, geom.height,
          geom.center_x, PANEL_BG, WHITE, GRAY, CYAN, YELLOW, assets.use_jp,
      )
    else:
      app_state.key_config.draw(
          screen, controllers, assets.font_s, assets.font_m, assets.font_l,
          geom.width, geom.height, geom.center_x, PANEL_BG, WHITE, GRAY, CYAN,
          YELLOW, assets.use_jp,
      )
    if (
        client is not None
        and app_state.key_config_return == "paused"
        and client.pause_key_config_ready
    ):
      waiting_text = (
          "相手の決定を待っています"
          if assets.use_jp
          else "Waiting for the other player to confirm"
      )
      rendered = assets.font_m.render(waiting_text, True, YELLOW)
      screen.blit(rendered, rendered.get_rect(center=(geom.center_x, geom.height - 72)))
    return
  renderer = _OVERLAY_RENDERERS.get(app_state.state)
  if renderer is not None:
    renderer(pygame_mod, screen, geom, app_state, assets, controllers)
