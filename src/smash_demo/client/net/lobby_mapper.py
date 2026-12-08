"""サーバーからの ROOM_STATUS / MATCH_END メッセージをクライアント状態へ変換するマッパー。"""
from smash_demo.shared.protocol import ProtocolError


def format_winner_label(winner) -> str | None:
  if winner == 1:
    return "1P WIN!"
  if winner == 2:
    return "2P WIN!"
  if winner == "draw":
    return "Draw"
  return None


def map_room_status_message(client, message) -> dict:
  payload = message.payload
  if "self_member_id" not in payload:
    raise ProtocolError("server ROOM_STATUS is missing the session member identifier")
  phase = payload["phase"]
  if phase != client.phase:
    client.phase_changed_from = client.phase
  if phase == "playing" and client.phase != "playing":
    client._reset_match_inputs()
    client._reset_snapshot_history()

  roster = []
  self_member = None
  for member in payload["members"]:
    member_id = member["member_id"]
    room_role = member["role"]
    match_pid = 1 if room_role == "1p" else 2 if room_role == "2p" else None
    roster.append({
        "id": member_id,
        "name": member["display_name"],
        "owner": member_id == payload["owner_member_id"],
        "in_match": member["in_match"],
        "match_pid": match_pid if member["in_match"] else None,
        "room_role": room_role.upper() if match_pid else "spectator",
        "ready": member["ready"],
    })
    if member_id == payload["self_member_id"]:
      self_member = member

  if self_member is None:
    raise ProtocolError("room_status does not contain this session's member")
  role_name = self_member["role"]
  client.pid = (
      1 if role_name == "1p" else 2 if role_name == "2p" else None
  ) if self_member["in_match"] else None
  if phase == "team_select":
    client.role = "team_select" if client.pid is not None else "spectator"
  elif phase in ("playing", "paused", "finished"):
    client.role = "player" if client.pid is not None else "spectator"
  else:
    client.role = "lobby"
  client.member_id = payload["self_member_id"]
  client.is_owner = client.member_id == payload["owner_member_id"]
  client.is_pause_owner = (
      client.member_id == payload.get("pause_owner_member_id")
  )
  client.pause_key_config_active = bool(payload.get("pause_key_config_active", False))
  client.pause_key_config_ready = (
      client.member_id in payload.get("pause_key_config_ready_member_ids", ())
  )
  client.pause_key_config_bindings = payload.get("pause_key_config_bindings", {})
  client.roster = roster
  client.team_acknowledged = bool(self_member["ready"])
  client.phase = phase
  client.started = phase in ("playing", "paused", "finished")
  client.last_result = payload.get("last_result", client.last_result)
  client.room_code = payload["room_id"]
  if phase == "lobby":
    client.team_submitted = False
    client.team_acknowledged = False
  return {
      "type": "status",
      "mode": "fixed",
      "phase": phase,
      "started": client.started,
      "pid": client.pid,
      "role": client.role,
      "member_id": client.member_id,
      "owner": client.is_owner,
      "pause_owner": client.is_pause_owner,
      "pause_key_config_active": client.pause_key_config_active,
      "pause_key_config_ready": client.pause_key_config_ready,
      "pause_key_config_bindings": client.pause_key_config_bindings,
      "roster": roster,
      "last_result": client.last_result,
      "room": client.room_code,
      "message": "",
  }
