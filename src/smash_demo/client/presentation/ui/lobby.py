"""Room creation, room code, lobby, and connection screens."""
from smash_demo.client.app.state import lobby_leave_choices
from smash_demo.client.presentation.theme import CYAN, GRAY, GREEN, PANEL_BG, WHITE, YELLOW
from smash_demo.client.presentation.ui.menu_common import _make_overlay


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


