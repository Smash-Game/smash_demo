"""ローカル対戦・ダブルス対戦の生成/更新とオンラインセッションの1フレーム進行制御。"""
import math
import time

from smash_demo.client.input import mouse_move_input
from key_config import KeyConfig
from smash_demo.client.net import SNAPSHOT_TICK_RATE, OnlineClient
from smash_demo.client.prediction import (
    apply_online_snapshot,
    interpolate_online_state,
    predict_online_player,
)
from smash_demo.client.presentation.theme import BLUE, RED
from smash_demo.shared.rules import (
    BALL_RADIUS,
    DOUBLES_LEVEL_GROWTH,
    DOUBLES_SCALE,
    MAX_HP,
    MAX_SMASH_STOCK,
    PLAYER_CORE_RADIUS,
    MatchGeometry,
    team_is_valid,
)
from smash_demo.shared.simulation import Ball, Player, determine_winner


def create_match_entities(pygame_mod, app_state, assets) -> None:
  if app_state.key_config is None:
    app_state.key_config = KeyConfig(pygame_mod)
  is_local_doubles = app_state.doubles_mode and not app_state.online_mode
  geom = MatchGeometry.for_mode(is_local_doubles)
  app_state.geometry = geom
  app_state.match_elapsed = 0.0
  app_state.extra_players = []
  if is_local_doubles:
    left_health, right_health = [MAX_HP], [MAX_HP]
    left_limit, right_limit = [MAX_HP], [MAX_HP]
    left_shields, right_shields = [], []
    seat_info = ((1, 1, 0.34), (3, 1, 0.66), (2, 2, 0.34), (4, 2, 0.66))
    double_players = []
    for seat, (pid, side, y_ratio) in enumerate(seat_info):
      role = app_state.doubles_assignments[seat]
      control = 1 if role == "1P" else 2 if role == "2P" else None
      key_map = (
          {
              "up": pygame_mod.K_w,
              "down": pygame_mod.K_s,
              "left": pygame_mod.K_a,
              "right": pygame_mod.K_d,
          }
          if control != 2
          else {
              "up": pygame_mod.K_i,
              "down": pygame_mod.K_k,
              "left": pygame_mod.K_j,
              "right": pygame_mod.K_l,
          }
      )
      skill_keys = (
          (app_state.key_config.keyboard_skill_keys.copy() if control == 1 else
           [pygame_mod.K_1, pygame_mod.K_2, pygame_mod.K_3, pygame_mod.K_4])
          if control != 2
          else [pygame_mod.K_7, pygame_mod.K_8, pygame_mod.K_9, pygame_mod.K_0]
      )
      team = (
          app_state.teams[control - 1]
          if control
          else app_state.doubles_cpu_teams[seat]
      )
      img = assets.p1_img if side == 1 else assets.p2_img
      if img:
        diameter = max(2, round(PLAYER_CORE_RADIUS * 2 * DOUBLES_SCALE))
        img = pygame_mod.transform.smoothscale(img, (diameter, diameter))
      player = Player(
          pid,
          geom.field_left + 130 if side == 1 else geom.field_right - 130,
          geom.field_top + geom.field_height * y_ratio,
          BLUE if side == 1 else RED,
          key_map,
          skill_keys,
          img,
          is_cpu=control is None,
          fixed_team=team,
          side=side,
          scale=DOUBLES_SCALE,
          health=left_health if side == 1 else right_health,
          control_id=control,
          shields=left_shields if side == 1 else right_shields,
          health_limit=left_limit if side == 1 else right_limit,
          geometry=geom,
      )
      player.doubles = True
      player.cpu_level = app_state.cpu_level
      double_players.append(player)
    double_players[0].teammate, double_players[1].teammate = (
        double_players[1],
        double_players[0],
    )
    double_players[2].teammate, double_players[3].teammate = (
        double_players[3],
        double_players[2],
    )
    app_state.p1, app_state.p2 = double_players[0], double_players[2]
    app_state.extra_players = [double_players[1], double_players[3]]
    diameter = max(2, round(BALL_RADIUS * 2 * DOUBLES_SCALE))
    scaled_ball = (
        pygame_mod.transform.smoothscale(assets.ball_img, (diameter, diameter))
        if assets.ball_img
        else None
    )
    scaled_smash = (
        pygame_mod.transform.smoothscale(assets.smash_ball_img, (diameter, diameter))
        if assets.smash_ball_img
        else None
    )
    app_state.ball = Ball(
        scaled_ball,
        scaled_smash,
        scale=DOUBLES_SCALE,
        level_growth=DOUBLES_LEVEL_GROWTH,
        geometry=geom,
    )
    return

  p1 = Player(
      1,
      geom.field_left + 140,
      geom.center_y_int,
      BLUE,
      {
          "up": pygame_mod.K_w,
          "down": pygame_mod.K_s,
          "left": pygame_mod.K_a,
          "right": pygame_mod.K_d,
      },
      app_state.key_config.keyboard_skill_keys.copy(),
      assets.p1_img,
      is_cpu=False,
      fixed_team=(
          app_state.teams[0]
          if app_state.fixed_mode or app_state.online_mode
          else None
      ),
      geometry=geom,
  )
  p2 = Player(
      2,
      geom.field_right - 140,
      geom.center_y_int,
      RED,
      {
          "up": pygame_mod.K_i,
          "down": pygame_mod.K_k,
          "left": pygame_mod.K_j,
          "right": pygame_mod.K_l,
      },
      [pygame_mod.K_7, pygame_mod.K_8, pygame_mod.K_9, pygame_mod.K_0],
      assets.p2_img,
      is_cpu=app_state.p2_is_cpu and not app_state.online_mode,
      fixed_team=(
          (
              app_state.cpu_team
              if app_state.p2_is_cpu and not app_state.online_mode
              else app_state.teams[1]
          )
          if app_state.fixed_mode or app_state.online_mode
          else None
      ),
      geometry=geom,
  )
  p2.cpu_level = app_state.cpu_level
  app_state.p1 = p1
  app_state.p2 = p2
  app_state.ball = Ball(assets.ball_img, assets.smash_ball_img, geometry=geom)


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
          app_state.key_config.enter()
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
        if client.role == "player":
          keys = pygame_mod.key.get_pressed()
          move = (
              float(keys[pygame_mod.K_d] - keys[pygame_mod.K_a]) + sticks[0][0],
              float(keys[pygame_mod.K_s] - keys[pygame_mod.K_w]) + sticks[0][1],
          )
          local_player = app_state.p1 if client.pid == 1 else app_state.p2
          if mouse_canvas_pos is not None:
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
              if keys[key]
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


def step_local_match(app_state, pygame_mod, dt: float, sticks, mouse_canvas_pos) -> None:
  app_state.match_elapsed += dt
  keys = pygame_mod.key.get_pressed()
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
      player.update(dt, keys, app_state.ball, player_stick, move_override=mouse_move)
  else:
    mouse_move = (
        mouse_move_input((app_state.p1.x, app_state.p1.y), mouse_canvas_pos)
        if mouse_canvas_pos is not None
        else None
    )
    app_state.p1.update(dt, keys, app_state.ball, sticks[0], move_override=mouse_move)
    app_state.p2.update(dt, keys, app_state.ball, sticks[1])
  app_state.ball.update(
      dt, app_state.p1, app_state.p2, app_state.extra_players
  )

  winner_pid = determine_winner(app_state.p1, app_state.p2)
  if winner_pid is not None:
    if app_state.doubles_mode:
      app_state.winner = "RED TEAM WIN!" if winner_pid == 2 else "BLUE TEAM WIN!"
    elif winner_pid == 2 and app_state.p2.is_cpu:
      app_state.winner = "2P (CPU) WIN!"
    else:
      app_state.winner = f"{winner_pid}P WIN!"
    app_state.gameover_selection = 0
    app_state.state = "gameover"
