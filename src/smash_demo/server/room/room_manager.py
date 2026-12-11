"""ルーム作成・参加・ロール割当・チーム選択・離脱/オーナー移譲を管理する RoomManager。"""
import secrets

from smash_demo.shared.rules import team_is_valid

ROOM_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
ROOM_CODE_LENGTH = 6
MAX_ROOM_MEMBERS = 8

PHASE_CONNECT_MESSAGES = {
    "lobby": "Select two participants to start the next match.",
    "team_select": "The selected players are choosing their skills.",
    "playing": "Watching the current match.",
    "finished": "The match has finished.",
}


class RoomError(Exception):
  """Structured error raised on invalid room or lobby control requests."""

  def __init__(self, code: str, message: str):
    super().__init__(message)
    self.code = code
    self.message = message


class RoomManager:
  def __init__(self):
    self.rooms = {}
    self.endpoint_rooms = {}

  def get_for_endpoint(self, endpoint):
    room_code = self.endpoint_rooms.get(endpoint)
    return room_code, self.rooms.get(room_code)

  def add_room(self, room_code, room):
    self.rooms[room_code] = room

  def add_member(self, room_code, room, endpoint, client):
    room["clients"][endpoint] = client
    self.endpoint_rooms[endpoint] = room_code

  def remove_member(self, room_code, endpoint):
    room = self.rooms.get(room_code)
    if room is None:
      return None
    client = room["clients"].pop(endpoint, None)
    self.endpoint_rooms.pop(endpoint, None)
    if not room["clients"]:
      self.rooms.pop(room_code, None)
    return client

  def create_room_code(self) -> str:
    while True:
      code = "".join(
          secrets.choice(ROOM_ALPHABET) for _ in range(ROOM_CODE_LENGTH)
      )
      if code not in self.rooms:
        return code

  @staticmethod
  def roster(room) -> list[dict]:
    return [
        {
            "member_id": client["member_id"],
            "display_name": client.get("name", f"Player {client['member_id']}"),
            "role": str(client["room_role"]).lower(),
            "ready": client["ready"],
            "in_match": client["pid"] in (1, 2),
            "owner": endpoint == room["owner"],
        }
        for endpoint, client in sorted(
            room["clients"].items(), key=lambda item: item[1]["member_id"]
        )
    ]

  def create_or_join(
      self,
      *,
      create: bool,
      endpoint,
      client_id: str,
      team,
      name: str,
      room_code: str | None,
      now: float,
  ):
    if not isinstance(team, (list, tuple)) or not team_is_valid(team):
      raise RoomError("INVALID_INPUT", "Select three different fixed-skill characters.")

    existing_code, existing_room = self.get_for_endpoint(endpoint)
    if existing_room is not None:
      existing_client = existing_room["clients"].get(endpoint)
      if existing_client is not None and existing_client["id"] == client_id:
        existing_client["last_seen"] = now
        return existing_code, existing_room, existing_client, False

    if create:
      room_code = self.create_room_code()
      room = {
          "code": room_code,
          "owner": endpoint,
          "next_member_id": 1,
          "clients": {},
          "phase": "lobby",
          "pause_owner_member_id": None,
          "pause_key_config_active": False,
          "pause_key_config_ready_member_ids": [],
          "pause_key_config_bindings": {},
          "players": None,
          "ball": None,
          "winner": None,
          "last_result": "",
          "finished_at": None,
          "winner_pid": None,
          "end_reason": "hp_zero",
          "match_id": None,
          "finished_snapshot_sent": False,
          "last_finished_status": None,
          "active_members": [],
          "tick": 0,
          "last_waiting_status": 0.0,
      }
      self.add_room(room_code, room)
    else:
      if (
          not isinstance(room_code, str)
          or len(room_code) != ROOM_CODE_LENGTH
          or any(char not in ROOM_ALPHABET for char in room_code)
      ):
        raise RoomError("INVALID_INPUT", "Enter a valid six-character room code.")
      room = self.rooms.get(room_code)
      if room is None:
        raise RoomError(
            "ROOM_NOT_FOUND",
            "Room not found. Check the code or create a new room.",
        )

    if len(room["clients"]) >= MAX_ROOM_MEMBERS:
      raise RoomError(
          "ROOM_FULL",
          f"Room is full (maximum {MAX_ROOM_MEMBERS} participants).",
      )

    member_id = room["next_member_id"]
    room["next_member_id"] += 1
    raw_name = str(name or "").strip()[:24]
    display_name = raw_name if raw_name else f"Player {member_id}"
    used_names = {client.get("name", "").casefold() for client in room["clients"].values()}
    # Reserve unique names for the default Player family, including an explicitly
    # chosen "Player 2" that would otherwise collide with an existing default.
    default_family = display_name.casefold() == "player" or (
        display_name.casefold().startswith("player ") and display_name[7:].isdigit()
    )
    if default_family and display_name.casefold() in used_names:
      number = 2
      while f"player {number}" in used_names:
        number += 1
      display_name = f"Player {number}"
    client = {
        "id": client_id,
        "member_id": member_id,
        "name": display_name,
        "pid": None,
        "role": "lobby",
        "team": list(team),
        "move": [0.0, 0.0],
        "last_seen": now,
        "last_seq": -1,
        "ack": 0,
        "events": set(),
        "ready": False,
        "room_role": "spectator",
    }
    self.add_member(room_code, room, endpoint, client)
    return room_code, room, client, True

  @staticmethod
  def assign_role(room, endpoint, member_id: int, role: str, now: float) -> None:
    client = room["clients"].get(endpoint)
    if client is None:
      raise RoomError("INVALID_PHASE", "Join a room before assigning roles.")
    client["last_seen"] = now
    if endpoint != room["owner"]:
      raise RoomError("NOT_AUTHORIZED", "Only the room creator can assign roles.")
    if room["phase"] != "lobby":
      raise RoomError("INVALID_PHASE", "Roles can only be changed in the lobby.")
    normalized_role = "1P" if role == "1p" else "2P" if role == "2p" else role
    if type(member_id) is not int or normalized_role not in ("1P", "2P", "spectator"):
      raise RoomError("INVALID_INPUT", "Choose a valid participant and role.")
    target = next(
        (m for m in room["clients"].values() if m["member_id"] == member_id),
        None,
    )
    if target is None:
      raise RoomError("INVALID_INPUT", "That participant is no longer in the room.")
    if normalized_role in ("1P", "2P"):
      for member in room["clients"].values():
        if member is not target and member["room_role"] == normalized_role:
          member["room_role"] = "spectator"
    target["room_role"] = normalized_role

  @staticmethod
  def pause_match(room, endpoint, now: float) -> None:
    client = room["clients"].get(endpoint)
    if (client is None or client.get("pid") not in (1, 2)
        or room["phase"] != "playing"):
      raise RoomError("INVALID_PHASE", "Only an active player can pause the match.")
    client["last_seen"] = now
    room["phase"] = "paused"
    room["pause_owner_member_id"] = client["member_id"]
    room["pause_key_config_active"] = False
    room["pause_key_config_ready_member_ids"] = []
    room["pause_key_config_bindings"] = {}
    room["last_waiting_status"] = now
    for member in room["clients"].values():
      if member.get("pid") in (1, 2):
        member["move"] = [0.0, 0.0]

  @staticmethod
  def resume_match(room, endpoint, now: float) -> None:
    client = room["clients"].get(endpoint)
    if (client is None or client.get("pid") not in (1, 2)
        or room["phase"] != "paused"):
      raise RoomError("INVALID_PHASE", "Only an active player can resume the match.")
    if client["member_id"] != room.get("pause_owner_member_id"):
      raise RoomError("NOT_AUTHORIZED", "Only the player who paused can resume the match.")
    client["last_seen"] = now
    room["phase"] = "playing"
    room["pause_owner_member_id"] = None
    room["pause_key_config_active"] = False
    room["pause_key_config_ready_member_ids"] = []
    room["pause_key_config_bindings"] = {}
    for member in room["clients"].values():
      if member.get("pid") in (1, 2):
        member["move"] = [0.0, 0.0]
        member["last_seq"] = -1
        member["ack"] = 0
        member["events"].clear()

  @staticmethod
  def pause_key_config(
      room, endpoint, action: str, now: float, keyboard_keys=None,
      controller_buttons=None,
  ) -> None:
    client = room["clients"].get(endpoint)
    if (client is None or client.get("pid") not in (1, 2)
        or room["phase"] != "paused"):
      raise RoomError("INVALID_PHASE", "Key settings are only available while the match is paused.")
    if action == "open":
      if client["member_id"] != room.get("pause_owner_member_id"):
        raise RoomError("NOT_AUTHORIZED", "Only the player who paused can open key settings.")
      room["pause_key_config_active"] = True
      room["pause_key_config_ready_member_ids"] = []
      room["pause_key_config_bindings"] = {}
      room["pause_key_config_bindings"][str(client["pid"])] = {
          "keyboard_keys": list(keyboard_keys),
          "controller_buttons": list(controller_buttons),
      }
    elif action == "update":
      if not room.get("pause_key_config_active"):
        raise RoomError("INVALID_PHASE", "Shared key settings are not open.")
      room["pause_key_config_bindings"][str(client["pid"])] = {
          "keyboard_keys": list(keyboard_keys),
          "controller_buttons": list(controller_buttons),
      }
    elif action == "ready":
      if not room.get("pause_key_config_active"):
        raise RoomError("INVALID_PHASE", "Shared key settings are not open.")
      ready_ids = room["pause_key_config_ready_member_ids"]
      if client["member_id"] not in ready_ids:
        ready_ids.append(client["member_id"])
      active_ids = {
          member["member_id"] for member in room["clients"].values()
          if member.get("pid") in (1, 2)
      }
      if active_ids.issubset(set(ready_ids)):
        room["pause_key_config_active"] = False
        room["pause_key_config_ready_member_ids"] = []
    else:
      raise RoomError("INVALID_INPUT", "Unknown key settings action.")
    client["last_seen"] = now
    room["last_waiting_status"] = now

  @staticmethod
  def begin_rematch(room, endpoint, now: float) -> None:
    client = room["clients"].get(endpoint)
    if (client is None or client.get("pid") not in (1, 2)
        or room["phase"] not in ("playing", "paused", "finished")):
      raise RoomError("INVALID_PHASE", "Only an active player can request a rematch.")
    if (room["phase"] == "paused"
        and client["member_id"] != room.get("pause_owner_member_id")):
      raise RoomError("NOT_AUTHORIZED", "Only the player who paused can choose a paused menu action.")
    active = [member for member in room["clients"].values()
              if member.get("pid") in (1, 2)]
    if len(active) != 2:
      raise RoomError("INVALID_PHASE", "Both players must still be in the room.")
    client["last_seen"] = now
    room["phase"] = "team_select"
    room["pause_owner_member_id"] = None
    room["pause_key_config_active"] = False
    room["pause_key_config_ready_member_ids"] = []
    room["pause_key_config_bindings"] = {}
    room["winner"] = None
    room["winner_pid"] = None
    room["last_result"] = ""
    room["finished_at"] = None
    room["finished_snapshot_sent"] = False
    room["last_finished_status"] = None
    room["last_waiting_status"] = now
    for member in active:
      member["ready"] = False
      member["move"] = [0.0, 0.0]
      member["last_seq"] = -1
      member["ack"] = 0
      member["events"].clear()

  @staticmethod
  def select_players(room, endpoint, members, now: float) -> None:
    client = room["clients"].get(endpoint)
    if client is None:
      raise RoomError("INVALID_PHASE", "Join a room before starting a match.")
    client["last_seen"] = now
    if endpoint != room["owner"]:
      raise RoomError("NOT_AUTHORIZED", "Only the room creator can start a match.")
    if room["phase"] != "lobby":
      raise RoomError("INVALID_PHASE", "Wait for the current match to finish.")
    if (
        not isinstance(members, (list, tuple))
        or len(members) != 2
        or any(type(member_id) is not int for member_id in members)
        or members[0] == members[1]
    ):
      raise RoomError("INVALID_INPUT", "Select two different participants.")
    selected = {
        member["member_id"]: member for member in room["clients"].values()
    }
    if any(member_id not in selected for member_id in members):
      raise RoomError("INVALID_INPUT", "A selected participant is no longer in the room.")
    if (
        selected[members[0]]["room_role"] != "1P"
        or selected[members[1]]["room_role"] != "2P"
    ):
      raise RoomError("INVALID_INPUT", "Assign one participant to 1P and one to 2P.")
    room["active_members"] = list(members)
    room["phase"] = "team_select"
    room["last_waiting_status"] = now
    for member in room["clients"].values():
      member["pid"] = None
      member["move"] = [0.0, 0.0]
      member["ready"] = False
    selected[members[0]]["pid"] = 1
    selected[members[1]]["pid"] = 2

  @staticmethod
  def submit_team(room, endpoint, team, now: float):
    client = room["clients"].get(endpoint)
    if client is None:
      raise RoomError("INVALID_PHASE", "Join a room before submitting a team.")
    client["last_seen"] = now
    if room["phase"] != "team_select" or client["pid"] not in (1, 2):
      raise RoomError("INVALID_PHASE", "You are not selected for this match.")
    if not isinstance(team, (list, tuple)) or not team_is_valid(team):
      raise RoomError("INVALID_INPUT", "Select three different fixed-skill characters.")
    client["team"] = list(team)
    client["ready"] = True
    selected_members = sorted(
        (m for m in room["clients"].values() if m["pid"] in (1, 2)),
        key=lambda m: m["pid"],
    )
    all_ready = len(selected_members) == 2 and all(m["ready"] for m in selected_members)
    return client, selected_members, all_ready

  def leave_room(self, room_code: str, endpoint, now: float):
    room = self.rooms.get(room_code)
    if room is None:
      return None
    client = self.remove_member(room_code, endpoint)
    if client is None:
      return None
    if room["phase"] in ("playing", "paused") and client["pid"] in (1, 2):
      room["winner"] = "2P WIN!" if client["pid"] == 1 else "1P WIN!"
      room["winner_pid"] = 2 if client["pid"] == 1 else 1
      room["end_reason"] = "player_left"
      room["last_result"] = room["winner"]
      room["phase"] = "finished"
      room["finished_at"] = now
      room["finished_snapshot_sent"] = False
      room["last_finished_status"] = now
    elif room["phase"] == "team_select" and client["pid"] in (1, 2):
      room["phase"] = "lobby"
      room["active_members"] = []
      for remaining in room["clients"].values():
        remaining["pid"] = None
        remaining["ready"] = False
    if room["owner"] == endpoint and room["clients"]:
      room["owner"] = min(
          room["clients"],
          key=lambda member: room["clients"][member]["member_id"],
      )
    return room

  @staticmethod
  def reset_to_lobby(room) -> None:
    room["phase"] = "lobby"
    room["winner"] = None
    room["winner_pid"] = None
    room["finished_at"] = None
    room["finished_snapshot_sent"] = False
    room["last_finished_status"] = None
    room["active_members"] = []
    for client in room["clients"].values():
      client["pid"] = None
      client["move"] = [0.0, 0.0]
      client["ready"] = False

  @staticmethod
  def sync_client_roles(room) -> None:
    for client in room["clients"].values():
      if room["phase"] in ("playing", "paused", "finished"):
        client["role"] = "player" if client["pid"] in (1, 2) else "spectator"
      elif room["phase"] == "team_select":
        client["role"] = "team_select" if client["pid"] in (1, 2) else "spectator"
      else:
        client["role"] = "lobby"
