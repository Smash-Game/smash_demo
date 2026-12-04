"""Versioned, language-neutral MessagePack protocol primitives."""
from dataclasses import dataclass
from enum import IntEnum
import math
from typing import Any, Mapping

import msgpack

PROTOCOL_VERSION = 0x0200
PROTOCOL_MAJOR = PROTOCOL_VERSION >> 8
MAX_DATAGRAM_SIZE = 1200
UINT32_MAX = (1 << 32) - 1
ROOM_ALPHABET = frozenset("23456789ABCDEFGHJKLMNPQRSTUVWXYZ")
CHARACTER_IDS = frozenset(("Power", "Rainbless", "Speed", "Giant", "Haste", "Booom"))
ROOM_PHASES = frozenset(("lobby", "team_select", "playing", "finished"))
PLAYER_ROLES = frozenset(("spectator", "1p", "2p"))


class MessageType(IntEnum):
  HELLO = 1
  WELCOME = 2
  ROOM_CREATE = 3
  ROOM_JOIN = 4
  ROOM_STATUS = 5
  ROLE_ASSIGN = 6
  SELECT_PLAYERS = 7
  TEAM_SUBMIT = 8
  TEAM_ACK = 9
  MATCH_START = 10
  INPUT = 11
  SNAPSHOT = 12
  MATCH_END = 13
  PING = 14
  PONG = 15
  HEARTBEAT = 16
  LEAVE = 17
  ERROR = 18


class ProtocolError(ValueError):
  """Invalid or unsupported protocol message."""


@dataclass(frozen=True)
class Message:
  type: MessageType
  seq: int
  payload: Mapping[str, Any]
  protocol_version: int = PROTOCOL_VERSION
  session_id: bytes | None = None
  ack: int | None = None
  ack_bits: int | None = None
  server_tick: int | None = None
  request_id: bytes | None = None


CONTROL_TYPES = frozenset((
    MessageType.ROOM_CREATE,
    MessageType.ROOM_JOIN,
    MessageType.ROLE_ASSIGN,
    MessageType.SELECT_PLAYERS,
    MessageType.TEAM_SUBMIT,
    MessageType.LEAVE,
))
SESSION_OPTIONAL_TYPES = frozenset((
    MessageType.HELLO, MessageType.WELCOME, MessageType.ERROR,
))

PLAYER_STATE_FIELDS = frozenset((
    "player_id", "side", "x", "y", "hp", "stamina", "break_timer", "hit_cooldown_timer",
    "power_timer", "speed_timer", "skill_cooldown", "slots", "deck", "sp",
    "sp_flash_timer", "base_speed", "attack_growth", "vx", "vy",
    "fixed_team", "slot_cooldowns", "basic_power_timer", "heal_timer",
    "giant_timer", "radius", "dash_timer", "dash_direction", "basic_uses",
    "shields", "haste_mag_timer", "haste_rift", "haste_slash",
    "haste_warp_trail", "max_hp", "corrosion_flash",
))
PLAYER_STATE_ORDER = (
    "player_id", "side", "x", "y", "vx", "vy", "hp", "shields", "stamina",
    "break_timer", "hit_cooldown_timer", "sp", "sp_flash_timer", "fixed_team",
    "slots", "deck", "slot_cooldowns", "basic_uses", "skill_cooldown",
    "attack_growth", "base_speed", "radius", "power_timer", "speed_timer",
    "basic_power_timer", "heal_timer", "giant_timer", "haste_mag_timer",
    "dash_timer", "dash_direction", "haste_rift", "haste_slash",
    "haste_warp_trail", "max_hp", "corrosion_flash",
)
BALL_STATE_FIELDS = frozenset((
    "x", "y", "vx", "vy", "elapsed", "hit_count", "smash_owner",
    "last_touch_pid", "curve_rate", "spin_elapsed", "speed_hit_credit",
    "smash_mag_bonus", "haste_boost", "haste_distance", "zone_hold_time",
    "damage_popups",
))
BALL_STATE_ORDER = (
    "x", "y", "vx", "vy", "elapsed", "hit_count", "smash_owner",
    "last_touch_pid", "curve_rate", "spin_elapsed", "speed_hit_credit",
    "smash_mag_bonus", "haste_boost", "haste_distance", "zone_hold_time",
    "damage_popups",
)
PLAYER_NONNEGATIVE_FIELDS = frozenset((
    "hp", "stamina", "break_timer", "hit_cooldown_timer", "power_timer",
    "speed_timer", "skill_cooldown", "sp", "sp_flash_timer", "base_speed",
    "basic_power_timer", "heal_timer", "giant_timer",
    "radius", "dash_timer", "haste_mag_timer", "max_hp", "corrosion_flash",
))
PLAYER_TIMERS = frozenset((
    "break_timer", "hit_cooldown_timer", "power_timer", "speed_timer",
    "skill_cooldown", "sp_flash_timer", "basic_power_timer", "heal_timer",
    "giant_timer", "dash_timer", "haste_mag_timer",
))
BALL_NONNEGATIVE_FIELDS = frozenset((
    "elapsed", "spin_elapsed", "speed_hit_credit",
    "smash_mag_bonus", "haste_boost", "haste_distance",
))


def _uint32(value: Any, field: str) -> None:
  if type(value) is not int or not 0 <= value <= UINT32_MAX:
    raise ProtocolError(f"{field} must be an unsigned 32-bit integer")


def _finite_number(value: Any, field: str) -> None:
  if type(value) is not float:
    raise ProtocolError(f"{field} must be a float32 number")
  if not math.isfinite(value):
    raise ProtocolError(f"{field} must be a finite float32 number")
  if abs(value) > 3.402823466e38:
    raise ProtocolError(f"{field} is outside the float32 range")


def _nonnegative_number(value: Any, field: str) -> None:
  _finite_number(value, field)
  if value < 0:
    raise ProtocolError(f"{field} must be non-negative")


def _require_map(value: Any, field: str) -> Mapping[str, Any]:
  if not isinstance(value, dict) or any(not isinstance(key, str) for key in value):
    raise ProtocolError(f"{field} must be a string-keyed map")
  return value


def _require_fields(payload: Mapping[str, Any], fields: set[str] | frozenset[str],
                    name: str) -> None:
  missing = fields.difference(payload)
  if missing:
    raise ProtocolError(f"{name} missing required fields: {', '.join(sorted(missing))}")


def _validate_team(team: Any, field: str = "team") -> None:
  if (not isinstance(team, (list, tuple)) or len(team) != 3
      or any(not isinstance(name, str) or name not in CHARACTER_IDS for name in team)
      or len(set(team)) != 3):
    raise ProtocolError(f"{field} must contain three different known characters")


def _validate_player_state(value: Any) -> None:
  player = _require_map(value, "player")
  _require_fields(player, PLAYER_STATE_FIELDS, "player")
  if set(player).difference(PLAYER_STATE_FIELDS | {"booom_stacks", "booom_flinch_timer"}):
    raise ProtocolError("player contains fields unsupported by this schema")
  if "booom_stacks" in player and (type(player["booom_stacks"]) is not int or not 0 <= player["booom_stacks"] <= 3):
    raise ProtocolError("player.booom_stacks must be between 0 and 3")
  if "booom_flinch_timer" in player:
    _nonnegative_number(player["booom_flinch_timer"], "player.booom_flinch_timer")
  if type(player["player_id"]) is not int or player["player_id"] not in (1, 2):
    raise ProtocolError("player.player_id must be 1 or 2")
  if player["side"] not in ("left", "right"):
    raise ProtocolError("player.side must be left or right")
  for field in ("x", "y", "vx", "vy"):
    if field in player:
      _finite_number(player[field], f"player.{field}")
  for field in PLAYER_NONNEGATIVE_FIELDS:
    _nonnegative_number(player[field], f"player.{field}")
  _nonnegative_number(player["corrosion_flash"], "player.corrosion_flash")
  for field in PLAYER_TIMERS:
    _nonnegative_number(player[field], f"player.{field}")
  if player["hp"] > player["max_hp"] or player["max_hp"] > 120:
    raise ProtocolError("player.hp must not exceed 120")
  if (type(player["attack_growth"]) is not int
      or not 0 <= player["attack_growth"] <= 0xFFFF):
    raise ProtocolError("player.attack_growth must be a uint16")
  for field, length in (("slots", 4), ("slot_cooldowns", 3),
                        ("basic_uses", 2), ("dash_direction", 2)):
    item = player[field]
    if not isinstance(item, (list, tuple)) or len(item) != length:
      raise ProtocolError(f"player.{field} must contain {length} values")
  if not all(isinstance(item, str) for item in player["slots"]):
    raise ProtocolError("player.slots must contain strings")
  if not isinstance(player["deck"], (list, tuple)) or not all(
      isinstance(item, str) for item in player["deck"]):
    raise ProtocolError("player.deck must contain strings")
  if player["fixed_team"] is not None:
    _validate_team(player["fixed_team"], "player.fixed_team")
  for index, value in enumerate(player["slot_cooldowns"]):
    _nonnegative_number(value, f"player.slot_cooldowns[{index}]")
  for index, value in enumerate(player["dash_direction"]):
    _finite_number(value, f"player.dash_direction[{index}]")
  for index, value in enumerate(player["basic_uses"]):
    if type(value) is not int or not 0 <= value <= 0xFF:
      raise ProtocolError(f"player.basic_uses[{index}] must be a uint8")
  shields = player["shields"]
  if not isinstance(shields, (list, tuple)):
    raise ProtocolError("player.shields must be an array")
  for shield in shields:
    item = _require_map(shield, "player.shields[]")
    _require_fields(item, {"amount", "remaining"}, "player.shields[]")
    _nonnegative_number(item["amount"], "shield.amount")
    _nonnegative_number(item["remaining"], "shield.remaining")
  if player["haste_rift"] is not None:
    _validate_number_array(player["haste_rift"], 2, "player.haste_rift")
  if player["haste_slash"] is not None:
    slash = player["haste_slash"]
    if not isinstance(slash, (list, tuple)) or len(slash) not in (3, 4):
      raise ProtocolError("player.haste_slash must contain 3 or 4 values")
    for index, value in enumerate(slash[:3]):
      _finite_number(value, f"player.haste_slash[{index}]")
    if len(slash) == 4 and type(slash[3]) is not bool:
      raise ProtocolError("player.haste_slash[3] must be a boolean")
  if player["haste_warp_trail"] is not None:
    _validate_number_array(player["haste_warp_trail"], 5,
                           "player.haste_warp_trail")
  for field in ("x", "y", "vx", "vy"):
    _finite_number(player[field], f"player.{field}")


def _validate_number_array(value: Any, length: int, field: str) -> None:
  if not isinstance(value, (list, tuple)) or len(value) != length:
    raise ProtocolError(f"{field} must contain {length} numbers")
  for index, item in enumerate(value):
    _finite_number(item, f"{field}[{index}]")


def _validate_ball_state(value: Any) -> None:
  ball = _require_map(value, "ball")
  _require_fields(ball, BALL_STATE_FIELDS, "ball")
  if set(ball).difference(BALL_STATE_FIELDS | {"booom_owner", "booom_stacks", "booom_blast"}):
    raise ProtocolError("ball contains fields unsupported by this schema")
  if "booom_owner" in ball and ball["booom_owner"] not in (None, 1, 2):
    raise ProtocolError("ball.booom_owner must be a player ID or null")
  if "booom_stacks" in ball and (type(ball["booom_stacks"]) is not int or not 0 <= ball["booom_stacks"] <= 3):
    raise ProtocolError("ball.booom_stacks must be between 0 and 3")
  if ball.get("booom_blast") is not None:
    _validate_number_array(ball["booom_blast"], 4, "ball.booom_blast")
  for field in ("x", "y", "vx", "vy", "curve_rate"):
    _finite_number(ball[field], f"ball.{field}")
  for field in BALL_NONNEGATIVE_FIELDS:
    _nonnegative_number(ball[field], f"ball.{field}")
  _validate_number_array(ball["zone_hold_time"], 2, "ball.zone_hold_time")
  popups = ball["damage_popups"]
  if not isinstance(popups, (list, tuple)) or len(popups) > 4:
    raise ProtocolError("ball.damage_popups must contain at most 4 entries")
  for index, popup in enumerate(popups):
    _validate_number_array(popup, 4, f"ball.damage_popups[{index}]")
    if popup[2] < 0 or popup[3] < 0:
      raise ProtocolError("damage popup amount and age must be non-negative")
  if type(ball["hit_count"]) is not int or not 0 <= ball["hit_count"] <= UINT32_MAX:
    raise ProtocolError("ball.hit_count must be a uint32")
  for field in ("smash_owner", "last_touch_pid"):
    owner = ball[field]
    if owner is not None and (type(owner) is not int or owner not in (1, 2)):
      raise ProtocolError(f"ball.{field} must be player 1, player 2, or null")


def _validate_payload(message_type: MessageType, payload: Mapping[str, Any]) -> None:
  if message_type == MessageType.HELLO:
    _require_fields(payload, {"client_nonce"}, "hello")
    if not isinstance(payload["client_nonce"], bytes) or len(payload["client_nonce"]) != 16:
      raise ProtocolError("hello.client_nonce must be 16 bytes")
    if "client_name" in payload and (
        not isinstance(payload["client_name"], str) or len(payload["client_name"]) > 32):
      raise ProtocolError("hello.client_name must be at most 32 characters")
    if "requested_room" in payload:
      _validate_room_code(payload["requested_room"])
  elif message_type == MessageType.WELCOME:
    _require_fields(payload, {
        "session_id", "heartbeat_interval_ms", "timeout_ms",
    }, "welcome")
    if not isinstance(payload["session_id"], bytes) or len(payload["session_id"]) != 16:
      raise ProtocolError("welcome.session_id must be 16 bytes")
    for field in ("heartbeat_interval_ms", "timeout_ms"):
      if type(payload[field]) is not int or not 0 < payload[field] <= UINT32_MAX:
        raise ProtocolError(f"welcome.{field} must be a positive uint32")
    if "server_tick" in payload:
      _uint32(payload["server_tick"], "welcome.server_tick")
  elif message_type in (MessageType.ROOM_CREATE, MessageType.ROOM_JOIN):
    _require_fields(payload, {"team"}, message_type.name.lower())
    _validate_team(payload["team"])
    if "name" in payload and (
        not isinstance(payload["name"], str) or len(payload["name"]) > 32):
      raise ProtocolError(f"{message_type.name.lower()}.name must be at most 32 characters")
    if message_type == MessageType.ROOM_JOIN:
      _require_fields(payload, {"room_code"}, "room_join")
      _validate_room_code(payload["room_code"])
  elif message_type == MessageType.ROOM_STATUS:
    _require_fields(payload, {
        "room_id", "phase", "owner_member_id", "members",
    },
                    "room_status")
    if not isinstance(payload["room_id"], str) or not payload["room_id"]:
      raise ProtocolError("room_status.room_id must be a non-empty string")
    if not isinstance(payload["phase"], str) or payload["phase"] not in ROOM_PHASES:
      raise ProtocolError("room_status.phase is invalid")
    _uint32(payload["owner_member_id"], "room_status.owner_member_id")
    if "self_member_id" in payload:
      _uint32(payload["self_member_id"], "room_status.self_member_id")
    members = payload["members"]
    if not isinstance(members, (list, tuple)) or len(members) > 8:
      raise ProtocolError("room_status.members must contain at most 8 members")
    member_ids = set()
    for member in members:
      item = _require_map(member, "room_status.members[]")
      _require_fields(item, {"member_id", "display_name", "role", "ready", "in_match"},
                      "room_status.members[]")
      _uint32(item["member_id"], "member.member_id")
      if item["member_id"] in member_ids:
        raise ProtocolError("room_status member IDs must be unique")
      member_ids.add(item["member_id"])
      if not isinstance(item["display_name"], str) or len(item["display_name"]) > 32:
        raise ProtocolError("member.display_name must be at most 32 characters")
      if not isinstance(item["role"], str) or item["role"] not in PLAYER_ROLES:
        raise ProtocolError("member.role is invalid")
      if type(item["ready"]) is not bool or type(item["in_match"]) is not bool:
        raise ProtocolError("member.ready and member.in_match must be booleans")
    if payload["owner_member_id"] not in member_ids:
      raise ProtocolError("room_status.owner_member_id must identify a room member")
    if ("self_member_id" in payload
        and payload["self_member_id"] not in member_ids):
      raise ProtocolError("room_status.self_member_id must identify a room member")
  elif message_type == MessageType.ROLE_ASSIGN:
    _require_fields(payload, {"member_id", "role"}, "role_assign")
    _uint32(payload["member_id"], "role_assign.member_id")
    if not isinstance(payload["role"], str) or payload["role"] not in PLAYER_ROLES:
      raise ProtocolError("role_assign.role is invalid")
  elif message_type == MessageType.SELECT_PLAYERS:
    _require_fields(payload, {"member_ids"}, "select_players")
    members = payload["member_ids"]
    if (not isinstance(members, (list, tuple)) or len(members) != 2
        or any(type(member) is not int or not 0 <= member <= UINT32_MAX for member in members)
        or members[0] == members[1]):
      raise ProtocolError("select_players.member_ids must be two distinct member IDs")
  elif message_type == MessageType.TEAM_SUBMIT:
    _require_fields(payload, {"character_ids"}, "team_submit")
    _validate_team(payload["character_ids"], "team_submit.character_ids")
  elif message_type == MessageType.TEAM_ACK:
    _require_fields(payload, {"accepted"}, "team_ack")
    if type(payload["accepted"]) is not bool:
      raise ProtocolError("team_ack.accepted must be a boolean")
    if "reason" in payload and (
        not isinstance(payload["reason"], str) or len(payload["reason"]) > 256):
      raise ProtocolError("team_ack.reason must be at most 256 characters")
  elif message_type == MessageType.MATCH_START:
    _require_fields(payload, {"match_id", "rule_set_id", "server_tick", "players"},
                    "match_start")
    if not isinstance(payload["match_id"], bytes) or len(payload["match_id"]) != 16:
      raise ProtocolError("match_start.match_id must be 16 bytes")
    if not isinstance(payload["rule_set_id"], str) or not payload["rule_set_id"]:
      raise ProtocolError("match_start.rule_set_id must be a non-empty string")
    _uint32(payload["server_tick"], "match_start.server_tick")
    if not isinstance(payload["players"], (list, tuple)) or len(payload["players"]) != 2:
      raise ProtocolError("match_start.players must contain two players")
    player_ids = set()
    for player in payload["players"]:
      item = _require_map(player, "match_start.players[]")
      _require_fields(item, {"player_id", "character_ids"},
                      "match_start.players[]")
      if type(item["player_id"]) is not int or item["player_id"] not in (1, 2):
        raise ProtocolError("match_start player_id must be 1 or 2")
      if item["player_id"] in player_ids:
        raise ProtocolError("match_start player IDs must be unique")
      player_ids.add(item["player_id"])
      _validate_team(item["character_ids"], "match_start.character_ids")
  elif message_type == MessageType.INPUT:
    _require_fields(payload, {"input_seq", "move_x", "move_y"}, "input")
    _uint32(payload["input_seq"], "input.input_seq")
    _finite_number(payload["move_x"], "input.move_x")
    _finite_number(payload["move_y"], "input.move_y")
    if math.hypot(payload["move_x"], payload["move_y"]) > 1.0001:
      raise ProtocolError("input movement magnitude must not exceed 1")
    events = payload.get("skill_events", [])
    if not isinstance(events, (list, tuple)) or len(events) > 8:
      raise ProtocolError("input.skill_events must contain at most 8 events")
    for event in events:
      item = _require_map(event, "input.skill_events[]")
      _require_fields(item, {"event_seq", "slot"}, "input.skill_events[]")
      _uint32(item["event_seq"], "skill_event.event_seq")
      if type(item["slot"]) is not int or item["slot"] not in range(4):
        raise ProtocolError("skill_event.slot must be between 0 and 3")
  elif message_type == MessageType.SNAPSHOT:
    _require_fields(payload, {
        "match_id", "server_tick", "phase", "input_ack", "skill_ack",
        "players", "ball",
    }, "snapshot")
    if not isinstance(payload["match_id"], bytes) or len(payload["match_id"]) != 16:
      raise ProtocolError("snapshot.match_id must be 16 bytes")
    _uint32(payload["server_tick"], "snapshot.server_tick")
    _uint32(payload["input_ack"], "snapshot.input_ack")
    _uint32(payload["skill_ack"], "snapshot.skill_ack")
    if not isinstance(payload["phase"], str) or payload["phase"] not in ("playing", "finished"):
      raise ProtocolError("snapshot.phase is invalid")
    players = payload["players"]
    if not isinstance(players, (list, tuple)) or len(players) != 2:
      raise ProtocolError("snapshot.players must contain two players")
    player_ids = set()
    for player in players:
      _validate_player_state(player)
      if player["player_id"] in player_ids:
        raise ProtocolError("snapshot player IDs must be unique")
      player_ids.add(player["player_id"])
    _validate_ball_state(payload["ball"])
    if "winner" in payload and (
        payload["winner"] is not None
        and (type(payload["winner"]) is not int or payload["winner"] not in (1, 2))):
      raise ProtocolError("snapshot.winner must be player 1, player 2, or null")
  elif message_type == MessageType.MATCH_END:
    _require_fields(payload, {"match_id", "winner", "reason", "server_tick"},
                    "match_end")
    if not isinstance(payload["match_id"], bytes) or len(payload["match_id"]) != 16:
      raise ProtocolError("match_end.match_id must be 16 bytes")
    if (type(payload["winner"]) is not int and payload["winner"] != "draw") or (
        type(payload["winner"]) is int and payload["winner"] not in (1, 2)):
      raise ProtocolError("match_end.winner is invalid")
    if not isinstance(payload["reason"], str) or payload["reason"] not in (
        "hp_zero", "player_left"):
      raise ProtocolError("match_end.reason is invalid")
    _uint32(payload["server_tick"], "match_end.server_tick")
  elif message_type in (MessageType.PING, MessageType.PONG):
    _require_fields(payload, {"ping_seq"}, message_type.name.lower())
    _uint32(payload["ping_seq"], f"{message_type.name.lower()}.ping_seq")
  elif message_type == MessageType.HEARTBEAT:
    if "sent_at_ms" in payload and (
        type(payload["sent_at_ms"]) is not int
        or not 0 <= payload["sent_at_ms"] <= (1 << 64) - 1):
      raise ProtocolError("heartbeat.sent_at_ms must be a uint64")
  elif message_type == MessageType.LEAVE:
    if "reason" in payload and (not isinstance(payload["reason"], str)
        or payload["reason"] not in (
            "intentional", "disconnect", "user_exit")):
      raise ProtocolError("leave.reason is invalid")
  elif message_type == MessageType.ERROR:
    _require_fields(payload, {"code", "retryable"}, "error")
    if not isinstance(payload["code"], str) or not payload["code"]:
      raise ProtocolError("error.code must be a non-empty string")
    if type(payload["retryable"]) is not bool:
      raise ProtocolError("error.retryable must be a boolean")
    if "message" in payload and (
        not isinstance(payload["message"], str) or len(payload["message"]) > 256):
      raise ProtocolError("error.message must be at most 256 characters")


def _validate_room_code(value: Any) -> None:
  if (not isinstance(value, str) or len(value) != 6
      or any(character not in ROOM_ALPHABET for character in value)):
    raise ProtocolError("room_code must be a valid six-character room code")


def validate_message(message: Message) -> None:
  if not isinstance(message, Message):
    raise ProtocolError("message must be a Message instance")
  if type(message.protocol_version) is not int or not 0 <= message.protocol_version <= 0xFFFF:
    raise ProtocolError("protocol_version must be an unsigned 16-bit integer")
  if message.protocol_version >> 8 != PROTOCOL_MAJOR:
    raise ProtocolError("unsupported protocol major version")
  if not isinstance(message.type, MessageType):
    raise ProtocolError("type must be a supported MessageType")
  _uint32(message.seq, "seq")
  if message.ack is not None:
    _uint32(message.ack, "ack")
  if message.ack_bits is not None:
    _uint32(message.ack_bits, "ack_bits")
    if message.ack is None:
      raise ProtocolError("ack_bits requires ack")
  if message.server_tick is not None:
    _uint32(message.server_tick, "server_tick")
  if message.session_id is None:
    if message.type not in SESSION_OPTIONAL_TYPES:
      raise ProtocolError("session_id is required for this message")
  elif not isinstance(message.session_id, bytes) or len(message.session_id) != 16:
    raise ProtocolError("session_id must be 16 bytes")
  if message.type in CONTROL_TYPES:
    if not isinstance(message.request_id, bytes) or len(message.request_id) != 16:
      raise ProtocolError("request_id is required and must be 16 bytes")
  elif message.request_id is not None and (
      not isinstance(message.request_id, bytes) or len(message.request_id) != 16):
    raise ProtocolError("request_id must be 16 bytes")
  if message.type == MessageType.TEAM_ACK and (
      not isinstance(message.request_id, bytes) or len(message.request_id) != 16):
    raise ProtocolError("team_ack request_id is required and must be 16 bytes")
  payload = _require_map(message.payload, "payload")
  _validate_payload(message.type, payload)
  if (message.type == MessageType.WELCOME and message.session_id is not None
      and message.session_id != payload["session_id"]):
    raise ProtocolError("welcome session_id must match its header")
  if (message.type == MessageType.WELCOME and message.server_tick is not None
      and "server_tick" in payload
      and message.server_tick != payload["server_tick"]):
    raise ProtocolError("welcome server_tick must match its header")
  if message.type in (MessageType.SNAPSHOT, MessageType.MATCH_START,
                      MessageType.MATCH_END):
    if message.server_tick is None:
      raise ProtocolError(f"{message.type.name.lower()} requires a header server_tick")
    if message.server_tick != payload["server_tick"]:
      raise ProtocolError(f"{message.type.name.lower()} server_tick must match its header")


def _encode_wire_payload(message_type: MessageType,
                         payload: Mapping[str, Any]) -> Mapping[str, Any]:
  if message_type != MessageType.SNAPSHOT:
    return payload
  wire_payload = dict(payload)
  wire_payload["players"] = [
      [player[field] for field in PLAYER_STATE_ORDER] + ([player["booom_stacks"]] if "booom_stacks" in player else []) + ([player["booom_flinch_timer"]] if "booom_flinch_timer" in player else [])
      for player in payload["players"]
  ]
  wire_payload["ball"] = [
      payload["ball"][field] for field in BALL_STATE_ORDER
  ] + ([payload["ball"].get(field) for field in ("booom_owner", "booom_stacks", "booom_blast")] if "booom_stacks" in payload["ball"] else [])
  return wire_payload


def _decode_wire_payload(message_type: MessageType, payload: Any) -> Any:
  if message_type != MessageType.SNAPSHOT:
    return payload
  wire_payload = _require_map(payload, "payload")
  players = wire_payload.get("players")
  ball = wire_payload.get("ball")
  if not isinstance(players, list) or not isinstance(ball, list):
    raise ProtocolError("snapshot players and ball must use compact arrays")
  if (any(not isinstance(player, list) or len(player) not in (len(PLAYER_STATE_ORDER), len(PLAYER_STATE_ORDER) + 1, len(PLAYER_STATE_ORDER) + 2)
          for player in players)
      or len(ball) not in (len(BALL_STATE_ORDER), len(BALL_STATE_ORDER) + 3)):
    raise ProtocolError("snapshot state array has an invalid field count")
  decoded_payload = dict(wire_payload)
  decoded_payload["players"] = [
      dict(zip(PLAYER_STATE_ORDER, player)) for player in players
  ]
  decoded_payload["ball"] = dict(zip(BALL_STATE_ORDER, ball))
  for state, wire in zip(decoded_payload["players"], players):
    if len(wire) > len(PLAYER_STATE_ORDER):
      state["booom_stacks"] = wire[len(PLAYER_STATE_ORDER)]
    if len(wire) > len(PLAYER_STATE_ORDER) + 1:
      state["booom_flinch_timer"] = wire[len(PLAYER_STATE_ORDER) + 1]
  if len(ball) > len(BALL_STATE_ORDER):
    decoded_payload["ball"].update(zip(("booom_owner", "booom_stacks", "booom_blast"), ball[-3:]))
  return decoded_payload


def encode_message(message: Message) -> bytes:
  validate_message(message)
  packet = {
      "protocol_version": message.protocol_version,
      "type": int(message.type),
      "seq": message.seq,
      "payload": _encode_wire_payload(message.type, message.payload),
  }
  for name in ("session_id", "ack", "ack_bits", "server_tick", "request_id"):
    value = getattr(message, name)
    if value is not None:
      packet[name] = value
  try:
    encoded = msgpack.packb(packet, use_bin_type=True, use_single_float=True)
  except (TypeError, ValueError, OverflowError) as exc:
    raise ProtocolError(f"message cannot be serialized: {exc}") from exc
  if len(encoded) > MAX_DATAGRAM_SIZE:
    raise ProtocolError(f"encoded packet exceeds {MAX_DATAGRAM_SIZE} bytes")
  return encoded


def decode_message(data: bytes) -> Message:
  if not isinstance(data, bytes) or not data:
    raise ProtocolError("packet must be non-empty bytes")
  if len(data) > MAX_DATAGRAM_SIZE:
    raise ProtocolError(f"packet exceeds {MAX_DATAGRAM_SIZE} bytes")
  try:
    packet = msgpack.unpackb(
        data,
        raw=False,
        strict_map_key=True,
        max_str_len=MAX_DATAGRAM_SIZE,
        max_bin_len=MAX_DATAGRAM_SIZE,
        max_array_len=MAX_DATAGRAM_SIZE,
        max_map_len=MAX_DATAGRAM_SIZE,
        max_ext_len=0,
    )
  except (msgpack.UnpackException, ValueError, TypeError, OverflowError) as exc:
    raise ProtocolError(f"invalid MessagePack packet: {exc}") from exc
  packet = _require_map(packet, "packet")
  _require_fields(packet, {"protocol_version", "type", "seq", "payload"},
                  "packet")
  try:
    if type(packet["type"]) is not int:
      raise ProtocolError("type must be an unsigned integer")
    message_type = MessageType(packet["type"])
  except ProtocolError:
    raise
  except (ValueError, TypeError) as exc:
    raise ProtocolError("type is unknown") from exc
  payload = _decode_wire_payload(message_type, packet["payload"])
  message = Message(
      type=message_type,
      seq=packet["seq"],
      payload=payload,
      protocol_version=packet["protocol_version"],
      session_id=packet.get("session_id"),
      ack=packet.get("ack"),
      ack_bits=packet.get("ack_bits"),
      server_tick=packet.get("server_tick"),
      request_id=packet.get("request_id"),
  )
  validate_message(message)
  return message
