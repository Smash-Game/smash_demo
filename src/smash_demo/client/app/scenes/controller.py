"""クライアント画面のコントローラーイベント処理。"""
import random
import time

from smash_demo.client.app.online_session import (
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
    team_selection_valid,
)
from smash_demo.client.app.scenes.actions import (
    _confirm_shared_pause_key_config,
    confirm_panel, start_after_setup,
    reset_setup_navigation, setup_move, setup_confirm, setup_back,
    _ensure_key_config,
    _publish_pause_key_config,
    _toggle_online_pause,
    activate_gameover_choice,
    activate_online_gameover_choice,
    activate_pause_choice,
    back_one_step,
    back_to_title,
    confirm_username,
    menu_back,
    menu_confirm,
)
from smash_demo.client.input import move_menu_cursor
from smash_demo.client.input.controller import is_menu_owner
from smash_demo.shared.rules import CHARACTERS, team_is_valid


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
      if (data["options_edge"] or data["skill_edges"][2]) and (
          controllers.assignments[0] is None or is_menu_owner(
              controllers, getattr(app_state, "menu_owner", None) if app_state.pairing_return == "options" else None, device_id
          )
      ):
        back_one_step(app_state, assets, pygame_mod)
        break
    return sticks

  for player_index, device_id in enumerate(controllers.assignments):
    if device_id not in inputs:
      continue
    if player_index != 0 and getattr(app_state, "tutorial", None) is not None:
      continue
    data = inputs[device_id]
    if (player_index == 0 and app_state.state == "playing"
        and getattr(app_state, "rating_match_id", None)
        and (any(data["skill_edges"]) or data["confirm_edge"])):
      app_state.rating_input_edge = True
    if app_state.state in ("paused", "options"):
      if not is_menu_owner(controllers, getattr(app_state, "menu_owner", None), device_id):
        continue
    elif player_index != 0 and app_state.state not in ("playing", "setup", "keybinds"):
      if not data["options_edge"]:
        continue
      data = {**data, "skill_edges": [False] * len(data["skill_edges"])}
    if player_index != 0 and app_state.state == "setup":
      data = {**data, "skill_edges": [*data["skill_edges"][:2], False, *data["skill_edges"][3:]]}
    if (app_state.state == "paused" and app_state.online_client is not None
        and not app_state.online_client.is_pause_owner):
      continue
    sticks[player_index] = data["stick"]
    direction = data["vertical_edge"]
    repeated = data["vertical_repeated"]
    horizontal = data["horizontal_edge"]
    original_state = app_state.state
    tutorial = getattr(app_state, "tutorial", None)
    if app_state.state == "mypage":
      if player_index == 0:
        from smash_demo.client.app.mypage import handle_mypage
        if data["skill_edges"][2]:
          handle_mypage(app_state, "back")
        elif data["skill_edges"][0] and app_state.mypage_tab in (2, 3):
          handle_mypage(app_state, "export")
        elif data["skill_edges"][1] and app_state.mypage_tab in (2, 3):
          handle_mypage(app_state, "import")
        elif data["skill_edges"][0] and app_state.mypage_tab == 1:
          handle_mypage(app_state, "sort")
        elif data["confirm_edge"]:
          handle_mypage(app_state, "confirm", pygame_mod, assets)
        elif horizontal:
          handle_mypage(app_state, "left" if horizontal < 0 else "right")
        elif direction:
          handle_mypage(app_state, "up" if direction < 0 else "down")
      continue
    if app_state.state == "replay":
      if player_index == 0:
        from smash_demo.client.app.replay import control
        if data["skill_edges"][2]:
          control(app_state, 'back')
        elif data["skill_edges"][1]:
          control(app_state, 'clip')
        elif data["skill_edges"][0]:
          control(app_state, 'step')
        elif data["confirm_edge"]:
          control(app_state, 'pause')
        elif horizontal:
          control(app_state, 'left' if horizontal < 0 else 'right')
        elif direction:
          control(app_state, 'speed')
      continue
    if app_state.state == "ranking":
      if player_index == 0:
        ranking=app_state.ranking
        if data["skill_edges"][2]:
          ranking.activate("back",app_state)
        elif data["confirm_edge"]:
          ranking.confirm(app_state)
        elif horizontal:
          ranking.focus_by(horizontal)
        elif direction:
          ranking.page_by(direction)
      continue
    if app_state.state == "tutorial_select":
      if player_index == 0:
        from smash_demo.client.app.tutorial import move_stage_selection, start_course, select_tutorial_category, tutorial_selection_back
        if data["skill_edges"][2]:
          tutorial_selection_back(app_state)
        elif data["confirm_edge"]:
          if tutorial.category is None:
            select_tutorial_category(app_state, ("basic", "character")[tutorial.category_cursor])
          else:
            start_course(app_state, assets, pygame_mod)
        else:
          move_stage_selection(app_state, horizontal=horizontal, vertical=direction)
      continue
    if app_state.state == "playing" and tutorial and tutorial.course:
      if player_index != 0:
        continue
      if data["options_edge"] and tutorial.mode in ("active","review"):
        from smash_demo.client.app.tutorial import open_teaching_review
        if tutorial.mode == "active":
          open_teaching_review(tutorial)
        else:
          tutorial.mode = "active"
        continue
      if tutorial.mode in ("intro", "review") and horizontal:
        from smash_demo.client.app.tutorial import move_teaching_page
        move_teaching_page(tutorial, horizontal)
        continue
      if tutorial.mode == "review" and data["skill_edges"][0]:
        from smash_demo.client.app.tutorial import retry_course_step
        retry_course_step(app_state, assets, pygame_mod)
        continue
    if (app_state.state == "playing" and tutorial
        and tutorial.mode not in ("active", "comparison_active") and not data["options_edge"]):
      if player_index == 0 and tutorial.mode == "cleared" and (horizontal or direction):
        tutorial.clear_selection = (tutorial.clear_selection + (horizontal or direction)) % 3
      elif player_index == 0 and data["confirm_edge"]:
        from smash_demo.client.app.tutorial import tutorial_confirm
        tutorial_confirm(app_state, assets, pygame_mod)
      elif player_index == 0 and data["skill_edges"][2] and tutorial.mode != "complete":
        if tutorial.mode == "comparison_result":
          from smash_demo.client.app.tutorial_comparison import begin_comparison
          begin_comparison(app_state, assets, pygame_mod)
        else:
          from smash_demo.client.app.tutorial import show_stage_select
          show_stage_select(app_state)
      continue
    if app_state.state == "username":
      if data["confirm_edge"]:
        confirm_username(app_state, use_jp)
        if app_state.state != original_state:
          break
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
    if data["skill_edges"][2] and app_state.state not in ("playing", "setup"):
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
        if app_state.state == "playing":
          app_state.menu_owner = device_id
        _toggle_online_pause(app_state)
      elif app_state.state == "playing":
        if app_state.show_help_in_game:
          app_state.show_help_in_game = False
        else:
          app_state.menu_owner = device_id
          app_state.pause_selection, app_state.state = 0, "paused"
      elif app_state.state == "paused":
        if app_state.online_client is not None:
          _toggle_online_pause(app_state)
        else:
          app_state.state = "playing"
      elif app_state.state == "options":
        app_state.state = app_state.options_return
      else:
        app_state.menu_owner = device_id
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
              if getattr(app_state, 'rating_mode', False):
                back_to_title(app_state)
              else:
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
                app_state.gameover_selection, 6 if getattr(app_state, 'rating_mode', False) or getattr(app_state, 'casual_replay_result_id', None) else 4, direction, repeated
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
        reset_setup_navigation(app_state)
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
              app_state.lobby_leave_selection, 2, direction or horizontal, repeated)
        if data["confirm_edge"]:
          app_state.lobby_leave_confirm = False
          if app_state.lobby_leave_selection == 0:
            app_state.setup_ready = [False, False]
            back_to_title(app_state)
        elif data["skill_edges"][2]:
          app_state.lobby_leave_confirm = False
        continue
      if player_index == 1 and (app_state.online_mode or app_state.p2_is_cpu):
        continue
      edit_player = (app_state.setup_player if player_index == 0
                     and not app_state.online_mode and not app_state.p2_is_cpu
                     and controllers.assignments[1] is None else player_index)
      if app_state.custom_match:
        edit_player = (app_state.setup_player if controllers.assignments[1] is None
                       else app_state.panel_for(player_index + 1))
        if edit_player is None:
          continue
      if direction or horizontal:
        setup_move(app_state, edit_player, vertical=direction, horizontal=horizontal)
      if (data["skill_edges"][0] and not app_state.online_mode
          and not app_state.p2_is_cpu and (controllers.assignments[1] is None
          or (app_state.custom_match and app_state.panel_owner(0) == app_state.panel_owner(1)))):
        app_state.setup_player = 1 - app_state.setup_player
      elif data["confirm_edge"]:
        if setup_confirm(app_state, edit_player):
          if app_state.custom_match:
            confirm_panel(app_state, edit_player, pygame_mod, assets)
            break
          app_state.setup_ready[edit_player] = (team_is_valid(app_state.teams[edit_player]) if app_state.online_mode
                                               else team_selection_valid(app_state.teams[edit_player]))
          if app_state.setup_ready[edit_player] and app_state.online_mode:
            submit_online_team(app_state)
          elif app_state.setup_ready[edit_player] and (app_state.p2_is_cpu or all(app_state.setup_ready)):
            start_after_setup(app_state, pygame_mod, assets)
      elif data["skill_edges"][2]:
        if not setup_back(app_state, edit_player):
          if app_state.online_mode:
            app_state.lobby_leave_confirm = True
            app_state.lobby_leave_selection = 1
          else:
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
      if data["confirm_edge"]:
        menu_confirm(app_state, assets, pygame_mod)
    elif (
        app_state.state == "playing"
        and not app_state.show_help_in_game
        and (tutorial or app_state.match_elapsed > 0)
        and app_state.online_client is None
    ):
      if tutorial and player_index != 0:
        continue
      player = (
          next(
              (
                  p
                  for p in (app_state.p1, app_state.p2, *app_state.extra_players)
                  if p.control_id == player_index + 1
              ),
              None,
          )
          if app_state.doubles_mode or app_state.custom_match
          else (app_state.p1 if player_index == 0 else app_state.p2)
      )
      if player is not None and not player.is_cpu:
        for idx, pressed in enumerate(app_state.key_config.controller_action_edges(device_id, data)):
          if pressed:
            if tutorial and tutorial.mode == "comparison_active":
              from smash_demo.client.app.tutorial_comparison import comparison_use_skill
              comparison_use_skill(app_state, player, idx)
            else:
              from smash_demo.client.app.tutorial import course_allows_skill
              if not course_allows_skill(tutorial, idx):
                continue
              player.use_skill(idx, app_state.ball)
              if (getattr(app_state, 'rating_match_id', None) or
                  getattr(app_state, 'casual_replay_header', None)):
                app_state.replay_edges[0 if player is app_state.p1 else 1].append(idx)
    if app_state.state != original_state:
      break
  return sticks
