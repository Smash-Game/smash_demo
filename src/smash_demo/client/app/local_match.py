"""ローカル対戦の1フレーム分の試合状態更新を担当する。"""

from smash_demo.client.input import mouse_move_input
from smash_demo.client.input.controller import KEYBOARD_DEVICE, KEY_MOUSE_DEVICE
from smash_demo.shared.simulation import determine_winner


def step_local_match(app_state, pygame_mod, dt: float, sticks, mouse_canvas_pos, controllers=None) -> None:
  """ローカル対戦のPlayer、Ball、勝敗状態を1フレーム進める。"""
  app_state.match_elapsed += dt
  keys = pygame_mod.key.get_pressed()
  def selected_move(player, control):
    if controllers is None or controllers.auto_assign:
      return None
    device = controllers.assignments[control - 1]
    if device == KEY_MOUSE_DEVICE and mouse_canvas_pos is not None:
      return mouse_move_input((player.x, player.y), mouse_canvas_pos)
    if device in (KEYBOARD_DEVICE, KEY_MOUSE_DEVICE):
      return (float(keys[pygame_mod.K_d] - keys[pygame_mod.K_a]),
              float(keys[pygame_mod.K_s] - keys[pygame_mod.K_w]))
    return sticks[control - 1]
  if app_state.doubles_mode:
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
    assigned_p1 = selected_move(app_state.p1, 1)
    assigned_p2 = selected_move(app_state.p2, 2)
    if assigned_p1 is not None:
      mouse_move = assigned_p1
    app_state.p1.update(dt, keys, app_state.ball, sticks[0], move_override=mouse_move)
    app_state.p2.update(dt, keys, app_state.ball, sticks[1], move_override=assigned_p2)
  app_state.ball.update(
      dt, app_state.p1, app_state.p2, app_state.extra_players
  )

  winner_pid = determine_winner(app_state.p1, app_state.p2)
  if winner_pid is not None:
    if app_state.doubles_mode:
      app_state.winner = "RIGHT TEAM WIN!" if winner_pid == 2 else "LEFT TEAM WIN!"
    elif winner_pid == 2 and app_state.p2.is_cpu:
      app_state.winner = "2P (CPU) WIN!"
    else:
      app_state.winner = f"{winner_pid}P WIN!"
    app_state.gameover_selection = 0
    app_state.state = "gameover"
