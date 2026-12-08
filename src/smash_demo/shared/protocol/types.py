"""プロトコル定数・メッセージ種別（MessageType）・共通ヘッダー型（Message）・Wire配列順序の定義。"""
from dataclasses import dataclass
from enum import IntEnum
from typing import Any, Mapping

from smash_demo.shared.rules.characters import CHARACTERS

PROTOCOL_VERSION = 0x0201
PROTOCOL_MAJOR = PROTOCOL_VERSION >> 8
MAX_DATAGRAM_SIZE = 1200
UINT32_MAX = (1 << 32) - 1
ROOM_ALPHABET = frozenset("23456789ABCDEFGHJKLMNPQRSTUVWXYZ")
CHARACTER_IDS = frozenset(CHARACTERS)
ROOM_PHASES = frozenset(("lobby", "team_select", "playing", "paused", "finished"))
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
  REMATCH = 19
  PAUSE = 20
  RESUME = 21
  PAUSE_KEY_CONFIG = 22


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
    MessageType.REMATCH,
    MessageType.PAUSE,
    MessageType.RESUME,
    MessageType.PAUSE_KEY_CONFIG,
    MessageType.TEAM_SUBMIT,
    MessageType.LEAVE,
))
SESSION_OPTIONAL_TYPES = frozenset((
    MessageType.HELLO,
    MessageType.WELCOME,
    MessageType.ERROR,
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
