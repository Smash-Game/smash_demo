"""ヘルプ・設定・ペアリング・ポーズ・ゲームオーバー画面。"""
from smash_demo.client.app.state import (
    current_online_gameover_choices,
    cpu_level_label,
    lobby_leave_choices,
    online_roster_has_matchup,
)
from smash_demo.client.presentation.theme import CYAN, GRAY, GREEN, PANEL_BG, RED, WHITE, YELLOW
from smash_demo.client.presentation.ui.menu_common import _make_overlay, draw_howto_panel


def _draw_help_overlay(pygame_mod, screen, geom, app_state, assets, _controllers) -> None:
  screen.blit(_make_overlay(pygame_mod, geom, 195), (0, 0))
  key_name = pygame_mod.key.name(app_state.key_config.keyboard_help_key).upper()
  pause_str = (
      f"PAUSE - [{key_name}] または Options ボタンで戻る"
      if assets.use_jp
      else f"PAUSED - Press [{key_name}] or Options to resume"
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
      key_config=app_state.key_config,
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
  from smash_demo.client.input.controller import KEYBOARD_DEVICE, KEY_MOUSE_DEVICE
  screen.blit(_make_overlay(pygame_mod, geom, 225), (0, 0))
  cx = geom.center_x
  title = assets.font_l.render("DEVICE CONNECTION", True, WHITE)
  screen.blit(title, title.get_rect(center=(cx, 180)))
  hint = (
      "1P、2Pの順に登録してください"
      if assets.use_jp
      else "Register devices in 1P, 2P order"
  )
  hint_text = assets.font_m.render(hint, True, YELLOW)
  screen.blit(hint_text, hint_text.get_rect(center=(cx, 260)))
  fallback = (
      "コントローラー: ホーム / 下ボタン"
      if assets.use_jp
      else "Controller: Home / bottom button"
  )
  fallback_text = assets.font_m.render(fallback, True, WHITE)
  screen.blit(fallback_text, fallback_text.get_rect(center=(cx, 300)))
  keyboard_hint = ("Space: キーボード / 左クリック: キーマウ" if assets.use_jp
                   else "Space: Keyboard / Left click: Key + Mouse")
  keyboard_text = assets.font_m.render(keyboard_hint, True, WHITE)
  screen.blit(keyboard_text, keyboard_text.get_rect(center=(cx, 335)))
  for index, device_id in enumerate(controllers.assignments):
    connected = device_id in controllers.devices or device_id in (KEYBOARD_DEVICE, KEY_MOUSE_DEVICE)
    status = (
        ("登録済み" if connected else "待機中")
        if assets.use_jp
        else ("CONNECTED" if connected else "WAITING")
    )
    if device_id == KEYBOARD_DEVICE:
      status = "キーボード" if assets.use_jp else "KEYBOARD"
    elif device_id == KEY_MOUSE_DEVICE:
      status = "キーマウ" if assets.use_jp else "KEY + MOUSE"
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
  if getattr(app_state, "rating_match_id", None):
    warning = ("再戦・退出は敗北扱い / 参加費を失います" if assets.use_jp
               else "Restart or exit counts as a loss and costs the fee")
    text = assets.font_s.render(warning, True, RED)
    screen.blit(text, text.get_rect(center=(cx, cy - 145)))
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
    if getattr(app_state, "tutorial", None):
      choices = (("再開する", "ステージをやり直す", "コントローラー接続", "ステージ選択に戻る", "ホームに戻る")
                 if assets.use_jp else ("Resume", "Retry stage", "Controller connection", "Stage select", "Return home"))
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
  winner = app_state.winner or ""
  if not assets.use_jp:
    for level in range(1, 6):
      winner = winner.replace(f"CPU {cpu_level_label(level)}", f"CPU {cpu_level_label(level, False)}")
  w_txt = assets.font_l.render(winner, True, YELLOW)
  screen.blit(w_txt, (cx - w_txt.get_width() // 2, cy - 125))
  result = getattr(app_state, "rating_result", None)
  if getattr(app_state, "rating_mode", False) and result:
    from smash_demo.client.presentation.ui.mastery_result import draw_mastery_result
    draw_mastery_result(pygame_mod, screen, app_state, assets)
  if getattr(app_state, "rating_error", ""):
    text = assets.font_s.render(app_state.rating_error, True, RED)
    screen.blit(text, text.get_rect(center=(cx, cy + 245)))
  store = getattr(app_state, 'mastery_store', None)
  if store is not None and store.backup_error:
    text = assets.font_s.render('BACKUP FAILED: ' + store.backup_error, True, RED)
    screen.blit(text, text.get_rect(center=(cx, cy + 270)))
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
    casual_replay = bool(not getattr(app_state, 'rating_mode', False) and getattr(app_state, 'casual_replay_result_id', None))
    choices = (
        (("同じ条件で再戦", "編成選択へ戻る", "マイページ", "リプレイ再生", "お気に入り切替", "クリップ作成")
         if assets.use_jp else
         ("Rematch", "Change team", "My page", "Play replay", "Toggle favorite", "Create clip"))
        if getattr(app_state, 'rating_mode', False) or casual_replay else (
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
    ))
    if casual_replay:
      recorder = app_state.replay_recorder
      saving = recorder is not None and recorder.thread.is_alive()
      failed = recorder is not None and recorder.failed
      status = ('リプレイ保存失敗' if failed else 'リプレイ保存中...' if saving else 'リプレイ保存済み') if assets.use_jp else ('Replay save failed' if failed else 'Saving replay...' if saving else 'Replay saved')
      text = assets.font_s.render(status, True, RED if failed else GREEN)
      screen.blit(text, text.get_rect(center=(cx, cy - 65)))
    for index, label in enumerate(choices):
      compact = getattr(app_state, 'rating_mode', False) or casual_replay
      rect = pygame_mod.Rect(cx - 220, cy - 25 + index * (43 if compact else 55), 440, 38 if compact else 46)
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
  screen.blit(hint_txt, hint_txt.get_rect(center=(cx, cy + (245 if getattr(app_state, 'rating_mode', False) or (client is None and casual_replay) else 210))))
  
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


