"""画面遷移およびメニュー・ポーズ・結果操作。"""
import random
import sqlite3

from smash_demo.client.app.online_session import (
    leave_online_session,
    start_lobby_match,
)
from smash_demo.client.app.match_factory import create_match_entities
from smash_demo.client.app.state import (
    SETUP_DUPLICATE_MESSAGE_DURATION,
    SETUP_ORDER, SETUP_CHOICES, RANDOM_PICK, team_selection_valid,
    current_online_gameover_choices,
    online_roster_has_matchup,
)
from smash_demo.client.input import KeyConfig, validate_username
from smash_demo.shared.rules import CHARACTERS, team_is_valid




def confirm_username(app_state, use_jp):
  if app_state.ime_text:
    return
  name = app_state.player_name if app_state.player_name.strip() else "Player"
  validated_name, app_state.player_name_error = validate_username(name, use_jp, 24)
  if not app_state.player_name_error:
    store = getattr(app_state, "mastery_store", None)
    if store is not None:
      try:
        if store.profile() is None:
          store.create_profile(validated_name)
        else:
          store.rename(validated_name)
      except (OSError, ValueError, sqlite3.Error) as exc:
        app_state.player_name_error = f"Profile save failed: {exc}"
        return
    app_state.player_name = validated_name
    app_state.state = "title"


def reset_setup_navigation(app_state):
  app_state.setup_modes = ["top", "top"]
  app_state.setup_grid = [0, 0]
  app_state.setup_picks = [[], []]
  app_state.setup_error_until = [0.0, 0.0]


def setup_move(app_state, player, vertical=0, horizontal=0):
  if app_state.setup_ready[player]:
    return
  if app_state.setup_modes[player] == "top":
    if vertical:
      app_state.setup_slots[player] = max(0, min(4, app_state.setup_slots[player] + vertical))
  else:
    index = app_state.setup_grid[player]
    if horizontal:
      index = max(0, min(len(SETUP_CHOICES) - 1, index + horizontal))
    if vertical:
      index = max(0, min(len(SETUP_CHOICES) - 1, index + 4 * vertical))
    app_state.setup_grid[player] = index


def setup_confirm(app_state, player):
  import time
  if app_state.setup_ready[player]:
    return False
  mode = app_state.setup_modes[player]
  cursor = app_state.setup_slots[player]
  if mode == "top":
    if cursor == 4:
      return True
    app_state.setup_modes[player] = "quick" if cursor == 0 else "replace"
    app_state.setup_picks[player] = []
    if cursor:
      app_state.setup_grid[player] = SETUP_CHOICES.index(app_state.selection_team(player)[SETUP_ORDER[cursor - 1]])
    return False
  character = SETUP_CHOICES[app_state.setup_grid[player]]
  if mode == "quick":
    picks = app_state.setup_picks[player]
    if character != RANDOM_PICK and character in picks:
      app_state.setup_error_until[player] = time.monotonic() + SETUP_DUPLICATE_MESSAGE_DURATION
      return False
    app_state.setup_error_until[player] = 0.0
    picks.append(character)
    if len(picks) == 3:
      # Online currently sends concrete teams through its existing protocol.
      pool = [c for c in CHARACTERS if c not in picks]
      draws = iter(random.sample(pool, picks.count(RANDOM_PICK))) if app_state.online_mode else None
      for index, choice in zip(SETUP_ORDER, picks):
        if choice == RANDOM_PICK and draws is not None:
          choice = next(draws)
        app_state.selection_team(player)[index] = choice
      app_state.setup_modes[player] = "top"
      app_state.setup_slots[player] = 4
  else:
    slot = SETUP_ORDER[cursor - 1]
    team = app_state.selection_team(player)
    if character == RANDOM_PICK and app_state.online_mode:
      character = random.choice([c for c in CHARACTERS if c not in team])
    if character != RANDOM_PICK and character in team:
      other = team.index(character)
      team[other], team[slot] = team[slot], team[other]
    else:
      team[slot] = character
    app_state.setup_modes[player] = "top"
  return False


def setup_back(app_state, player):
  mode = app_state.setup_modes[player]
  if mode == "quick" and app_state.setup_picks[player]:
    app_state.setup_picks[player].pop()
    return True
  if mode != "top":
    app_state.setup_modes[player] = "top"
    return True
  if app_state.setup_ready[player] and not app_state.online_mode:
    app_state.setup_ready[player] = False
    return True
  return False


def back_to_title(app_state) -> None:
  from smash_demo.client.app.casual_replay import finish as finish_casual_replay
  finish_casual_replay(app_state)
  if getattr(app_state, "rating_match_id", None):
    from smash_demo.client.app.rated_match import finish
    completed = app_state.state == "gameover"
    if not finish(app_state, completed and app_state.rating_won is True, abandoned=not completed):
      return
  from smash_demo.client.app.tutorial import end_tutorial
  end_tutorial(app_state)
  leave_online_session(app_state)
  app_state.picker = ""
  app_state.state = "title"
  app_state.menu_stage, app_state.menu_cursor = "mode", 0
  app_state.rating_mode = False
  app_state.casual_replay_result_id = None

def proceed_to_setup(app_state, assets, pygame_mod) -> None:
  if app_state.doubles_mode:
    app_state.doubles_cpu_teams = [list(app_state.cpu_team) for _ in range(4)]
  if app_state.fixed_mode or app_state.doubles_mode:
    app_state.setup_player = 0
    app_state.setup_slot = 0
    app_state.setup_slots = [0, 0]
    reset_setup_navigation(app_state)
    app_state.setup_ready = [False, False]
    app_state.state = "setup"
  else:
    create_match_entities(pygame_mod, app_state, assets)
    app_state.winner = None
    app_state.show_help_in_game = False
    app_state.state = "playing"

def open_panels(app, page):
  app.setup_page = page
  app.teams = [app.pending_teams[app.panel_seat(i)].copy() for i in range(2)]
  app.setup_player = 0
  app.setup_player = app.panel_for(1) or 0
  app.setup_slot = 0
  app.setup_slots = [0, 0]
  app.setup_ready = [False, False]
  app.p2_is_cpu = False
  reset_setup_navigation(app)
  app.state = "setup"


def local_confirm(app, assets, pg):
  cursor = app.menu_cursor
  if app.picker:
    seat = app.picker_seat
    if app.picker == "role" and cursor == 2:
      app.picker = "level"
      app.menu_cursor = (app.levels[seat] if app.levels[seat] > 0 else 3) - 1
      return
    value = cursor + 1 if app.picker == "level" else -cursor
    if value <= 0 and value in app.levels:
      app.levels[app.levels.index(value)] = app.levels[seat]
    app.levels[seat] = value
    if app.rating_mode:
      app.cpu_level = value
    app.picker = ""
    app.menu_cursor = seat
  elif app.rating_mode and cursor == 0:
    return
  elif app.rating_mode and cursor == 1:
    app.picker_seat = cursor
    app.picker = "level"
    app.menu_cursor = app.levels[cursor] - 1
  elif cursor < len(app.levels):
    app.picker_seat = cursor
    app.picker = "role"
    app.menu_cursor = 2 if app.levels[cursor] > 0 else -app.levels[cursor]
  elif app.local_mode == "card":
    start_after_setup(app, pg, assets)
  else:
    app.pending_teams = [t.copy() for t in app.custom_teams]
    open_panels(app, 0)


def confirm_panel(app, panel, pg, assets):
  app.setup_ready[panel] = team_selection_valid(app.teams[panel])
  if not all(app.setup_ready):
    app.setup_player = 1 - panel
    return
  for i in range(2):
    app.pending_teams[app.panel_seat(i)] = app.teams[i].copy()
  if app.doubles_mode and app.setup_page == 0:
    open_panels(app, 1)
    return
  if app.rating_mode:
    app.rating_teams = [team.copy() for team in app.pending_teams]
  else:
    app.local_teams[app.local_mode] = app.pending_teams
  start_after_setup(app, pg, assets)


def start_after_setup(app, pg, assets):
  if app.custom_match:
    app.p2_is_cpu = app.levels[len(app.levels)//2] > 0
    if app.rating_mode:
      app.cpu_level = app.levels[1]
  create_match_entities(pg, app, assets)
  if getattr(app, "rating_mode", False):
    from smash_demo.client.app.rated_match import start
    if not start(app):
      if app.state == 'setup' and app.custom_match:
        app.p2_is_cpu = False
        app.setup_ready = [False, False]
        app.setup_player = 0
      return
  else:
    from smash_demo.client.app.casual_replay import start as start_casual_replay
    start_casual_replay(app)
  app.winner = None
  app.show_help_in_game = False
  app.state = "playing"


def menu_confirm(app_state, assets, pygame_mod) -> None:
  stage = app_state.menu_stage
  cursor = app_state.menu_cursor
  if stage == "mode":
    if cursor == 5:
      if app_state.mastery_store is not None:
        from smash_demo.client.app.mypage import snapshot
        app_state.mypage_cache = snapshot(app_state.mastery_store, getattr(app_state, 'replay_root', None))
        app_state.mypage_tab = 0
        app_state.mypage_selection = 0
        app_state.mypage_detail = None
        app_state.mypage_search = ''
        app_state.mypage_searching = False
        app_state.mypage_sort = 0
        app_state.selected_replays.clear()
        app_state.history_sort = 0
        app_state.history_filter = 0
        app_state.history_offset = 0
        app_state.mypage_statistics = None
        app_state.state = "mypage"
      else:
        app_state.rating_error = "プロフィール保存先を利用できません"
      return
    if cursor == 0:
      from smash_demo.client.app.rated_match import recover
      if not recover(app_state):
        return
      app_state.rating_mode = True
      app_state.fixed_mode = True
      app_state.doubles_mode = False
      app_state.online_mode = False
      app_state.p2_is_cpu = True
      app_state.rating_levels = [0, max(1, min(5, app_state.rating_levels[1]))]
      app_state.cpu_level = app_state.rating_levels[1]
      app_state.menu_stage, app_state.menu_cursor = "local", 1
      return
    app_state.rating_mode = False
    if cursor == 4:
      from smash_demo.client.app.ranking import RankingSession
      if app_state.ranking is None:
        app_state.ranking = RankingSession()
      elif not app_state.ranking.busy:
        app_state.ranking.refresh()
      app_state.online_mode = False
      app_state.state = "ranking"
      return
    if cursor == 3:
      from smash_demo.client.app.tutorial import start_tutorial
      start_tutorial(app_state, assets, pygame_mod)
      app_state.menu_cursor = 0
      return
    app_state.fixed_mode = True
    app_state.doubles_mode = False
    app_state.online_mode = cursor == 2
    if app_state.online_mode:
      app_state.p2_is_cpu = False
      app_state.room_menu_selection = 0
      app_state.state = "room_menu"
    else:
      app_state.menu_stage = "local"
  elif stage == "opponent":
    app_state.online_mode = cursor == 1 and app_state.fixed_mode
    if app_state.online_mode:
      app_state.p2_is_cpu = False
      app_state.room_menu_selection = 0
      app_state.state = "room_menu"
    else:
      app_state.menu_stage = "local"
  elif stage == "local":
    local_confirm(app_state, assets, pygame_mod)
    return
  elif stage == "level":
    app_state.cpu_level = cursor + 1
    if app_state.fixed_mode or app_state.doubles_mode:
      app_state.menu_stage = "cpu_team"
    else:
      proceed_to_setup(app_state, assets, pygame_mod)
  elif stage == "cpu_team":
    if cursor == 0:
      app_state.cpu_team = random.sample(CHARACTERS, 3)
      proceed_to_setup(app_state, assets, pygame_mod)
    else:
      app_state.menu_stage = "cpu_custom"
  elif cursor < 3:
    app_state.cpu_team[cursor] = CHARACTERS[
        (CHARACTERS.index(app_state.cpu_team[cursor]) + 1) % len(CHARACTERS)
    ]
    return
  elif team_is_valid(app_state.cpu_team):
    proceed_to_setup(app_state, assets, pygame_mod)
  else:
    return
  app_state.menu_cursor = 0

def menu_back(app_state) -> None:
  if getattr(app_state, "rating_mode", False) and app_state.menu_stage == "local" and not app_state.picker:
    app_state.rating_mode = False
    app_state.menu_stage, app_state.menu_cursor = "mode", 0
    return
  if getattr(app_state, "rating_mode", False) and app_state.menu_stage == "level":
    app_state.rating_mode = False
    app_state.menu_stage, app_state.menu_cursor = "mode", 0
    return
  if app_state.menu_stage == "local" and app_state.picker:
    if app_state.picker == "level":
      if app_state.rating_mode:
        app_state.picker, app_state.menu_cursor = "", app_state.picker_seat
      else:
        app_state.picker, app_state.menu_cursor = "role", 2
    else:
      app_state.picker, app_state.menu_cursor = "", app_state.picker_seat
    return
  app_state.menu_stage = {
      "opponent": "mode",
      "local": "mode",
      "level": "opponent",
      "cpu_team": "level",
      "cpu_custom": "cpu_team",
  }.get(app_state.menu_stage, "mode")
  app_state.menu_cursor = 0

def back_one_step(app_state, assets, pygame_mod) -> None:
  st = app_state.state
  if st == 'paused':
    from smash_demo.client.app.casual_replay import finish as finish_casual_replay
    finish_casual_replay(app_state)
  if st == "gameover" and getattr(app_state, "rating_match_id", None):
    from smash_demo.client.app.rated_match import finish
    if not finish(app_state, app_state.rating_won is True):
      return
  if st == "paused" and getattr(app_state, "rating_match_id", None):
    from smash_demo.client.app.rated_match import finish
    if not finish(app_state, False, abandoned=True):
      return
  if st in ("paused", "gameover") and getattr(app_state, "tutorial", None):
    from smash_demo.client.app.tutorial import show_stage_select
    show_stage_select(app_state)
    return
  if st == "title":
    menu_back(app_state)
  elif st == "options":
    app_state.state = app_state.options_return
  elif st == "pairing":
    app_state.state = app_state.pairing_return
  elif st == "room_code":
    app_state.state = "room_menu"
  elif st == "room_menu":
    app_state.state = "title"
    app_state.menu_stage, app_state.menu_cursor = "mode", 2
  elif st in ("connecting", "room_lobby") or (
      st == "setup" and app_state.online_client is not None
  ):
    leave_online_session(app_state)
    app_state.state = "room_menu"
  elif st == "setup" and app_state.custom_match:
    if app_state.setup_page:
      open_panels(app_state, 0)
    else:
      app_state.state, app_state.menu_cursor = "title", len(app_state.levels)
  elif st == "setup":
    app_state.setup_ready = [False, False]
    app_state.state, app_state.menu_cursor = "title", 0
  elif st == "paused" and app_state.online_client is not None:
    leave_online_session(app_state)
    app_state.state = "room_menu"
  elif st in ("paused", "gameover"):
    if app_state.online_client is not None:
      leave_online_session(app_state)
      app_state.state = "room_menu"
    elif app_state.custom_match:
      app_state.state = "title"
      app_state.menu_cursor = 0
    elif app_state.fixed_mode or app_state.doubles_mode:
      proceed_to_setup(app_state, assets, pygame_mod)
    else:
      app_state.state = "title"
      app_state.menu_stage = "level" if app_state.p2_is_cpu else "opponent"
      app_state.menu_cursor = 0
  elif st == "doubles_setup":
    app_state.state, app_state.menu_stage, app_state.menu_cursor = (
        "title",
        "opponent",
        0,
    )

def _pause_key_config_display(app_state, device_id):
  return app_state.key_config.online_display_bindings(device_id)

def _publish_pause_key_config(app_state, device_id):
  client = app_state.online_client
  if client is None or client.pid not in (1, 2):
    return
  display = _pause_key_config_display(app_state, device_id)
  try:
    client.request_pause_key_config(
        "update", display["keyboard_keys"], display["controller_buttons"]
    )
    client.pause_key_config_bindings = {
        **client.pause_key_config_bindings,
        str(client.pid): display,
    }
  except OSError as exc:
    app_state.online_message = f"Key settings sync failed: {exc}"

def activate_pause_choice(app_state, assets, pygame_mod, controllers) -> None:
  client = app_state.online_client
  if client is not None and not client.is_pause_owner:
    app_state.online_message = "Waiting for the player who paused to choose."
    return
  sel = app_state.pause_selection
  if sel in (1, 3, 4):
    from smash_demo.client.app.casual_replay import finish as finish_casual_replay
    finish_casual_replay(app_state)
  if sel in (1, 3, 4) and getattr(app_state, "rating_match_id", None):
    from smash_demo.client.app.rated_match import finish
    if not finish(app_state, False, abandoned=True):
      return
  if sel == 0:
    if client is not None:
      _toggle_online_pause(app_state)
    else:
      app_state.state = "playing"
  elif client is not None:
    if sel == 1:
      if app_state.online_client.pid not in (1, 2):
        app_state.online_message = "Only active players can request a rematch."
        return
      try:
        app_state.online_client.request_rematch()
        app_state.online_message = "Waiting for both players to confirm the rematch..."
        app_state.state = "setup"
      except OSError as exc:
        app_state.online_message = f"Rematch request failed: {exc}"
    elif sel == 2:
      try:
        display = _pause_key_config_display(
            app_state, controllers.assignments[0]
        )
        client.request_pause_key_config(
            "open", display["keyboard_keys"], display["controller_buttons"]
        )
        app_state.online_message = "Opening key settings for both players..."
      except OSError as exc:
        app_state.online_message = f"Key settings request failed: {exc}"
    else:
      back_to_title(app_state)
  elif sel == 1:
    if getattr(app_state, "tutorial", None):
      from smash_demo.client.app.tutorial import setup_lesson
      setup_lesson(app_state, assets, pygame_mod)
      return
    if getattr(app_state, "rating_mode", False) or (app_state.fixed_mode and not app_state.doubles_mode):
      start_after_setup(app_state, pygame_mod, assets)
    else:
      create_match_entities(pygame_mod, app_state, assets)
      app_state.winner, app_state.state = None, "playing"
  elif sel == 2:
    app_state.pairing_return, app_state.state = "paused", "pairing"
    controllers.begin_assignment()
  elif sel == 3:
    back_one_step(app_state, assets, pygame_mod)
  else:
    back_to_title(app_state)

def activate_gameover_choice(app_state, assets, pygame_mod) -> None:
  sel = app_state.gameover_selection
  if getattr(app_state, 'rating_mode', False):
    from smash_demo.client.app.rated_match import skip_animation
    if skip_animation(app_state):
      return
  if getattr(app_state, "rating_match_id", None):
    from smash_demo.client.app.rated_match import finish
    if not finish(app_state, app_state.rating_won is True):
      return
  casual_id = None if getattr(app_state, 'rating_mode', False) else getattr(app_state, 'casual_replay_result_id', None)
  rating_result = app_state.rating_result if getattr(app_state, 'rating_mode', False) else None
  match_id = rating_result['match_id'] if rating_result else casual_id
  if match_id:
    if sel == 0:
      start_after_setup(app_state, pygame_mod, assets)
    elif sel == 1:
      app_state.pending_teams = [team.copy() for team in (app_state.rating_teams if rating_result else app_state.custom_teams)]
      open_panels(app_state, 0)
    elif sel == 2:
      from smash_demo.client.app.mypage import snapshot
      app_state.mypage_cache = snapshot(app_state.mastery_store, getattr(app_state, 'replay_root', None))
      app_state.mypage_tab, app_state.mypage_selection = 0, 0
      app_state.history_offset = 0
      app_state.selected_replays.clear()
      app_state.mypage_detail = None
      app_state.state = 'mypage'
    elif sel in (3, 5):
      recorder = app_state.replay_recorder
      if casual_id and recorder and recorder.thread.is_alive():
        app_state.rating_error = 'リプレイ保存中です。少し待ってから選択してください'
        return
      if casual_id and recorder and recorder.failed:
        app_state.rating_error = f'リプレイを保存できません: {recorder.failed}'
        return
      from smash_demo.client.app.replay import start_playback
      try:
        start_playback(app_state, match_id, pygame_mod, assets)
        app_state.rating_error = 'C: 開始位置と終了位置を指定' if sel == 5 else ''
      except (OSError, ValueError, KeyError, TypeError) as exc:
        app_state.rating_error = f'リプレイを再生できません: {exc}'
    elif sel == 4:
      try:
        metadata = app_state.mastery_store.replay_metadata(match_id)
        app_state.mastery_store.update_replay_metadata(match_id, favorite=not metadata['favorite'])
        app_state.rating_error = 'お気に入りを更新しました'
      except (sqlite3.Error, ValueError, OSError) as exc:
        app_state.rating_error = f'お気に入りを更新できません: {exc}'
    return
  if sel == 0:
    if getattr(app_state, "rating_mode", False) or (app_state.fixed_mode and not app_state.doubles_mode):
      start_after_setup(app_state, pygame_mod, assets)
    else:
      create_match_entities(pygame_mod, app_state, assets)
      app_state.winner, app_state.state = None, "playing"
  elif sel == 1 and app_state.custom_match:
    back_one_step(app_state, assets, pygame_mod)
    if app_state.local_mode != "card":
      app_state.menu_cursor = len(app_state.levels)
      local_confirm(app_state, assets, pygame_mod)
  elif sel in (1, 2):
    back_one_step(app_state, assets, pygame_mod)
  else:
    back_to_title(app_state)

def activate_online_gameover_choice(app_state, use_jp: bool) -> None:
  client = app_state.online_client
  if client is None:
    return
  _, choices = current_online_gameover_choices(app_state, use_jp)
  app_state.gameover_selection = min(app_state.gameover_selection, len(choices) - 1)
  action, _ = choices[app_state.gameover_selection]
  if action == "rematch":
    if client.phase == "lobby":
      app_state.online_rematch_pending = False
      if online_roster_has_matchup(client.roster):
        start_lobby_match(app_state, use_jp)
      else:
        app_state.online_message = (
            "1Pと2Pを1人ずつ設定してください。"
            if use_jp
            else "Assign one participant to 1P and one to 2P."
        )
        app_state.online_returned_to_lobby = True
        app_state.winner = None
        app_state.state = "room_lobby"
    else:
      app_state.online_rematch_pending = True
      app_state.online_message = (
          "再試合の準備中..." if use_jp else "Preparing rematch..."
      )
  elif action == "lobby":
    app_state.online_rematch_pending = False
    app_state.online_returned_to_lobby = True
    app_state.online_message = ""
    app_state.winner = None
    app_state.state = "room_lobby"
  else:
    leave_online_session(app_state)
    app_state.state = "room_menu"

def _cycle_character(app_state, player_index: int, slot_index: int, direction: int) -> None:
  team = app_state.teams[player_index]
  index = CHARACTERS.index(team[slot_index])
  team[slot_index] = CHARACTERS[(index + direction) % len(CHARACTERS)]

def _toggle_online_pause(app_state) -> None:
  client = app_state.online_client
  if client is None or client.pid not in (1, 2):
    app_state.online_message = "Only active players can pause the match."
    return
  if app_state.state == "paused" and not client.is_pause_owner:
    app_state.online_message = "Waiting for the player who paused to resume the match."
    return
  try:
    if app_state.state == "playing":
      client.request_pause()
      app_state.pause_selection = 0
      app_state.state = "paused"
    elif app_state.state == "paused":
      client.request_resume()
      app_state.state = "playing"
  except OSError as exc:
    app_state.online_message = f"Pause request failed: {exc}"

def _confirm_shared_pause_key_config(app_state) -> None:
  client = app_state.online_client
  if client is None or client.pause_key_config_ready:
    return
  try:
    client.request_pause_key_config("ready")
    client.pause_key_config_ready = True
    app_state.online_message = "Waiting for the other player to confirm key settings..."
  except OSError as exc:
    app_state.online_message = f"Key settings confirmation failed: {exc}"

def _ensure_key_config(app_state, pygame_mod):
  if app_state.key_config is None:
    app_state.key_config = KeyConfig(pygame_mod)
  return app_state.key_config

