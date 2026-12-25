"""オンライン接続、ロビー進行、Snapshot反映を担当する。"""
import math
import time

from smash_demo.client.app.match_factory import create_match_entities
from smash_demo.client.input import mouse_move_input
from smash_demo.client.net import SNAPSHOT_TICK_RATE, OnlineClient
from smash_demo.client.prediction import (
    apply_online_snapshot,
    interpolate_online_state,
    predict_online_player,
)
from smash_demo.shared.rules import MAX_SMASH_STOCK, team_is_valid


def leave_online_session(app_state) -> None:
  app_state.online_rematch_pending = False
  app_state.online_returned_to_lobby = False
  app_state.lobby_leave_confirm = False
  app_state.lobby_leave_selection = 1
  if app_state.online_client is not None:
    app_state.online_client.close()
    app_state.online_client = None


def start_online_session(app_state, assets, pygame_mod) -> None:
  app_state.online_rematch_pending = False
  app_state.online_returned_to_lobby = False
  app_state.lobby_leave_confirm = False
  app_state.lobby_leave_selection = 1
  try:
    client = OnlineClient(
        app_state.server_address,
        app_state.teams[0],
        room_code=app_state.room_code if app_state.room_action == "join" else None,
        create_room=app_state.room_action == "create",
        name=app_state.player_name,
    )
    client.start()
    app_state.online_client = client
  except (OSError, ValueError) as exc:
    if app_state.online_client is not None:
      app_state.online_client.close()
    app_state.online_client = None
    app_state.online_message = f"Connection failed: {exc}"
    return
  create_match_entities(pygame_mod, app_state, assets)
  app_state.p1.is_cpu = app_state.p2.is_cpu = False
  app_state.winner = None
  app_state.show_help_in_game = False
  app_state.online_message = "Waiting for opponent..."
  app_state.state = "connecting"


def cycle_lobby_role(app_state) -> None:
  client = app_state.online_client
  if (
      client is None
      or not client.is_owner
      or client.phase != "lobby"
      or not client.roster
  ):
    return
  app_state.lobby_cursor %= len(client.roster)
  member = client.roster[app_state.lobby_cursor]
  member_id = member.get("id")
  if not isinstance(member_id, int):
    return
  roles = ("spectator", "1P", "2P")
  current_role = member.get("room_role", "spectator")
  next_role = (
      roles[(roles.index(current_role) + 1) % len(roles)]
      if current_role in roles
      else "1P"
  )
  try:
    client.set_member_role(member_id, next_role)
    app_state.online_message = ""
  except OSError as exc:
    app_state.online_message = f"Role update failed: {exc}"


def start_lobby_match(app_state, use_jp: bool) -> None:
  client = app_state.online_client
  if client is None or not client.is_owner or client.phase != "lobby":
    return
  roles = {member.get("room_role"): member.get("id") for member in client.roster}
  member_ids = [roles.get("1P"), roles.get("2P")]
  if not all(isinstance(member_id, int) for member_id in member_ids):
    app_state.online_message = (
        "1Pと2Pを1人ずつ設定してください。"
        if use_jp
        else "Assign one participant to 1P and one to 2P."
    )
    return
  try:
    client.select_players(member_ids)
  except OSError as exc:
    app_state.online_message = f"Starting skill selection failed: {exc}"


def submit_online_team(app_state) -> None:
  client = app_state.online_client
  if client is None or client.role != "team_select":
    return
  app_state.setup_ready[0] = len(app_state.teams[0]) == 3 and team_is_valid(
      app_state.teams[0]
  )
  if not app_state.setup_ready[0]:
    return
  try:
    client.submit_team(app_state.teams[0])
  except OSError as exc:
    app_state.setup_ready[0] = False
    app_state.online_message = f"Skill selection failed: {exc}"


def _handle_online_packet(app_state, packet, use_jp: bool) -> None:
  client = app_state.online_client
  if not packet:
    return
  kind = packet.get("type")
  if kind == "status":
    if packet.get("mode") != "fixed":
      raise ValueError(
          "Server does not support fixed skills; update server.py and main.py"
      )
    app_state.online_message = packet.get("message", "")
    if client.phase == "lobby":
      if (
          app_state.state != "room_lobby"
          or client.phase_changed_from == "team_select"
      ):
        app_state.setup_ready = [False, False]
      app_state.lobby_cursor = min(
          app_state.lobby_cursor, max(0, len(client.roster) - 1)
      )
      if app_state.state == "gameover" and app_state.online_rematch_pending:
        app_state.online_rematch_pending = False
        from smash_demo.client.app.state import online_roster_has_matchup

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
      elif app_state.state != "gameover":
        app_state.state = "room_lobby"
        app_state.winner = None
    elif client.phase == "team_select":
      app_state.online_rematch_pending = False
      app_state.online_returned_to_lobby = False
      if client.phase_changed_from is not None:
        app_state.lobby_leave_confirm = False
      if client.role == "team_select":
        if app_state.state != "setup":
          app_state.setup_player, app_state.setup_slot = 0, 0
          app_state.setup_slots = [0, 0]
          app_state.setup_modes = ["top", "top"]
          app_state.setup_grid = [0, 0]
          app_state.setup_picks = [[], []]
          app_state.setup_error_until = [0.0, 0.0]
          app_state.setup_ready = [False, False]
        app_state.state = "setup"
      else:
        app_state.state = "room_lobby"
    elif client.phase == "paused" and app_state.state in ("playing", "paused"):
      app_state.state = "paused"
    elif client.phase == "playing" and app_state.state in (
        "connecting",
        "room_lobby",
        "setup",
        "gameover",
        "paused",
    ):
      app_state.online_rematch_pending = False
      app_state.online_returned_to_lobby = False
      app_state.lobby_leave_confirm = False
      app_state.state = "playing"
      app_state.winner = None
    elif client.phase == "finished":
      if app_state.state != "gameover" and not app_state.online_returned_to_lobby:
        app_state.winner = client.last_result or "Match finished"
        app_state.gameover_selection = 0
        app_state.online_rematch_pending = False
        app_state.online_gameover_entered_at = time.monotonic()
        app_state.state = "gameover"
  elif kind == "error":
    if packet.get("code") == "INVALID_PHASE" and app_state.state in (
        "playing",
        "paused",
        "gameover",
    ):
      pass
    else:
      app_state.online_message = packet.get("message", "Online error")
      if app_state.state not in ("room_lobby", "setup", "gameover"):
        leave_online_session(app_state)
        app_state.state = "title"
        app_state.menu_stage, app_state.menu_cursor = "mode", 0
  elif kind == "snapshot":
    snapshot_phase = packet.get("phase", "playing")
    if snapshot_phase == "paused":
      if not (
          client.pause_key_config_active
          and app_state.state == "keybinds"
          and app_state.key_config_return == "paused"
      ):
        app_state.state = "paused"
    elif snapshot_phase == "playing":
      if app_state.state == "paused":
        app_state.state = "playing"
    elif app_state.state == "paused" or client.phase == "paused":
      return
    snapshot = packet.get("state", {})
    if (
        isinstance(snapshot, dict)
        and isinstance(snapshot.get("players"), list)
        and len(snapshot["players"]) == 2
        and isinstance(snapshot.get("ball"), dict)
    ):
      if snapshot.get("mode") != "fixed":
        raise ValueError(
            "Server does not support fixed skills; update server.py and main.py"
        )
      app_state.online_stock_limit = max(
          1, min(MAX_SMASH_STOCK, int(snapshot.get("max_smash_stock", 1)))
      )
      old_curve = app_state.ball.curve_rate
      apply_online_snapshot((app_state.p1, app_state.p2), app_state.ball, snapshot)
      if client.pid in (1, 2):
        local_player = app_state.p1 if client.pid == 1 else app_state.p2
        client.server_confirmed_x = local_player.x
        client.server_confirmed_y = local_player.y
        for _, input_x, input_y, input_dt in client.pending_inputs:
          predict_online_player(local_player, (input_x, input_y), input_dt)
        if client.pending_inputs:
          total_dt = sum(item[3] for item in client.pending_inputs)
          client.player_lead_dt = total_dt if total_dt > 0 else 0.0
        else:
          client.player_lead_dt = 0.0
      if "spin_elapsed" not in snapshot["ball"] and (
          not app_state.ball.curve_rate or not old_curve
      ):
        app_state.ball.spin_elapsed = 0.0
      app_state.match_elapsed = app_state.ball.elapsed
      app_state.online_message = ""
      if not snapshot.get("winner") and app_state.state in (
          "connecting",
          "room_lobby",
          "setup",
          "gameover",
      ):
        app_state.online_rematch_pending = False
        app_state.online_returned_to_lobby = False
        app_state.state = "playing"
        app_state.winner = None
      if snapshot.get("winner") and app_state.state in ("playing", "paused"):
        app_state.winner = snapshot["winner"]
        app_state.gameover_selection = 0
        app_state.online_rematch_pending = False
        app_state.online_returned_to_lobby = False
        app_state.online_gameover_entered_at = time.monotonic()
        app_state.state = "gameover"


def step_online_session(
    app_state,
    pygame_mod,
    dt: float,
    sticks,
    inputs,
    controllers,
    mouse_canvas_pos,
    use_jp: bool,
) -> None:
  client = app_state.online_client
  if client is None:
    return
  try:
    packet = client.poll()
    _handle_online_packet(app_state, packet, use_jp)
    if app_state.online_client is not None:
      client = app_state.online_client
      if client.phase == "paused" and client.pause_key_config_active:
        if app_state.state == "paused":
          app_state.key_config.enter(shared_online=True)
          app_state.key_config_return = "paused"
          app_state.state = "keybinds"
          display = app_state.key_config.online_display_bindings(
              controllers.assignments[0]
          )
          client.request_pause_key_config(
              "update", display["keyboard_keys"], display["controller_buttons"]
          )
      elif (
          client.phase == "paused"
          and app_state.state == "keybinds"
          and app_state.key_config_return == "paused"
      ):
        app_state.state = "paused"
      elif client.phase == "playing" and app_state.state == "paused":
        app_state.state = "playing"
      client.phase_changed_from = None
      if (
          app_state.state in ("connecting", "room_lobby", "setup")
          and time.monotonic() - client.last_received > 5.0
      ):
        app_state.online_message = (
            "Server not responding. Check address and UDP port."
        )
      elif (
          app_state.state in ("playing", "paused")
          and time.monotonic() - client.last_received > 5.0
      ):
        app_state.winner = "Server disconnected"
        app_state.gameover_selection = 0
        app_state.online_rematch_pending = False
        app_state.online_gameover_entered_at = time.monotonic()
        app_state.state = "gameover"
      if app_state.state != "paused":
        app_state.ball.spin_elapsed += dt if app_state.ball.curve_rate else 0.0
      if app_state.state == "playing":
        if client.role == "player" and not getattr(client, "countdown_ticks", 0):
          keys = pygame_mod.key.get_pressed()
          from smash_demo.client.input.controller import KEYBOARD_DEVICE, KEY_MOUSE_DEVICE
          device = controllers.assignments[0]
          keyboard_enabled = controllers.auto_assign or device in (KEYBOARD_DEVICE, KEY_MOUSE_DEVICE)
          move_keys = getattr(app_state.key_config, "keyboard_move_keys",
                              (pygame_mod.K_w, pygame_mod.K_s, pygame_mod.K_a, pygame_mod.K_d))
          move = (
              (float(keys[move_keys[3]] - keys[move_keys[2]]) if keyboard_enabled else 0.0) + sticks[0][0],
              (float(keys[move_keys[1]] - keys[move_keys[0]]) if keyboard_enabled else 0.0) + sticks[0][1],
          )
          local_player = app_state.p1 if client.pid == 1 else app_state.p2
          if mouse_canvas_pos is not None and (controllers.auto_assign or device == KEY_MOUSE_DEVICE):
            move = mouse_move_input(
                (local_player.x, local_player.y), mouse_canvas_pos
            )
          else:
            length = math.hypot(*move)
            if length > 1.0:
              move = (move[0] / length, move[1] / length)
          skills = [
              i
              for i, key in enumerate(app_state.key_config.keyboard_skill_keys)
              if keyboard_enabled and keys[key]
          ]
          local_controller = inputs.get(controllers.assignments[0])
          if local_controller:
            skills.extend(
                i for i, down in enumerate(app_state.key_config.controller_actions_down(
                    controllers.assignments[0], local_controller)) if down
            )
          client.send_input(move, skills, dt)
          if local_player.dash_timer <= 0:
            predict_online_player(local_player, move, dt)
        else:
          client.send_input((0, 0), [], dt)
      elif app_state.state != "gameover" or app_state.winner != "Server disconnected":
        client.send_input((0, 0), [], dt)
    if (
        app_state.online_client is not None
        and not getattr(app_state.online_client, "countdown_ticks", 0)
        and app_state.online_client.phase == "playing"
        and app_state.state == "playing"
    ):
      client = app_state.online_client
      local_pid = client.pid if client.role == "player" else None
      client.update_interpolation_delay(dt)
      player_lead_dt = sum(item[3] for item in client.pending_inputs)
      player_lead_ticks = player_lead_dt * SNAPSHOT_TICK_RATE
      interpolate_online_state(
          (app_state.p1, app_state.p2),
          app_state.ball,
          client.snapshot_history,
          local_pid,
          time.monotonic(),
          client.interpolation_delay_ticks,
          player_lead_ticks,
      )
  except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
    app_state.online_message = f"Connection error: {exc}"
    leave_online_session(app_state)
    app_state.state = "title"
