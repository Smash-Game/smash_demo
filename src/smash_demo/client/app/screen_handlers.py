"""各画面状態におけるキーボード／コントローラー入力イベントハンドラ群。"""
import random
import time

from smash_demo.client.app.match_session import (
    create_match_entities,
    cycle_lobby_role,
    leave_online_session,
    start_lobby_match,
    start_online_session,
    submit_online_team,
)
from smash_demo.client.app.state import (
    current_online_gameover_choices,
    cycle_doubles_roles,
    menu_choices,
    online_roster_has_matchup,
)
from smash_demo.client.input import (
    append_username_text,
    controller_skill_edges,
    move_menu_cursor,
    validate_username,
)
from key_config import KeyConfig
from smash_demo.shared.rules import CHARACTERS, team_is_valid


def back_to_title(app_state) -> None:
  leave_online_session(app_state)
  app_state.state = "title"
  app_state.menu_stage, app_state.menu_cursor = "mode", 0


def proceed_to_setup(app_state, assets, pygame_mod) -> None:
  if app_state.doubles_mode:
    app_state.doubles_cpu_teams = [list(app_state.cpu_team) for _ in range(4)]
  if app_state.fixed_mode or app_state.doubles_mode:
    app_state.setup_player = 0
    app_state.setup_slot = 0
    app_state.setup_slots = [0, 0]
    app_state.setup_ready = [False, False]
    app_state.state = "setup"
  else:
    create_match_entities(pygame_mod, app_state, assets)
    app_state.winner = None
    app_state.show_help_in_game = False
    app_state.state = "playing"


def menu_confirm(app_state, assets, pygame_mod) -> None:
  stage = app_state.menu_stage
  cursor = app_state.menu_cursor
  if stage == "mode":
    app_state.fixed_mode = cursor == 0
    app_state.doubles_mode = cursor == 2
    app_state.menu_stage = "opponent"
  elif stage == "opponent":
    app_state.p2_is_cpu = cursor == 1
    app_state.online_mode = cursor == 2
    if app_state.online_mode:
      app_state.room_menu_selection = 0
      app_state.state = "room_menu"
    elif app_state.p2_is_cpu:
      if app_state.doubles_mode:
        app_state.doubles_assignments = ["1P", "CPU", "CPU", "CPU"]
      app_state.menu_stage = "level"
    else:
      if app_state.doubles_mode:
        app_state.doubles_assignments = ["1P", "CPU", "2P", "CPU"]
      proceed_to_setup(app_state, assets, pygame_mod)
  elif stage == "level":
    app_state.cpu_level = cursor + 1
    if app_state.fixed_mode or app_state.doubles_mode:
      app_state.menu_stage = "cpu_team"
    else:
      proceed_to_setup(app_state, assets, pygame_mod)
  elif stage == "cpu_team":
    if cursor == 0:
      app_state.cpu_team = ["Power", "Rainbless", "Giant"]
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
  app_state.menu_stage = {
      "opponent": "mode",
      "level": "opponent",
      "cpu_team": "level",
      "cpu_custom": "cpu_team",
  }.get(app_state.menu_stage, "mode")
  app_state.menu_cursor = 0


def back_one_step(app_state, assets, pygame_mod) -> None:
  st = app_state.state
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
    app_state.menu_stage, app_state.menu_cursor = "opponent", 0
  elif st in ("connecting", "room_lobby") or (
      st == "setup" and app_state.online_client is not None
  ):
    leave_online_session(app_state)
    app_state.state = "room_menu"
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
  if sel == 0:
    create_match_entities(pygame_mod, app_state, assets)
    app_state.winner, app_state.state = None, "playing"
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


def handle_keydown(app_state, event, pygame_mod, assets, controllers, use_jp: bool) -> None:
  _ensure_key_config(app_state, pygame_mod)
  st = app_state.state
  key = event.key
  if (key == pygame_mod.K_TAB and app_state.online_client is not None
      and st in ("playing", "paused")):
    _toggle_online_pause(app_state)
    return
  if key == pygame_mod.K_TAB and st in (
      "playing", "paused", "title", "setup", "doubles_setup", "gameover",
      "options", "connecting", "room_menu", "room_code", "room_lobby",
  ):
    if st == "room_lobby" and app_state.lobby_leave_confirm:
      return
    if st == "options":
      app_state.state = app_state.options_return
    else:
      app_state.options_return, app_state.options_selection, app_state.state = st, 0, "options"
    return
  if st == "keybinds":
    client = app_state.online_client
    shared_online_config = (
        client is not None and app_state.key_config_return == "paused"
    )
    if shared_online_config and client.pause_key_config_ready:
      return
    before_keys = tuple(app_state.key_config.keyboard_skill_keys)
    result = app_state.key_config.handle_keydown(key)
    if (
        shared_online_config
        and tuple(app_state.key_config.keyboard_skill_keys) != before_keys
    ):
      _publish_pause_key_config(app_state, controllers.assignments[0])
    if result == "back":
      if shared_online_config:
        if (
            key in (pygame_mod.K_RETURN, pygame_mod.K_SPACE)
            and app_state.key_config.keyboard_selection == 4
        ):
          _confirm_shared_pause_key_config(app_state)
      else:
        app_state.state = app_state.key_config_return
    return
  if st == "username":
    if app_state.ime_text:
      return
    if key == pygame_mod.K_BACKSPACE:
      app_state.player_name = app_state.player_name[:-1]
      app_state.player_name_error = ""
    elif key in (pygame_mod.K_RETURN, pygame_mod.K_KP_ENTER):
      validated_name, app_state.player_name_error = validate_username(
          app_state.player_name, use_jp, 24
      )
      if not app_state.player_name_error:
        app_state.player_name = validated_name
        app_state.state = "title"
  elif st == "title":
    if key in (pygame_mod.K_UP, pygame_mod.K_w):
      app_state.menu_cursor = (app_state.menu_cursor - 1) % len(
          menu_choices(app_state, use_jp)
      )
    elif key in (pygame_mod.K_DOWN, pygame_mod.K_s):
      app_state.menu_cursor = (app_state.menu_cursor + 1) % len(
          menu_choices(app_state, use_jp)
      )
    elif (
        app_state.menu_stage == "cpu_custom"
        and app_state.menu_cursor < 3
        and key in (pygame_mod.K_LEFT, pygame_mod.K_a, pygame_mod.K_RIGHT, pygame_mod.K_d)
    ):
      delta = -1 if key in (pygame_mod.K_LEFT, pygame_mod.K_a) else 1
      cur = app_state.cpu_team[app_state.menu_cursor]
      app_state.cpu_team[app_state.menu_cursor] = CHARACTERS[
          (CHARACTERS.index(cur) + delta) % len(CHARACTERS)
      ]
    elif key == pygame_mod.K_ESCAPE:
      menu_back(app_state)
    elif key in (pygame_mod.K_SPACE, pygame_mod.K_RETURN):
      menu_confirm(app_state, assets, pygame_mod)
  elif st == "doubles_setup":
    if key in (pygame_mod.K_UP, pygame_mod.K_w):
      app_state.doubles_cursor = (app_state.doubles_cursor - 1) % 4
    elif key in (pygame_mod.K_DOWN, pygame_mod.K_s):
      app_state.doubles_cursor = (app_state.doubles_cursor + 1) % 4
    elif key in (pygame_mod.K_LEFT, pygame_mod.K_a):
      cycle_doubles_roles(app_state.doubles_assignments, app_state.doubles_cursor, -1)
    elif key in (pygame_mod.K_RIGHT, pygame_mod.K_d):
      cycle_doubles_roles(app_state.doubles_assignments, app_state.doubles_cursor, 1)
    elif key == pygame_mod.K_ESCAPE:
      back_one_step(app_state, assets, pygame_mod)
    elif key in (pygame_mod.K_RETURN, pygame_mod.K_SPACE):
      app_state.p2_is_cpu = "2P" not in app_state.doubles_assignments
      app_state.doubles_cpu_teams = [random.sample(CHARACTERS, 3) for _ in range(4)]
      app_state.setup_player, app_state.setup_slot = 0, 0
      app_state.setup_slots = [0, 0]
      app_state.setup_ready = [False, False]
      app_state.state = "setup"
  elif st == "room_menu":
    if key in (pygame_mod.K_UP, pygame_mod.K_w):
      app_state.room_menu_selection = (app_state.room_menu_selection - 1) % 2
    elif key in (pygame_mod.K_DOWN, pygame_mod.K_s):
      app_state.room_menu_selection = (app_state.room_menu_selection + 1) % 2
    elif key == pygame_mod.K_ESCAPE:
      back_one_step(app_state, assets, pygame_mod)
    elif key in (pygame_mod.K_RETURN, pygame_mod.K_SPACE):
      app_state.room_action = "create" if app_state.room_menu_selection == 0 else "join"
      if app_state.room_action == "create":
        start_online_session(app_state, assets, pygame_mod)
      else:
        app_state.room_code = ""
        app_state.state = "room_code"
  elif st == "room_code":
    if key == pygame_mod.K_ESCAPE:
      app_state.state = "room_menu"
    elif key == pygame_mod.K_BACKSPACE:
      app_state.room_code = app_state.room_code[:-1]
    elif key in (pygame_mod.K_RETURN, pygame_mod.K_KP_ENTER):
      if len(app_state.room_code) == 6:
        app_state.room_action = "join"
        start_online_session(app_state, assets, pygame_mod)
    elif (
        len(app_state.room_code) < 6
        and event.unicode.upper() in "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
    ):
      app_state.room_code += event.unicode.upper()
  elif st == "room_lobby":
    if app_state.lobby_leave_confirm:
      if key in (pygame_mod.K_LEFT, pygame_mod.K_a, pygame_mod.K_UP, pygame_mod.K_w):
        app_state.lobby_leave_selection = (app_state.lobby_leave_selection - 1) % 2
      elif key in (pygame_mod.K_RIGHT, pygame_mod.K_d, pygame_mod.K_DOWN, pygame_mod.K_s):
        app_state.lobby_leave_selection = (app_state.lobby_leave_selection + 1) % 2
      elif key == pygame_mod.K_ESCAPE:
        app_state.lobby_leave_confirm = False
      elif key in (pygame_mod.K_RETURN, pygame_mod.K_KP_ENTER, pygame_mod.K_SPACE):
        app_state.lobby_leave_confirm = False
        if app_state.lobby_leave_selection == 0:
          leave_online_session(app_state)
          app_state.state, app_state.menu_cursor = "title", 0
    elif key == pygame_mod.K_ESCAPE:
      if app_state.online_client is not None:
        if not app_state.lobby_leave_confirm:
          app_state.lobby_leave_confirm = True
          app_state.lobby_leave_selection = 1
      else:
        back_one_step(app_state, assets, pygame_mod)
    elif app_state.online_client and app_state.online_client.phase == "lobby":
      if key in (pygame_mod.K_UP, pygame_mod.K_w) and app_state.online_client.roster:
        app_state.lobby_cursor = (app_state.lobby_cursor - 1) % len(
            app_state.online_client.roster
        )
      elif key in (pygame_mod.K_DOWN, pygame_mod.K_s) and app_state.online_client.roster:
        app_state.lobby_cursor = (app_state.lobby_cursor + 1) % len(
            app_state.online_client.roster
        )
      elif key in (pygame_mod.K_RETURN, pygame_mod.K_KP_ENTER):
        cycle_lobby_role(app_state)
      elif key == pygame_mod.K_SPACE:
        start_lobby_match(app_state, use_jp)
  elif st == "connecting":
    if key == pygame_mod.K_ESCAPE:
      back_one_step(app_state, assets, pygame_mod)
  elif st == "setup":
    if app_state.lobby_leave_confirm:
      if key in (pygame_mod.K_LEFT, pygame_mod.K_a, pygame_mod.K_UP, pygame_mod.K_w):
        app_state.lobby_leave_selection = (app_state.lobby_leave_selection - 1) % 2
      elif key in (pygame_mod.K_RIGHT, pygame_mod.K_d, pygame_mod.K_DOWN, pygame_mod.K_s):
        app_state.lobby_leave_selection = (app_state.lobby_leave_selection + 1) % 2
      elif key == pygame_mod.K_ESCAPE:
        app_state.lobby_leave_confirm = False
      elif key in (pygame_mod.K_RETURN, pygame_mod.K_KP_ENTER, pygame_mod.K_SPACE):
        app_state.lobby_leave_confirm = False
        if app_state.lobby_leave_selection == 0:
          app_state.setup_ready = [False, False]
          back_to_title(app_state)
      return
    if app_state.online_client is not None and key == pygame_mod.K_ESCAPE:
      if not app_state.lobby_leave_confirm:
        app_state.lobby_leave_confirm = True
        app_state.lobby_leave_selection = 1
      return
    key_player = (
        1
        if not app_state.online_mode
        and not app_state.p2_is_cpu
        and key in (pygame_mod.K_i, pygame_mod.K_k, pygame_mod.K_j, pygame_mod.K_l, pygame_mod.K_7)
        else app_state.setup_player
    )
    if (
        not app_state.online_mode
        and not app_state.p2_is_cpu
        and key in (pygame_mod.K_w, pygame_mod.K_s, pygame_mod.K_a, pygame_mod.K_d, pygame_mod.K_1)
    ):
      key_player = 0
    if key in (pygame_mod.K_UP, pygame_mod.K_w, pygame_mod.K_i):
      app_state.setup_ready[key_player] = False
      app_state.setup_slots[key_player] = max(0, app_state.setup_slots[key_player] - 1)
    elif key in (pygame_mod.K_DOWN, pygame_mod.K_s, pygame_mod.K_k):
      app_state.setup_ready[key_player] = False
      app_state.setup_slots[key_player] = min(2, app_state.setup_slots[key_player] + 1)
    elif key in (pygame_mod.K_LEFT, pygame_mod.K_a, pygame_mod.K_j):
      app_state.setup_ready[key_player] = False
      _cycle_character(app_state, key_player, app_state.setup_slots[key_player], -1)
    elif key in (pygame_mod.K_RIGHT, pygame_mod.K_d, pygame_mod.K_l):
      app_state.setup_ready[key_player] = False
      _cycle_character(app_state, key_player, app_state.setup_slots[key_player], 1)
    elif key == pygame_mod.K_TAB and not app_state.online_mode and not app_state.p2_is_cpu:
      app_state.setup_player = 1 - app_state.setup_player
    elif key in (pygame_mod.K_RETURN, pygame_mod.K_SPACE, pygame_mod.K_1, pygame_mod.K_7):
      app_state.setup_ready[key_player] = team_is_valid(app_state.teams[key_player])
      if app_state.setup_ready[key_player] and app_state.online_mode:
        submit_online_team(app_state)
      elif app_state.setup_ready[key_player] and (
          app_state.p2_is_cpu or all(app_state.setup_ready)
      ):
        create_match_entities(pygame_mod, app_state, assets)
        app_state.winner = None
        app_state.show_help_in_game = False
        app_state.state = "playing"
      elif app_state.setup_ready[key_player] and key in (
          pygame_mod.K_RETURN,
          pygame_mod.K_SPACE,
      ):
        app_state.setup_player = 1 - key_player
    app_state.setup_slot = app_state.setup_slots[app_state.setup_player]
  elif st == "options":
    if key in (pygame_mod.K_UP, pygame_mod.K_w):
      app_state.options_selection = max(0, app_state.options_selection - 1)
    elif key in (pygame_mod.K_DOWN, pygame_mod.K_s):
      app_state.options_selection = min(3, app_state.options_selection + 1)
    elif key == pygame_mod.K_ESCAPE:
      app_state.state = app_state.options_return
    elif key == pygame_mod.K_RETURN:
      if app_state.options_selection == 0:
        app_state.pairing_return, app_state.state = "options", "pairing"
        controllers.begin_assignment()
      elif app_state.options_selection == 1:
        app_state.key_config.enter()
        app_state.state = "keybinds"
      elif app_state.options_selection == 2:
        back_one_step(app_state, assets, pygame_mod)
      else:
        back_to_title(app_state)
  elif st == "pairing":
    if key in (pygame_mod.K_ESCAPE, pygame_mod.K_RETURN):
      app_state.state = app_state.pairing_return
  elif st == "playing":
    if key == pygame_mod.K_SPACE and app_state.online_client is None:
      app_state.show_help_in_game = not app_state.show_help_in_game
    elif key != pygame_mod.K_ESCAPE and not app_state.show_help_in_game and app_state.online_client is None:
      for player in (app_state.p1, app_state.p2, *app_state.extra_players):
        if not player.is_cpu:
          skill_keys = (
              app_state.key_config.keyboard_skill_keys
              if player is app_state.p1 or player.control_id == 1
              else player.skill_keys
          )
          for idx, k in enumerate(skill_keys):
            if key == k:
              player.use_skill(idx, app_state.ball)
  elif st == "paused":
    if (app_state.online_client is not None
        and not app_state.online_client.is_pause_owner):
      return
    if key in (pygame_mod.K_UP, pygame_mod.K_w):
      app_state.pause_selection = max(0, app_state.pause_selection - 1)
    elif key in (pygame_mod.K_DOWN, pygame_mod.K_s):
      app_state.pause_selection = min(
          3 if app_state.online_client is not None else 4,
          app_state.pause_selection + 1,
      )
    elif key in (pygame_mod.K_ESCAPE, pygame_mod.K_SPACE):
      if app_state.online_client is not None:
        _toggle_online_pause(app_state)
      else:
        app_state.state = "playing"
    elif key == pygame_mod.K_RETURN:
      activate_pause_choice(app_state, assets, pygame_mod, controllers)
  elif st == "gameover":
    if app_state.online_client is not None:
      _, choices = current_online_gameover_choices(app_state, use_jp)
      app_state.gameover_selection = min(
          app_state.gameover_selection, len(choices) - 1
      )
      if key in (pygame_mod.K_UP, pygame_mod.K_w):
        app_state.gameover_selection = (app_state.gameover_selection - 1) % len(choices)
      elif key in (pygame_mod.K_DOWN, pygame_mod.K_s):
        app_state.gameover_selection = (app_state.gameover_selection + 1) % len(choices)
      elif time.monotonic() - app_state.online_gameover_entered_at >= 0.4:
        if app_state.lobby_leave_confirm:
          if key in (pygame_mod.K_UP, pygame_mod.K_w, pygame_mod.K_LEFT, pygame_mod.K_a):
            app_state.lobby_leave_selection = (app_state.lobby_leave_selection - 1) % 2
          elif key in (pygame_mod.K_DOWN, pygame_mod.K_s, pygame_mod.K_RIGHT, pygame_mod.K_d):
            app_state.lobby_leave_selection = (app_state.lobby_leave_selection + 1) % 2
          elif key == pygame_mod.K_ESCAPE:
            app_state.lobby_leave_confirm = False
          elif key in (pygame_mod.K_RETURN, pygame_mod.K_KP_ENTER, pygame_mod.K_SPACE):
            app_state.lobby_leave_confirm = False
            if app_state.lobby_leave_selection == 0:
              leave_online_session(app_state)
              app_state.state, app_state.menu_cursor = "title", 0
        else:
          if key in (pygame_mod.K_UP, pygame_mod.K_w):
            app_state.gameover_selection = (app_state.gameover_selection - 1) % len(choices)
          elif key in (pygame_mod.K_DOWN, pygame_mod.K_s):
            app_state.gameover_selection = (app_state.gameover_selection + 1) % len(choices)
          elif key == pygame_mod.K_ESCAPE:
            app_state.lobby_leave_confirm = True
            app_state.lobby_leave_selection = 1
          elif key in (pygame_mod.K_RETURN, pygame_mod.K_KP_ENTER, pygame_mod.K_SPACE):
            activate_online_gameover_choice(app_state, use_jp)
    elif key in (pygame_mod.K_UP, pygame_mod.K_w):
      app_state.gameover_selection = max(0, app_state.gameover_selection - 1)
    elif key in (pygame_mod.K_DOWN, pygame_mod.K_s):
      app_state.gameover_selection = min(3, app_state.gameover_selection + 1)
    elif key == pygame_mod.K_ESCAPE:
      if not app_state.lobby_leave_confirm:
        app_state.lobby_leave_confirm = True
        app_state.lobby_leave_selection = 1
      return
    elif key == pygame_mod.K_RETURN:
      activate_gameover_choice(app_state, assets, pygame_mod)
    elif key == pygame_mod.K_r:
      create_match_entities(pygame_mod, app_state, assets)
      app_state.winner = None
      app_state.state = "playing"
    elif key in (pygame_mod.K_SPACE,):
      back_one_step(app_state, assets, pygame_mod)


def handle_controller_inputs(
    app_state, inputs, pairing_events, controllers, assets, pygame_mod, use_jp: bool
) -> list[tuple[float, float]]:
  _ensure_key_config(app_state, pygame_mod)
  sticks = [(0.0, 0.0), (0.0, 0.0)]
  if app_state.state == "pairing":
    for device_id in pairing_events:
      if device_id in inputs:
        controllers.assign(device_id)
    for device_id, data in inputs.items():
      if data["guide_edge"] or data["confirm_edge"]:
        controllers.assign(device_id)
      if data["options_edge"] or data["skill_edges"][2]:
        back_one_step(app_state, assets, pygame_mod)
        break
    return sticks

  for player_index, device_id in enumerate(controllers.assignments):
    if device_id not in inputs:
      continue
    data = inputs[device_id]
    if (app_state.state == "paused" and app_state.online_client is not None
        and not app_state.online_client.is_pause_owner):
      continue
    sticks[player_index] = data["stick"]
    direction = data["vertical_edge"]
    repeated = data["vertical_repeated"]
    horizontal = data["horizontal_edge"]
    original_state = app_state.state
    if app_state.state == "username":
      continue
    if app_state.state == "keybinds":
      client = app_state.online_client
      shared_online_config = (
          client is not None and app_state.key_config_return == "paused"
      )
      if shared_online_config and client.pause_key_config_ready:
        continue
      if data["back_chord_edge"] and not any(app_state.key_config.controller_waiting):
        if not shared_online_config:
          app_state.state = app_state.key_config_return
      else:
        previous_bindings = tuple(
            app_state.key_config.controller_skill_bindings.get(
                device_id, app_state.key_config.DEFAULT_CONTROLLER_BINDINGS
            )
        )
        result = app_state.key_config.handle_controller_input(
            player_index, device_id, data, direction, repeated, move_menu_cursor
        )
        current_bindings = tuple(
            app_state.key_config.controller_skill_bindings.get(
                device_id, app_state.key_config.DEFAULT_CONTROLLER_BINDINGS
            )
        )
        if shared_online_config and current_bindings != previous_bindings:
          _publish_pause_key_config(app_state, controllers.assignments[0])
        if result == "back":
          if shared_online_config:
            if app_state.key_config.controller_selections[player_index] == 4:
              _confirm_shared_pause_key_config(app_state)
          else:
            app_state.state = app_state.key_config_return
      continue
    if (data["skill_edges"][2] and app_state.state == "setup"
        and app_state.online_client is not None):
      app_state.lobby_leave_confirm = not app_state.lobby_leave_confirm
      if app_state.lobby_leave_confirm:
        app_state.lobby_leave_selection = 1
    elif data["skill_edges"][2] and app_state.state != "playing":
      if app_state.state == "paused":
        if app_state.online_client is not None:
          _toggle_online_pause(app_state)
        else:
          app_state.state = "playing"
      elif app_state.state == "room_lobby":
        if app_state.lobby_leave_confirm:
          app_state.lobby_leave_confirm = False
        else:
          app_state.lobby_leave_confirm = True
          app_state.lobby_leave_selection = 1
      elif app_state.state == "gameover" and app_state.online_client is not None:
        if time.monotonic() - app_state.online_gameover_entered_at < 0.4:
          pass
        else:
          app_state.lobby_leave_confirm = True
          app_state.lobby_leave_selection = 1
      else:
        back_one_step(app_state, assets, pygame_mod)
    elif data["options_edge"] and app_state.state in (
        "playing",
        "paused",
        "title",
        "doubles_setup",
        "gameover",
        "options",
        "connecting",
        "room_menu",
        "room_code",
        "room_lobby",
    ):
      if app_state.state == "room_lobby" and app_state.lobby_leave_confirm:
        continue
      if (app_state.online_client is not None
          and app_state.state in ("playing", "paused")):
        _toggle_online_pause(app_state)
      elif app_state.state == "playing":
        app_state.show_help_in_game = False
        app_state.pause_selection, app_state.state = 0, "paused"
      elif app_state.state == "paused":
        if app_state.online_client is not None:
          _toggle_online_pause(app_state)
        else:
          app_state.state = "playing"
      elif app_state.state == "options":
        app_state.state = app_state.options_return
      else:
        app_state.options_return = app_state.state
        app_state.options_selection = 0
        app_state.state = "options"
    elif app_state.state == "options":
      if direction:
        app_state.options_selection = move_menu_cursor(
            app_state.options_selection, 4, direction, repeated
        )
      if data["confirm_edge"]:
        if app_state.options_selection == 0:
          app_state.pairing_return, app_state.state = "options", "pairing"
          controllers.begin_assignment()
        elif app_state.options_selection == 1:
          app_state.key_config.enter()
          app_state.key_config_return = "options"
          app_state.state = "keybinds"
        elif app_state.options_selection == 2:
          back_one_step(app_state, assets, pygame_mod)
        else:
          back_to_title(app_state)
    elif app_state.state == "paused":
      if direction:
        app_state.pause_selection = move_menu_cursor(
            app_state.pause_selection,
            4 if app_state.online_client is not None else 5,
            direction,
            repeated,
        )
      if data["confirm_edge"]:
        activate_pause_choice(app_state, assets, pygame_mod, controllers)
    elif app_state.state == "gameover":
      if app_state.online_client is not None:
        if app_state.lobby_leave_confirm:
          if direction or horizontal:
            app_state.lobby_leave_selection = move_menu_cursor(
                app_state.lobby_leave_selection, 2, direction or horizontal, repeated
            )
          if data["confirm_edge"]:
            app_state.lobby_leave_confirm = False
            if app_state.lobby_leave_selection == 0:
              leave_online_session(app_state)
              app_state.state, app_state.menu_cursor = "title", 0
          elif data["skill_edges"][2]:
            app_state.lobby_leave_confirm = False
        else:
          _, choices = current_online_gameover_choices(app_state, use_jp)
          app_state.gameover_selection = min(
              app_state.gameover_selection, len(choices) - 1
          )
          if direction:
            app_state.gameover_selection = move_menu_cursor(
                app_state.gameover_selection, len(choices), direction, repeated
            )
          if (
              data["confirm_edge"]
              and time.monotonic() - app_state.online_gameover_entered_at >= 0.4
          ):
            activate_online_gameover_choice(app_state, use_jp)
          elif data["skill_edges"][2]:
            if not app_state.lobby_leave_confirm:
              app_state.lobby_leave_confirm = True
              app_state.lobby_leave_selection = 1
            continue
      else:
        if app_state.lobby_leave_confirm:
          if direction or horizontal:
            app_state.lobby_leave_selection = move_menu_cursor(
                app_state.lobby_leave_selection, 2, direction or horizontal, repeated
            )
          if data["confirm_edge"]:
            app_state.lobby_leave_confirm = False
            if app_state.lobby_leave_selection == 0:
              leave_online_session(app_state)
              app_state.state, app_state.menu_cursor = "title", 0
          elif data["skill_edges"][2]:
            app_state.lobby_leave_confirm = False
        else:
          if direction:
            app_state.gameover_selection = move_menu_cursor(
                app_state.gameover_selection, 4, direction, repeated
            )
          if data["confirm_edge"]:
            activate_gameover_choice(app_state, assets, pygame_mod)
          elif data["skill_edges"][2]:
            if not app_state.lobby_leave_confirm:
              app_state.lobby_leave_confirm = True
              app_state.lobby_leave_selection = 1
            continue
    elif app_state.state == "doubles_setup":
      if direction:
        app_state.doubles_cursor = move_menu_cursor(
            app_state.doubles_cursor, 4, direction, repeated
        )
      if horizontal:
        cycle_doubles_roles(
            app_state.doubles_assignments, app_state.doubles_cursor, horizontal
        )
      if data["confirm_edge"]:
        app_state.p2_is_cpu = "2P" not in app_state.doubles_assignments
        app_state.doubles_cpu_teams = [random.sample(CHARACTERS, 3) for _ in range(4)]
        app_state.setup_player, app_state.setup_slot = 0, 0
        app_state.setup_slots = [0, 0]
        app_state.setup_ready = [False, False]
        app_state.state = "setup"
    elif app_state.state == "room_menu":
      if direction:
        app_state.room_menu_selection = move_menu_cursor(
            app_state.room_menu_selection, 2, direction, repeated
        )
      if data["confirm_edge"]:
        app_state.room_action = (
            "create" if app_state.room_menu_selection == 0 else "join"
        )
        if app_state.room_action == "create":
          start_online_session(app_state, assets, pygame_mod)
        else:
          app_state.room_code = ""
          app_state.state = "room_code"
    elif app_state.state == "room_lobby":
      if app_state.lobby_leave_confirm:
        if direction or horizontal:
          app_state.lobby_leave_selection = move_menu_cursor(
              app_state.lobby_leave_selection,
              2,
              direction or horizontal,
              repeated,
          )
        if data["confirm_edge"]:
          app_state.lobby_leave_confirm = False
          if app_state.lobby_leave_selection == 0:
            leave_online_session(app_state)
            app_state.state, app_state.menu_cursor = "title", 0
      elif (
          app_state.online_client
          and app_state.online_client.phase == "lobby"
          and app_state.online_client.roster
          and direction
      ):
        app_state.lobby_cursor = move_menu_cursor(
            app_state.lobby_cursor,
            len(app_state.online_client.roster),
            direction,
            repeated,
        )
      elif (
          app_state.online_client
          and app_state.online_client.phase == "lobby"
          and data["confirm_edge"]
      ):
        cycle_lobby_role(app_state)
      elif (
          app_state.online_client
          and app_state.online_client.phase == "lobby"
          and data["skill_edges"][0]
      ):
        start_lobby_match(app_state, use_jp)
    elif app_state.state == "setup":
      if app_state.lobby_leave_confirm:
        if direction or horizontal:
          app_state.lobby_leave_selection = move_menu_cursor(
              app_state.lobby_leave_selection, 2, direction or horizontal, repeated
          )
        if data["confirm_edge"]:
          app_state.lobby_leave_confirm = False
          if app_state.lobby_leave_selection == 0:
            app_state.setup_ready = [False, False]
            back_to_title(app_state)
        elif data["skill_edges"][2]:
          app_state.lobby_leave_confirm = False
        continue
      if app_state.online_client is not None and data["skill_edges"][2]:
        if not app_state.lobby_leave_confirm:
          app_state.lobby_leave_confirm = True
          app_state.lobby_leave_selection = 1
        continue
      elif data["skill_edges"][2]:
        back_one_step(app_state, assets, pygame_mod)
        continue
      if player_index == 1 and (app_state.online_mode or app_state.p2_is_cpu):
        continue
      edit_player = (
          app_state.setup_player
          if player_index == 0
          and not app_state.online_mode
          and not app_state.p2_is_cpu
          and controllers.assignments[1] is None
          else player_index
      )
      if direction or horizontal:
        next_slot = move_menu_cursor(
            app_state.setup_slots[edit_player], 3, direction, repeated
        )
        if next_slot != app_state.setup_slots[edit_player] or horizontal:
          app_state.setup_ready[edit_player] = False
        app_state.setup_slots[edit_player] = next_slot
        if horizontal:
          _cycle_character(
              app_state, edit_player, app_state.setup_slots[edit_player], horizontal
          )
      if (
          data["skill_edges"][0]
          and not app_state.online_mode
          and not app_state.p2_is_cpu
          and controllers.assignments[1] is None
      ):
        app_state.setup_player = 1 - app_state.setup_player
      elif data["confirm_edge"]:
        app_state.setup_ready[edit_player] = team_is_valid(
            app_state.teams[edit_player]
        )
        if app_state.setup_ready[edit_player] and app_state.online_mode:
          submit_online_team(app_state)
        elif app_state.setup_ready[edit_player] and (
            app_state.p2_is_cpu or all(app_state.setup_ready)
        ):
          create_match_entities(pygame_mod, app_state, assets)
          app_state.winner = None
          app_state.show_help_in_game = False
          app_state.state = "playing"
      elif data["skill_edges"][2] and app_state.online_mode:
        app_state.lobby_leave_confirm = True
        app_state.lobby_leave_selection = 1
        continue
      elif data["skill_edges"][2]:
        back_one_step(app_state, assets, pygame_mod)
        continue
      app_state.setup_slot = app_state.setup_slots[app_state.setup_player]
    elif app_state.state == "title":
      if direction:
        app_state.menu_cursor = move_menu_cursor(
            app_state.menu_cursor,
            len(menu_choices(app_state, use_jp)),
            direction,
            repeated,
        )
      if (
          app_state.menu_stage == "cpu_custom"
          and app_state.menu_cursor < 3
          and horizontal
      ):
        cur = app_state.cpu_team[app_state.menu_cursor]
        app_state.cpu_team[app_state.menu_cursor] = CHARACTERS[
            (CHARACTERS.index(cur) + horizontal) % len(CHARACTERS)
        ]
      if data["confirm_edge"]:
        menu_confirm(app_state, assets, pygame_mod)
    elif (
        app_state.state == "playing"
        and not app_state.show_help_in_game
        and app_state.online_client is None
    ):
      player = (
          next(
              (
                  p
                  for p in (app_state.p1, app_state.p2, *app_state.extra_players)
                  if p.control_id == player_index + 1
              ),
              None,
          )
          if app_state.doubles_mode
          else (app_state.p1 if player_index == 0 else app_state.p2)
      )
      if player is not None and not player.is_cpu:
        for idx, pressed in enumerate(app_state.key_config.controller_action_edges(device_id, data)):
          if pressed:
            player.use_skill(idx, app_state.ball)
    if app_state.state != original_state:
      break
  return sticks
