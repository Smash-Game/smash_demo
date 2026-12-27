"""クライアント画面のキーボードイベント処理。"""
import random
import time

from smash_demo.client.app.online_session import (
    cycle_lobby_role,
    leave_online_session,
    start_lobby_match,
    start_online_session,
    submit_online_team,
)
from smash_demo.client.app.match_factory import create_match_entities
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
from smash_demo.client.input.controller import KEYBOARD_DEVICE, KEY_MOUSE_DEVICE, is_menu_owner
from smash_demo.shared.rules import CHARACTERS, team_is_valid


def handle_keydown(app_state, event, pygame_mod, assets, controllers, use_jp: bool) -> None:
  _ensure_key_config(app_state, pygame_mod)
  st = app_state.state
  key = event.key
  if st == "playing" and getattr(app_state, "rating_match_id", None):
    if key in app_state.p1.skill_keys or key in app_state.p1.key_map.values():
      app_state.rating_input_edge = True
  if st == "ranking":
    ranking=app_state.ranking
    # Search owns typing (including the normal WASD shortcuts and spaces).
    if ranking.filter_open=="search":
      if key==pygame_mod.K_ESCAPE:
        ranking.activate("filter_cancel",app_state)
      elif key==pygame_mod.K_BACKSPACE:
        ranking.search_edit(ranking.search_query[:-1])
      elif key in (pygame_mod.K_RETURN,pygame_mod.K_KP_ENTER):
        ranking.search_submit(app_state)
      elif key in (pygame_mod.K_LEFT,pygame_mod.K_UP):
        ranking.focus_by(-1)
      elif key in (pygame_mod.K_RIGHT,pygame_mod.K_DOWN,pygame_mod.K_TAB):
        ranking.focus_by(1)
      elif not getattr(event,"mod",0)&getattr(pygame_mod,"KMOD_CTRL",0):
        value="".join(c for c in getattr(event,"unicode","") if c.isascii() and (c.isalnum() or c in " -_"))
        if value:
          ranking.search_edit(ranking.search_query+value)
      return
    if key==getattr(pygame_mod,"K_f",None) and getattr(event,"mod",0)&getattr(pygame_mod,"KMOD_CTRL",0):
      ranking.activate("search",app_state)
      return
    if key == pygame_mod.K_ESCAPE:
      ranking.activate("back",app_state)
    elif key in (pygame_mod.K_LEFT,pygame_mod.K_a,pygame_mod.K_RIGHT,pygame_mod.K_d,pygame_mod.K_TAB):
      ranking.focus_by(-1 if key in (pygame_mod.K_LEFT,pygame_mod.K_a) else 1)
    elif key in (pygame_mod.K_UP,pygame_mod.K_w,pygame_mod.K_DOWN,pygame_mod.K_s):
      ranking.page_by(-1 if key in (pygame_mod.K_UP,pygame_mod.K_w) else 1)
    elif key in (pygame_mod.K_RETURN,pygame_mod.K_KP_ENTER,pygame_mod.K_SPACE):
      ranking.confirm(app_state)
    return
  if st == "mypage":
    from smash_demo.client.app.mypage import handle_mypage
    if app_state.clip_edit_field:
      if key == pygame_mod.K_BACKSPACE:
        app_state.clip_edit_text = app_state.clip_edit_text[:-1]
      elif key in (pygame_mod.K_RETURN, pygame_mod.K_KP_ENTER):
        handle_mypage(app_state, 'edit_confirm')
      elif key == pygame_mod.K_ESCAPE:
        handle_mypage(app_state, 'edit_cancel')
      return
    if app_state.mypage_searching:
      if key == pygame_mod.K_BACKSPACE:
        app_state.mypage_search = app_state.mypage_search[:-1]
        app_state.mypage_selection = 0
        if app_state.mypage_tab == 2:
          from smash_demo.client.app.mypage import refresh_history
          app_state.history_offset = 0
          refresh_history(app_state)
      elif key in (pygame_mod.K_RETURN, pygame_mod.K_KP_ENTER, pygame_mod.K_ESCAPE):
        app_state.mypage_searching = False
      return
    if key in (pygame_mod.K_ESCAPE, pygame_mod.K_BACKSPACE):
      handle_mypage(app_state, "back")
    elif key in (pygame_mod.K_LEFT, pygame_mod.K_a):
      handle_mypage(app_state, "left")
    elif key in (pygame_mod.K_RIGHT, pygame_mod.K_d):
      handle_mypage(app_state, "right")
    elif key in (pygame_mod.K_UP, pygame_mod.K_w):
      handle_mypage(app_state, "up")
    elif key in (pygame_mod.K_DOWN, pygame_mod.K_s):
      handle_mypage(app_state, "down")
    elif key in (pygame_mod.K_RETURN, pygame_mod.K_KP_ENTER, pygame_mod.K_SPACE):
      handle_mypage(app_state, "confirm", pygame_mod, assets)
    elif key == pygame_mod.K_DELETE:
      handle_mypage(app_state, "delete")
    elif key == pygame_mod.K_f:
      handle_mypage(app_state, "favorite")
    elif key == pygame_mod.K_e:
      handle_mypage(app_state, "export")
    elif key == pygame_mod.K_i:
      handle_mypage(app_state, "import")
    elif key == pygame_mod.K_SLASH:
      handle_mypage(app_state, "search")
    elif key == pygame_mod.K_r:
      handle_mypage(app_state, "edit_title" if app_state.mypage_tab == 3 else "sort")
    elif key == pygame_mod.K_g:
      handle_mypage(app_state, "filter")
    elif key == pygame_mod.K_x:
      handle_mypage(app_state, 'select')
    elif key == pygame_mod.K_PAGEUP:
      handle_mypage(app_state, "previous_page")
    elif key == pygame_mod.K_PAGEDOWN:
      handle_mypage(app_state, "next_page")
    elif key == pygame_mod.K_m:
      handle_mypage(app_state, 'edit_note')
    elif key == pygame_mod.K_n:
      handle_mypage(app_state, 'edit_title')
    elif key == pygame_mod.K_v:
      handle_mypage(app_state, 'edit_range', pygame_mod, assets)
    return
  if st == "replay":
    from smash_demo.client.app.replay import control
    if key == pygame_mod.K_ESCAPE:
      control(app_state, 'back')
    elif key in (pygame_mod.K_SPACE, pygame_mod.K_RETURN):
      control(app_state, 'pause')
    elif key == pygame_mod.K_LEFT:
      control(app_state, 'left')
    elif key == pygame_mod.K_RIGHT:
      control(app_state, 'right')
    elif key == pygame_mod.K_PERIOD:
      control(app_state, 'step')
    elif key == pygame_mod.K_COMMA:
      control(app_state, 'backstep')
    elif key == pygame_mod.K_v:
      control(app_state, 'speed')
    elif key == pygame_mod.K_c:
      control(app_state, 'clip')
    elif key == pygame_mod.K_q:
      control(app_state, 'back10')
    elif key == pygame_mod.K_e:
      control(app_state, 'forward10')
    elif key == pygame_mod.K_HOME:
      control(app_state, 'first')
    elif key == pygame_mod.K_h:
      control(app_state, 'hud')
    elif key == pygame_mod.K_i:
      control(app_state, 'inputs')
    elif key == pygame_mod.K_t:
      control(app_state, 'trajectory')
    elif key == pygame_mod.K_d:
      control(app_state, 'details')
    elif key == pygame_mod.K_m:
      control(app_state, 'filter')
    elif key == pygame_mod.K_p:
      control(app_state, 'preview')
    elif key == pygame_mod.K_f:
      try:
        pygame_mod.display.toggle_fullscreen()
      except pygame_mod.error:
        app_state.rating_error = '全画面表示を切り替えられません'
    return
  keyboard_is_1p = controllers.auto_assign or controllers.assignments[0] in (
      KEYBOARD_DEVICE, KEY_MOUSE_DEVICE
  )
  keyboard_device = next((device for device in controllers.assignments
                          if device in (KEYBOARD_DEVICE, KEY_MOUSE_DEVICE)), KEYBOARD_DEVICE)
  owns_menu = is_menu_owner(controllers, getattr(app_state, "menu_owner", None), keyboard_device)
  if st in ("paused", "options") and not owns_menu:
    return
  if not keyboard_is_1p and st not in ("username", "pairing", "setup", "keybinds", "playing", "paused", "options") and key != pygame_mod.K_TAB:
    return
  if (key == pygame_mod.K_TAB and app_state.online_client is not None
      and st in ("playing", "paused")):
    if st == "playing":
      app_state.menu_owner = keyboard_device
    _toggle_online_pause(app_state)
    return
  if key == pygame_mod.K_TAB and st in (
      "playing", "paused", "title", "tutorial_select", "setup", "doubles_setup", "gameover",
      "options", "connecting", "room_menu", "room_code", "room_lobby",
  ):
    if st == "room_lobby" and app_state.lobby_leave_confirm:
      return
    if st == "options":
      app_state.state = app_state.options_return
    else:
      app_state.menu_owner = keyboard_device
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
    keyboard_index = 0
    if not shared_online_config and not controllers.auto_assign:
      keyboard_slots = [i for i, device in enumerate(controllers.assignments)
                        if device in (KEYBOARD_DEVICE, KEY_MOUSE_DEVICE)]
      if not keyboard_slots:
        if key == pygame_mod.K_ESCAPE:
          app_state.state = app_state.key_config_return
        return
      keyboard_index = keyboard_slots[0]
    result = app_state.key_config.handle_keydown(key, keyboard_index)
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
      confirm_username(app_state, use_jp)
  elif st == "title":
    if key in (pygame_mod.K_UP, pygame_mod.K_w):
      app_state.menu_cursor = (app_state.menu_cursor - 1) % len(
          menu_choices(app_state, use_jp)
      )
    elif key in (pygame_mod.K_DOWN, pygame_mod.K_s):
      app_state.menu_cursor = (app_state.menu_cursor + 1) % len(
          menu_choices(app_state, use_jp)
      )
    elif key == pygame_mod.K_ESCAPE:
      menu_back(app_state)
    elif key in (pygame_mod.K_SPACE, pygame_mod.K_RETURN, pygame_mod.K_KP_ENTER):
      menu_confirm(app_state, assets, pygame_mod)
  elif st == "tutorial_select":
    from smash_demo.client.app.tutorial import move_stage_selection, start_course, select_tutorial_category, tutorial_selection_back
    if key in (pygame_mod.K_LEFT, pygame_mod.K_a):
      move_stage_selection(app_state, horizontal=-1)
    elif key in (pygame_mod.K_RIGHT, pygame_mod.K_d):
      move_stage_selection(app_state, horizontal=1)
    elif key in (pygame_mod.K_UP, pygame_mod.K_w):
      move_stage_selection(app_state, vertical=-1)
    elif key in (pygame_mod.K_DOWN, pygame_mod.K_s):
      move_stage_selection(app_state, vertical=1)
    elif key in (pygame_mod.K_RETURN, pygame_mod.K_KP_ENTER, pygame_mod.K_SPACE):
      if app_state.tutorial.category is None:
        select_tutorial_category(app_state, ("basic", "character")[app_state.tutorial.category_cursor])
      else:
        start_course(app_state, assets, pygame_mod)
    elif key == pygame_mod.K_ESCAPE:
      tutorial_selection_back(app_state)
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
      reset_setup_navigation(app_state)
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
        and key in (pygame_mod.K_i, pygame_mod.K_k, pygame_mod.K_j, pygame_mod.K_l, pygame_mod.K_7, pygame_mod.K_BACKSPACE)
        else app_state.setup_player
    )
    if (
        not app_state.online_mode
        and not app_state.p2_is_cpu
        and key in (pygame_mod.K_w, pygame_mod.K_s, pygame_mod.K_a, pygame_mod.K_d, pygame_mod.K_1)
    ):
      key_player = 0
    if not controllers.auto_assign and not app_state.online_mode and not app_state.p2_is_cpu:
      keyboard_slots = [i for i, device in enumerate(controllers.assignments)
                        if device in (KEYBOARD_DEVICE, KEY_MOUSE_DEVICE)]
      if keyboard_slots:
        key_player = keyboard_slots[0]
    if app_state.custom_match:
      if key == pygame_mod.K_q and keyboard_is_1p:
        app_state.setup_player = 1 - app_state.setup_player
        return
      if not controllers.auto_assign and keyboard_slots:
        key_player = app_state.panel_for(keyboard_slots[0] + 1)
      elif key in (pygame_mod.K_i, pygame_mod.K_k, pygame_mod.K_j, pygame_mod.K_l,
                 pygame_mod.K_7, pygame_mod.K_BACKSPACE):
        key_player = app_state.panel_for(2)
      elif key in (pygame_mod.K_w, pygame_mod.K_a, pygame_mod.K_s, pygame_mod.K_d, pygame_mod.K_1):
        key_player = app_state.panel_for(1)
      else:
        key_player = app_state.setup_player
      if key_player is None:
        return
    if key in (pygame_mod.K_UP, pygame_mod.K_w, pygame_mod.K_i):
      setup_move(app_state, key_player, vertical=-1)
    elif key in (pygame_mod.K_DOWN, pygame_mod.K_s, pygame_mod.K_k):
      setup_move(app_state, key_player, vertical=1)
    elif key in (pygame_mod.K_LEFT, pygame_mod.K_a, pygame_mod.K_j):
      setup_move(app_state, key_player, horizontal=-1)
    elif key in (pygame_mod.K_RIGHT, pygame_mod.K_d, pygame_mod.K_l):
      setup_move(app_state, key_player, horizontal=1)
    elif key in (pygame_mod.K_ESCAPE, pygame_mod.K_BACKSPACE):
      if not setup_back(app_state, key_player):
        if app_state.online_client is not None:
          app_state.lobby_leave_confirm = True
          app_state.lobby_leave_selection = 1
        else:
          back_one_step(app_state, assets, pygame_mod)
    elif key == pygame_mod.K_TAB and not app_state.online_mode and not app_state.p2_is_cpu:
      app_state.setup_player = 1 - app_state.setup_player
    elif key in (pygame_mod.K_RETURN, pygame_mod.K_SPACE, pygame_mod.K_1, pygame_mod.K_7):
      if setup_confirm(app_state, key_player):
        if app_state.custom_match:
          confirm_panel(app_state, key_player, pygame_mod, assets)
          return
        app_state.setup_ready[key_player] = (team_is_valid(app_state.teams[key_player]) if app_state.online_mode
                                             else team_selection_valid(app_state.teams[key_player]))
        if app_state.setup_ready[key_player] and app_state.online_mode:
          submit_online_team(app_state)
        elif app_state.setup_ready[key_player] and (app_state.p2_is_cpu or all(app_state.setup_ready)):
          start_after_setup(app_state, pygame_mod, assets)
        elif app_state.setup_ready[key_player] and key in (pygame_mod.K_RETURN, pygame_mod.K_SPACE):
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
        app_state.key_config_return = "options"
        app_state.state = "keybinds"
      elif app_state.options_selection == 2:
        back_one_step(app_state, assets, pygame_mod)
      else:
        back_to_title(app_state)
  elif st == "pairing":
    if key == pygame_mod.K_SPACE:
      controllers.assign(KEYBOARD_DEVICE)
    elif key in (pygame_mod.K_ESCAPE, pygame_mod.K_RETURN) and (
        controllers.assignments[0] is None or is_menu_owner(
            controllers, getattr(app_state, "menu_owner", None) if app_state.pairing_return == "options" else None, keyboard_device
        )
    ):
      app_state.state = app_state.pairing_return
  elif st == "playing":
    tutorial = getattr(app_state, "tutorial", None)
    if tutorial and key == pygame_mod.K_ESCAPE:
      from smash_demo.client.app.tutorial import show_stage_select
      show_stage_select(app_state)
    elif tutorial and tutorial.course and tutorial.mode == "active" and key == pygame_mod.K_BACKSPACE:
      from smash_demo.client.app.tutorial import retry_course_step
      retry_course_step(app_state, assets, pygame_mod)
    elif tutorial and tutorial.course and tutorial.mode in ("active", "review") and key == pygame_mod.K_F1:
      from smash_demo.client.app.tutorial import open_teaching_review
      if tutorial.mode == "active":
        open_teaching_review(tutorial)
      else:
        tutorial.mode = "active"
    elif tutorial and tutorial.course and tutorial.mode in ("intro", "review") and key in (
        pygame_mod.K_LEFT, pygame_mod.K_RIGHT, pygame_mod.K_BACKSPACE):
      from smash_demo.client.app.tutorial import move_teaching_page
      move_teaching_page(tutorial, 1 if key == pygame_mod.K_RIGHT else -1)
    elif tutorial and tutorial.mode == "comparison_result" and key == pygame_mod.K_BACKSPACE:
      from smash_demo.client.app.tutorial_comparison import begin_comparison
      begin_comparison(app_state, assets, pygame_mod)
    elif tutorial and tutorial.mode not in ("active", "comparison_active"):
      if tutorial.mode == "cleared" and key in (pygame_mod.K_LEFT, pygame_mod.K_a, pygame_mod.K_RIGHT, pygame_mod.K_d, pygame_mod.K_UP, pygame_mod.K_w, pygame_mod.K_DOWN, pygame_mod.K_s):
        step = -1 if key in (pygame_mod.K_LEFT, pygame_mod.K_a, pygame_mod.K_UP, pygame_mod.K_w) else 1
        tutorial.clear_selection = (tutorial.clear_selection + step) % 3
      elif key in (pygame_mod.K_RETURN, pygame_mod.K_SPACE, pygame_mod.K_KP_ENTER):
        from smash_demo.client.app.tutorial import tutorial_confirm
        tutorial_confirm(app_state, assets, pygame_mod)
    elif (key == getattr(app_state.key_config, "keyboard_help_key", getattr(pygame_mod, "K_g", 103))
          and keyboard_is_1p and app_state.online_client is None and not tutorial):
      app_state.show_help_in_game = not app_state.show_help_in_game
    elif (key != pygame_mod.K_ESCAPE and not app_state.show_help_in_game
          and app_state.online_client is None and (tutorial or app_state.match_elapsed > 0)):
      for player in (app_state.p1, app_state.p2, *app_state.extra_players):
        if tutorial and player is not app_state.p1:
          continue
        if not player.is_cpu:
          control = player.control_id or player.pid
          if not controllers.auto_assign:
            if control not in (1, 2) or controllers.assignments[control - 1] not in (KEYBOARD_DEVICE, KEY_MOUSE_DEVICE):
              continue
            skill_keys = app_state.key_config.keyboard_skill_keys
          else:
            skill_keys = (
                app_state.key_config.keyboard_skill_keys
                if control == 1
                else player.skill_keys
            )
          for idx, k in enumerate(skill_keys):
            if key == k:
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
      app_state.gameover_selection = min(5 if getattr(app_state, 'rating_mode', False) or getattr(app_state, 'casual_replay_result_id', None) else 3, app_state.gameover_selection + 1)
    elif key == pygame_mod.K_ESCAPE:
      if getattr(app_state, 'rating_mode', False) or getattr(app_state, 'casual_replay_result_id', None):
        back_to_title(app_state)
        return
      if not app_state.lobby_leave_confirm:
        app_state.lobby_leave_confirm = True
        app_state.lobby_leave_selection = 1
      return
    elif key == pygame_mod.K_RETURN:
      activate_gameover_choice(app_state, assets, pygame_mod)
    elif key == pygame_mod.K_r:
      if getattr(app_state, "rating_mode", False) or (app_state.fixed_mode and not app_state.doubles_mode):
        app_state.gameover_selection = 0
        activate_gameover_choice(app_state, assets, pygame_mod)
      else:
        create_match_entities(pygame_mod, app_state, assets)
        app_state.winner = None
        app_state.state = "playing"
    elif key in (pygame_mod.K_SPACE,):
      if getattr(app_state, 'rating_mode', False):
        from smash_demo.client.app.rated_match import skip_animation
        if skip_animation(app_state):
          return
      back_one_step(app_state, assets, pygame_mod)


