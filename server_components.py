"""Transport-independent server session, input, and snapshot helpers."""
from collections import OrderedDict
from dataclasses import dataclass, field
import secrets

from game_logic import ONLINE_PLAYER_STATE_FIELDS
from protocol import Message, MessageType, ProtocolError


@dataclass
class ClientSession:
  endpoint: tuple
  session_id: bytes
  client_nonce: bytes
  client_id: str
  last_seen: float
  send_seq: int = 0
  last_received_seq: int | None = None
  pending_request_id: bytes | None = None
  pending_message_type: MessageType | None = None
  match_started_id: bytes | None = None
  last_encoding_error: float = 0.0
  request_cache: OrderedDict = field(default_factory=OrderedDict)


class ConnectionManager:
  def __init__(self):
    self._by_endpoint = {}
    self._by_session_id = {}

  def establish(self, endpoint, client_nonce, now):
    existing = self._by_endpoint.get(endpoint)
    if existing is not None:
      if existing.client_nonce == client_nonce:
        existing.last_seen = now
        return existing
      return None
    session = ClientSession(
        endpoint=endpoint,
        session_id=secrets.token_bytes(16),
        client_nonce=client_nonce,
        client_id=secrets.token_hex(16),
        last_seen=now,
    )
    self._by_endpoint[endpoint] = session
    self._by_session_id[session.session_id] = session
    return session

  def get(self, endpoint, session_id):
    session = self._by_session_id.get(session_id)
    if session is None or session.endpoint != endpoint:
      return None
    return session

  def for_endpoint(self, endpoint):
    return self._by_endpoint.get(endpoint)

  def touch(self, session, now):
    session.last_seen = now

  def remove(self, endpoint):
    session = self._by_endpoint.pop(endpoint, None)
    if session is not None:
      self._by_session_id.pop(session.session_id, None)
    return session

  def sessions(self):
    return tuple(self._by_endpoint.values())

  def next_seq(self, session):
    session.send_seq = (session.send_seq + 1) & 0xFFFFFFFF
    return session.send_seq

  def accept_sequence(self, session, seq):
    previous = session.last_received_seq
    if previous is not None:
      difference = (seq - previous) & 0xFFFFFFFF
      if difference == 0 or difference >= 0x80000000:
        return False
    session.last_received_seq = seq
    return True

  def cache_response(self, session, request_id, packet):
    session.request_cache[request_id] = packet
    session.request_cache.move_to_end(request_id)
    while len(session.request_cache) > 64:
      session.request_cache.popitem(last=False)

  @staticmethod
  def cached_response(session, request_id):
    return session.request_cache.get(request_id)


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


class InputValidator:
  @staticmethod
  def sequence_is_newer(sequence, previous):
    if previous < 0:
      return True
    difference = (sequence - previous) & 0xFFFFFFFF
    return 0 < difference < 0x80000000

  @staticmethod
  def validate(message, session, client, room):
    if message.type != MessageType.INPUT:
      raise ProtocolError("message is not an input")
    if message.session_id != session.session_id:
      raise ProtocolError("input session does not match connection")
    if room.get("phase") != "playing" or client.get("pid") not in (1, 2):
      raise ProtocolError("input sender is not an active player")
    payload = message.payload
    last_seq = client.get("last_seq", 0)
    if not InputValidator.sequence_is_newer(payload["input_seq"], last_seq):
      return None
    events = [
        {"n": event["event_seq"], "slot": event["slot"]}
        for event in payload.get("skill_events", ())
    ]
    return {
        "seq": payload["input_seq"],
        "move": [payload["move_x"], payload["move_y"]],
        "events": events,
    }


class MatchManager:
  @staticmethod
  def start(room, teams, make_match):
    room["players"], room["ball"] = make_match(teams)
    room["match_id"] = secrets.token_bytes(16)
    room["winner"] = None
    room["winner_pid"] = None
    room["last_result"] = ""
    room["finished_at"] = None
    room["finished_snapshot_sent"] = False
    room["last_finished_status"] = None

  @staticmethod
  def update(room, dt, determine_winner):
    players, ball = room["players"], room["ball"]
    for client in room["clients"].values():
      if client["pid"] in (1, 2):
        players[client["pid"] - 1].update(
            dt, None, ball, move_override=tuple(client["move"]))
    ball.update(dt, players[0], players[1])
    return determine_winner(players[0], players[1])


class SnapshotManager:
  PLAYER_FLOAT_FIELDS = frozenset((
      "x", "y", "hp", "stamina", "break_timer", "hit_cooldown_timer",
      "power_timer", "speed_timer", "skill_cooldown", "sp", "sp_flash_timer",
      "base_speed", "vx", "vy", "basic_power_timer", "heal_timer",
      "giant_timer", "radius", "dash_timer", "haste_mag_timer", "max_hp",
      "corrosion_flash", "booom_flinch_timer",
  ))

  @staticmethod
  def player_state(player, player_id):
    state = {field: getattr(player, field) for field in ONLINE_PLAYER_STATE_FIELDS}
    for field in SnapshotManager.PLAYER_FLOAT_FIELDS:
      state[field] = float(state[field])
    state["slot_cooldowns"] = [float(value) for value in state["slot_cooldowns"]]
    state["dash_direction"] = [float(value) for value in state["dash_direction"]]
    if state["haste_rift"] is not None:
      state["haste_rift"] = [float(value) for value in state["haste_rift"]]
    if state["haste_slash"] is not None:
      slash = state["haste_slash"]
      state["haste_slash"] = (
          [float(value) for value in slash[:3]] + list(slash[3:])
      )
    if state["haste_warp_trail"] is not None:
      state["haste_warp_trail"] = [
          float(value) for value in state["haste_warp_trail"]
      ]
    state["shields"] = [
        {
            "amount": float(shield["amount"]),
            "remaining": float(shield["remaining"]),
        }
        for shield in state["shields"]
    ]
    state["player_id"] = player_id
    state["side"] = "left" if player_id == 1 else "right"
    return state

  @staticmethod
  def payload(room, client, tick, ball_state):
    winner = room.get("winner_pid")
    ball = ball_state(room["ball"])
    for field in (
        "x", "y", "vx", "vy", "elapsed", "curve_rate", "spin_elapsed",
        "speed_hit_credit", "smash_mag_bonus", "haste_boost", "haste_distance",
    ):
      ball[field] = float(ball[field])
    ball["zone_hold_time"] = [
        float(value) for value in ball["zone_hold_time"]
    ]
    ball["damage_popups"] = [
        [float(value) for value in popup]
        for popup in ball["damage_popups"][-4:]
    ]
    if ball.get("booom_blast") is not None:
      ball["booom_blast"] = [float(value) for value in ball["booom_blast"]]
    return {
        "match_id": room["match_id"],
        "server_tick": tick,
        "phase": room["phase"],
        "input_ack": max(0, client["last_seq"]),
        "skill_ack": client["ack"],
        "players": [
            SnapshotManager.player_state(player, player_id)
            for player_id, player in enumerate(room["players"], start=1)
        ],
        "ball": ball,
        "winner": winner,
    }
