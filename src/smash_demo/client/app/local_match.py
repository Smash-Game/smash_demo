"""ローカル対戦の1フレーム分の試合状態更新を担当する。"""

from smash_demo.client.input import mouse_move_input
from smash_demo.client.input.controller import KEYBOARD_DEVICE, KEY_MOUSE_DEVICE
from smash_demo.shared.simulation import determine_winner
from smash_demo.client.app.tutorial import tutorial_locks_player_movement, tutorial_ball_held


def step_local_match(app_state, pygame_mod, dt: float, sticks, mouse_canvas_pos, controllers=None) -> None:
  """ローカル対戦のPlayer、Ball、勝敗状態を1フレーム進める。"""
  tutorial = getattr(app_state, "tutorial", None)
  # During the teachable "now press smash" pause, retain the actual post-hit
  # state, including any short MAG buff, until the input releases the gate.
  if tutorial_ball_held(app_state) and tutorial.serve_gate == "smash":
    return
  app_state.match_elapsed += dt
  keys = pygame_mod.key.get_pressed()
  move_keys = getattr(getattr(app_state, "key_config", None), "keyboard_move_keys", None)
  if move_keys is not None:
    for player in (app_state.p1, app_state.p2, *app_state.extra_players):
      if (getattr(player, "control_id", None) or getattr(player, "pid", None)) == 1:
        player.key_map = dict(zip(("up", "down", "left", "right"), move_keys))
  if getattr(app_state, "rating_match_id", None):
    from smash_demo.client.app.rated_match import tick_activity
    active = (any(keys[key] for key in app_state.p1.key_map.values())
              or any(abs(value) > 0.15 for value in sticks[0])
              or mouse_canvas_pos is not None)
    tick_activity(app_state, dt, active)
  def selected_move(player, control):
    if controllers is None or controllers.auto_assign:
      return None
    device = controllers.assignments[control - 1]
    if device == KEY_MOUSE_DEVICE and mouse_canvas_pos is not None:
      return mouse_move_input((player.x, player.y), mouse_canvas_pos)
    if device in (KEYBOARD_DEVICE, KEY_MOUSE_DEVICE):
      move = (move_keys if control == 1 and move_keys is not None else
              (pygame_mod.K_w, pygame_mod.K_s, pygame_mod.K_a, pygame_mod.K_d))
      return (float(keys[move[3]] - keys[move[2]]),
              float(keys[move[1]] - keys[move[0]]))
    return sticks[control - 1]
  if False:
    app_state.p1.update_shields(dt)
    app_state.p2.update_shields(dt)
    for player in (app_state.p1, app_state.p2, *app_state.extra_players):
      player_stick = (
          sticks[player.control_id - 1] if player.control_id else (0.0, 0.0)
      )
      mouse_move = (
          mouse_move_input((player.x, player.y), mouse_canvas_pos)
          if mouse_canvas_pos is not None and player.control_id == 1
          else None
      )
      if player.control_id:
        assigned_move = selected_move(player, player.control_id)
        if assigned_move is not None:
          mouse_move = assigned_move
      player.update(dt, keys, app_state.ball, player_stick, move_override=mouse_move)
  else:
    mouse_move = (
        mouse_move_input((app_state.p1.x, app_state.p1.y), mouse_canvas_pos)
        if mouse_canvas_pos is not None
        else None
    )
    right_control = getattr(app_state.p2, "control_id", None) or 2
    assigned_p1 = selected_move(app_state.p1, 1)
    assigned_p2 = ((0.0, 0.0) if getattr(app_state, "tutorial", None) is not None
                   else selected_move(app_state.p2, right_control))
    if right_control == 1 and assigned_p2 is None and mouse_canvas_pos is not None:
      assigned_p2 = mouse_move_input((app_state.p2.x, app_state.p2.y), mouse_canvas_pos)
    if assigned_p1 is not None:
      mouse_move = assigned_p1
    if getattr(app_state, "custom_match", False):
      if app_state.p1.is_cpu:
        mouse_move = None
      if app_state.p2.is_cpu:
        assigned_p2 = None
    locked = tutorial_locks_player_movement(getattr(app_state, "tutorial", None), app_state.ball, app_state.p1)
    if locked:
      mouse_move = (0.0, 0.0)
      fixed_position = (app_state.p1.x, app_state.p1.y)
    app_state.p1.update(dt, keys, app_state.ball, sticks[0], move_override=mouse_move)
    if locked:
      app_state.p1.x, app_state.p1.y = fixed_position
      app_state.p1.vx = app_state.p1.vy = 0.0
    if not (getattr(app_state, "tutorial", None) is not None and app_state.tutorial.solo):
      if getattr(app_state, "tutorial", None) is not None:
        app_state.p2.update(dt, keys, app_state.ball, sticks[right_control - 1],
                            move_override=assigned_p2, allow_cpu_skills=False)
      else:
        app_state.p2.update(dt, keys, app_state.ball, sticks[right_control - 1], move_override=assigned_p2)
  if not (getattr(app_state, "tutorial", None) is not None and
          (app_state.tutorial.index == 0 or app_state.tutorial.comparison_no_ball or app_state.tutorial.serve_delay > 0 or tutorial_ball_held(app_state))):
    app_state.ball.update(
        dt, app_state.p1, app_state.p2, app_state.extra_players
    )

  if getattr(app_state, "tutorial", None) is not None:
    return

  if getattr(app_state, 'rating_match_id', None):
    app_state.rating_had_damage |= app_state.p1.hp < app_state.rating_last_hp
    app_state.rating_last_hp = app_state.p1.hp
    if app_state.p2.is_broken and not app_state.rating_last_broken:
      app_state.rating_breaks += 1
    app_state.rating_last_broken = app_state.p2.is_broken

  recorder = getattr(app_state, "replay_recorder", None)
  if recorder and (getattr(app_state, "rating_match_id", None) or
                   getattr(app_state, 'casual_replay_header', None)):
    recorder.capture(app_state)

  winner_pid = determine_winner(app_state.p1, app_state.p2)
  if winner_pid is not None:
    from smash_demo.client.app.casual_replay import finish as finish_casual_replay
    finish_casual_replay(app_state, winner_pid)
    if getattr(app_state, "rating_match_id", None):
      from smash_demo.client.app.rated_match import finish
      app_state.rating_won = winner_pid == 1
      finish(app_state, app_state.rating_won)
    if app_state.custom_match:
      side = "LEFT" if winner_pid == 1 else "RIGHT"
      app_state.winner = f"{side}  {app_state.seat_label(winner_pid - 1)} WIN!"
    elif winner_pid == 2 and app_state.p2.is_cpu:
      app_state.winner = "2P (CPU) WIN!"
    else:
      app_state.winner = f"{winner_pid}P WIN!"
    app_state.gameover_selection = 0
    app_state.state = "gameover"
