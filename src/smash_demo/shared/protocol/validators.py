"""受信／送信メッセージの共通ヘッダー・各ペイロード・型・範囲の検証ロジック。"""
import math
from typing import Any, Mapping
from smash_demo.shared.rules.characters import CARD_MODE_STATS, CHARACTER_STATS
from smash_demo.shared.rules.player import BASE_MAG
from smash_demo.shared.rules.skills import DRINKER_MAX_BOTTLES, GRIM_COOLDOWN_SMASHES, GRIM_MAIN_DURATION, POISON_HP_BONUS

from smash_demo.shared.protocol.types import (
    BALL_NONNEGATIVE_FIELDS,
    BALL_STATE_FIELDS,
    CHARACTER_IDS,
    CONTROL_TYPES,
    PLAYER_NONNEGATIVE_FIELDS,
    PLAYER_ROLES,
    PLAYER_STATE_FIELDS,
    PLAYER_TIMERS,
    PROTOCOL_MAJOR,
    ROOM_ALPHABET,
    ROOM_PHASES,
    SESSION_OPTIONAL_TYPES,
    UINT32_MAX,
    Message,
    MessageType,
    ProtocolError,
)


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


def _require_fields(
    payload: Mapping[str, Any],
    fields: set[str] | frozenset[str],
    name: str,
) -> None:
  missing = fields.difference(payload)
  if missing:
    raise ProtocolError(f"{name} missing required fields: {', '.join(sorted(missing))}")


def _validate_team(team: Any, field: str = "team") -> None:
  if (
      not isinstance(team, (list, tuple))
      or len(team) != 3
      or any(not isinstance(name, str) or name not in CHARACTER_IDS for name in team)
      or len(set(team)) != 3
  ):
    raise ProtocolError(f"{field} must contain three different known characters")


def _validate_number_array(value: Any, length: int, field: str) -> None:
  if not isinstance(value, (list, tuple)) or len(value) != length:
    raise ProtocolError(f"{field} must contain {length} numbers")
  for index, item in enumerate(value):
    _finite_number(item, f"{field}[{index}]")


def _validate_room_code(value: Any) -> None:
  if (
      not isinstance(value, str)
      or len(value) != 6
      or any(character not in ROOM_ALPHABET for character in value)
  ):
    raise ProtocolError("room_code must be a valid six-character room code")


def _validate_player_state(value: Any) -> None:
  player = _require_map(value, "player")
  _require_fields(player, PLAYER_STATE_FIELDS, "player")
  if set(player).difference(PLAYER_STATE_FIELDS | {"booom_stacks", "booom_flinch_timer", "alcohol", "drinker_bottles", "drinker_charge", "drinker_phase", "haste_smash_sealed", "miko_next", "miko_timers", "grim_active", "blood_points", "grim_sub_timer", "grim_main_timer", "grim_hp_bonus", "grim_smashes_remaining", "poison_main_timer", "poison_passive_cd", "poison_sub_timer"}):
    raise ProtocolError("player contains fields unsupported by this schema")
  if "booom_stacks" in player and (
      type(player["booom_stacks"]) is not int or not 0 <= player["booom_stacks"] <= 3
  ):
    raise ProtocolError("player.booom_stacks must be between 0 and 3")
  if "booom_flinch_timer" in player:
    _nonnegative_number(player["booom_flinch_timer"], "player.booom_flinch_timer")
  drinker_fields = {"alcohol", "drinker_bottles", "drinker_charge", "drinker_phase"}
  if {'grim_active', 'blood_points', 'grim_sub_timer'}.intersection(player):
    _require_fields(player, drinker_fields | {"booom_stacks", "booom_flinch_timer", "haste_smash_sealed", "miko_next", "miko_timers", "grim_active", "blood_points", "grim_sub_timer"}, "player")
    if type(player['grim_active']) is not bool:
      raise ProtocolError('player.grim_active must be a boolean')
    _nonnegative_number(player['blood_points'], 'player.blood_points')
    _nonnegative_number(player['grim_sub_timer'], 'player.grim_sub_timer')
    if player['grim_sub_timer'] > 4:
      raise ProtocolError('player.grim_sub_timer exceeds its duration')
  if {'grim_main_timer', 'grim_hp_bonus'}.intersection(player):
    _require_fields(player, drinker_fields | {"booom_stacks", "booom_flinch_timer", "haste_smash_sealed", "miko_next", "miko_timers", "grim_active", "blood_points", "grim_sub_timer", "grim_main_timer", "grim_hp_bonus"}, "player")
    _nonnegative_number(player['grim_main_timer'], 'player.grim_main_timer')
    _nonnegative_number(player['grim_hp_bonus'], 'player.grim_hp_bonus')
    if player['grim_main_timer'] > GRIM_MAIN_DURATION or player['grim_active'] != (player['grim_main_timer'] > 0):
      raise ProtocolError('player grim main effect state is inconsistent')
    if not player['grim_active'] and player['grim_hp_bonus'] != 0:
      raise ProtocolError('inactive player cannot have a grim HP bonus')
  if 'grim_smashes_remaining' in player:
    _require_fields(player, drinker_fields | {"booom_stacks", "booom_flinch_timer", "haste_smash_sealed", "miko_next", "miko_timers", "grim_active", "blood_points", "grim_sub_timer", "grim_main_timer", "grim_hp_bonus", "grim_smashes_remaining"}, "player")
    if type(player['grim_smashes_remaining']) is not int or not 0 <= player['grim_smashes_remaining'] <= GRIM_COOLDOWN_SMASHES:
      raise ProtocolError('player.grim_smashes_remaining must be between 0 and 2')
  poison_fields={"poison_main_timer":7,"poison_passive_cd":30,"poison_sub_timer":6}
  if poison_fields.keys() & player.keys():
    _require_fields(player, set(poison_fields)|{"grim_smashes_remaining"}, "player")
    for field,limit in poison_fields.items():
      _nonnegative_number(player[field],f"player.{field}")
      if player[field]>limit:
        raise ProtocolError(f"player.{field} exceeds its duration")
  if 'miko_next' in player or 'miko_timers' in player:
    _require_fields(player, drinker_fields | {"booom_stacks", "booom_flinch_timer", "haste_smash_sealed", "miko_next", "miko_timers"}, "player")
    if type(player['miko_next']) is not int or player['miko_next'] not in (0, 1, 2):
      raise ProtocolError('player.miko_next must be 0, 1, or 2')
    _validate_number_array(player['miko_timers'], 3, 'player.miko_timers')
    if any(timer < 0 or timer > 15 for timer in player['miko_timers']):
      raise ProtocolError('player.miko_timers must be between 0 and 15')
  if "haste_smash_sealed" in player:
    _require_fields(player, drinker_fields | {"booom_stacks", "booom_flinch_timer"}, "player")
    if type(player["haste_smash_sealed"]) is not bool:
      raise ProtocolError("player.haste_smash_sealed must be a boolean")
  if drinker_fields.intersection(player):
    _require_fields(player, drinker_fields | {"booom_stacks", "booom_flinch_timer"}, "player")
    for field in ("alcohol", "drinker_charge", "drinker_phase"):
      _nonnegative_number(player[field], f"player.{field}")
    if player["alcohol"] > 100 or player["drinker_charge"] > 8 or player["drinker_phase"] > 6.29:
      raise ProtocolError("player Drinker state out of range")
    if type(player["drinker_bottles"]) is not int or not 0 <= player["drinker_bottles"] <= DRINKER_MAX_BOTTLES:
      raise ProtocolError(f"player.drinker_bottles must be between 0 and {DRINKER_MAX_BOTTLES}")
  if type(player["player_id"]) is not int or player["player_id"] not in (1, 2):
    raise ProtocolError("player.player_id must be 1 or 2")
  if player["side"] not in ("left", "right"):
    raise ProtocolError("player.side must be left or right")
  for field in ("x", "y", "vx", "vy"):
    _finite_number(player[field], f"player.{field}")
  for field in PLAYER_NONNEGATIVE_FIELDS:
    _nonnegative_number(player[field], f"player.{field}")
  _nonnegative_number(player["corrosion_flash"], "player.corrosion_flash")
  for field in PLAYER_TIMERS:
    _nonnegative_number(player[field], f"player.{field}")
  if player["hp"] > player["max_hp"]:
    raise ProtocolError("player.hp must not exceed player.max_hp")
  if type(player["attack_growth"]) is not int or not 0 <= player["attack_growth"] <= 0xFFFF:
    raise ProtocolError("player.attack_growth must be a uint16")
  for field, length in (
      ("slots", 4),
      ("slot_cooldowns", 3),
      ("basic_uses", 2),
      ("dash_direction", 2),
  ):
    item = player[field]
    if not isinstance(item, (list, tuple)) or len(item) != length:
      raise ProtocolError(f"player.{field} must contain {length} values")
  if not all(isinstance(item, str) for item in player["slots"]):
    raise ProtocolError("player.slots must contain strings")
  if not isinstance(player["deck"], (list, tuple)) or not all(
      isinstance(item, str) for item in player["deck"]
  ):
    raise ProtocolError("player.deck must contain strings")
  if player["fixed_team"] is not None:
    _validate_team(player["fixed_team"], "player.fixed_team")
  team = player["fixed_team"]
  max_hp = (CHARACTER_STATS[team[2]].max_hp if team else CARD_MODE_STATS.max_hp) + player.get('grim_hp_bonus', 0)
  if team and team[2] == 'Poisoner' and player.get('poison_main_timer', 0) > 0:
    max_hp += POISON_HP_BONUS
  if player["max_hp"] > max_hp:
    raise ProtocolError("player.max_hp must not exceed the character's maximum HP")
  for index, val in enumerate(player["slot_cooldowns"]):
    _nonnegative_number(val, f"player.slot_cooldowns[{index}]")
  for index, val in enumerate(player["dash_direction"]):
    _finite_number(val, f"player.dash_direction[{index}]")
  for index, val in enumerate(player["basic_uses"]):
    if type(val) is not int or not 0 <= val <= 0xFF:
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
    for index, val in enumerate(slash[:3]):
      _finite_number(val, f"player.haste_slash[{index}]")
    if len(slash) == 4 and type(slash[3]) is not bool:
      raise ProtocolError("player.haste_slash[3] must be a boolean")
  if player["haste_warp_trail"] is not None:
    _validate_number_array(player["haste_warp_trail"], 5, "player.haste_warp_trail")


def _validate_ball_state(value: Any) -> None:
  ball = _require_map(value, "ball")
  _require_fields(ball, BALL_STATE_FIELDS, "ball")
  if set(ball).difference(BALL_STATE_FIELDS | {"booom_owner", "booom_stacks", "booom_blast", "poison_clouds", "poison_until"}):
    raise ProtocolError("ball contains fields unsupported by this schema")
  if "booom_owner" in ball and ball["booom_owner"] not in (None, 1, 2):
    raise ProtocolError("ball.booom_owner must be a player ID or null")
  if "booom_stacks" in ball and (
      type(ball["booom_stacks"]) is not int or not 0 <= ball["booom_stacks"] <= 3
  ):
    raise ProtocolError("ball.booom_stacks must be between 0 and 3")
  if ball.get("booom_blast") is not None:
    _validate_number_array(ball["booom_blast"], 4, "ball.booom_blast")
  if "poison_clouds" in ball or "poison_until" in ball:
    _require_fields(ball,{"booom_owner","booom_stacks","booom_blast","poison_clouds","poison_until"},"ball")
    clouds=ball["poison_clouds"]
    if not isinstance(clouds,(list,tuple)) or len(clouds)>42:
      raise ProtocolError("too many poison clouds")
    _nonnegative_number(ball["elapsed"],"ball.elapsed")
    for cloud in clouds:
      if not isinstance(cloud,(list,tuple)) or len(cloud)!=4:
        raise ProtocolError("invalid poison cloud")
      x,y,pid,expiry=cloud
      for value in (x,y,expiry):
        if type(value) not in (int,float) or not math.isfinite(value):
          raise ProtocolError("invalid poison cloud coordinate or time")
      if not (0<=x<=2047 and 0<=y<=2047 and type(pid) is int and pid in (1,2)
              and ball["elapsed"]-0.001<=expiry<=ball["elapsed"]+3.051):
        raise ProtocolError("poison cloud out of range")
    until=ball["poison_until"]
    if not isinstance(until,(list,tuple)) or len(until)!=2 or any(type(t) is not int or t<0 for t in until):
      raise ProtocolError("invalid poison timers")
  for field in ("x", "y", "vx", "vy", "curve_rate"):
    _finite_number(ball[field], f"ball.{field}")
  for field in BALL_NONNEGATIVE_FIELDS:
    _nonnegative_number(ball[field], f"ball.{field}")
  _finite_number(ball["smash_mag_bonus"], "ball.smash_mag_bonus")
  if ball["smash_mag_bonus"] < -BASE_MAG:
    raise ProtocolError("ball.smash_mag_bonus cannot represent negative MAG")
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
        not isinstance(payload["client_name"], str) or len(payload["client_name"]) > 32
    ):
      raise ProtocolError("hello.client_name must be at most 32 characters")
    if "requested_room" in payload:
      _validate_room_code(payload["requested_room"])
  elif message_type == MessageType.WELCOME:
    _require_fields(
        payload, {"session_id", "heartbeat_interval_ms", "timeout_ms"}, "welcome"
    )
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
        not isinstance(payload["name"], str) or len(payload["name"]) > 32
    ):
      raise ProtocolError(f"{message_type.name.lower()}.name must be at most 32 characters")
    if message_type == MessageType.ROOM_JOIN:
      _require_fields(payload, {"room_code"}, "room_join")
      _validate_room_code(payload["room_code"])
  elif message_type == MessageType.ROOM_STATUS:
    _require_fields(
        payload, {"room_id", "phase", "owner_member_id", "members"}, "room_status"
    )
    if not isinstance(payload["room_id"], str) or not payload["room_id"]:
      raise ProtocolError("room_status.room_id must be a non-empty string")
    if not isinstance(payload["phase"], str) or payload["phase"] not in ROOM_PHASES:
      raise ProtocolError("room_status.phase is invalid")
    _uint32(payload["owner_member_id"], "room_status.owner_member_id")
    if payload.get("pause_owner_member_id") is not None:
      _uint32(payload["pause_owner_member_id"], "room_status.pause_owner_member_id")
    if "pause_key_config_active" in payload and type(payload["pause_key_config_active"]) is not bool:
      raise ProtocolError("room_status.pause_key_config_active must be a boolean")
    if "pause_key_config_ready_member_ids" in payload:
      ready_ids = payload["pause_key_config_ready_member_ids"]
      if not isinstance(ready_ids, (list, tuple)) or len(ready_ids) > 8:
        raise ProtocolError("room_status.pause_key_config_ready_member_ids must be a list of at most 8 IDs")
      for member_id in ready_ids:
        _uint32(member_id, "room_status.pause_key_config_ready_member_ids[]")
    if "pause_key_config_bindings" in payload:
      bindings = _require_map(payload["pause_key_config_bindings"], "room_status.pause_key_config_bindings")
      if set(bindings).difference({"1", "2"}):
        raise ProtocolError("pause key settings player IDs must be 1 or 2")
      for player_id, config in bindings.items():
        item = _require_map(config, f"pause_key_config_bindings.{player_id}")
        _require_fields(item, {"keyboard_keys", "controller_buttons"}, "pause key settings")
        for name in ("keyboard_keys", "controller_buttons"):
          values = item[name]
          if (not isinstance(values, (list, tuple)) or len(values) != 4
              or any(not isinstance(value, str) or len(value) > 24 for value in values)):
            raise ProtocolError(f"pause key settings {name} must contain four short strings")
    if "self_member_id" in payload:
      _uint32(payload["self_member_id"], "room_status.self_member_id")
    members = payload["members"]
    if not isinstance(members, (list, tuple)) or len(members) > 8:
      raise ProtocolError("room_status.members must contain at most 8 members")
    member_ids = set()
    for member in members:
      item = _require_map(member, "room_status.members[]")
      _require_fields(
          item,
          {"member_id", "display_name", "role", "ready", "in_match"},
          "room_status.members[]",
      )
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
    if "self_member_id" in payload and payload["self_member_id"] not in member_ids:
      raise ProtocolError("room_status.self_member_id must identify a room member")
  elif message_type == MessageType.ROLE_ASSIGN:
    _require_fields(payload, {"member_id", "role"}, "role_assign")
    _uint32(payload["member_id"], "role_assign.member_id")
    if not isinstance(payload["role"], str) or payload["role"] not in PLAYER_ROLES:
      raise ProtocolError("role_assign.role is invalid")
  elif message_type == MessageType.SELECT_PLAYERS:
    _require_fields(payload, {"member_ids"}, "select_players")
    members = payload["member_ids"]
    if (
        not isinstance(members, (list, tuple))
        or len(members) != 2
        or any(type(m) is not int or not 0 <= m <= UINT32_MAX for m in members)
        or members[0] == members[1]
    ):
      raise ProtocolError("select_players.member_ids must be two distinct member IDs")
  elif message_type == MessageType.REMATCH:
    _require_fields(payload, set(), "rematch")
  elif message_type in (MessageType.PAUSE, MessageType.RESUME):
    _require_fields(payload, set(), message_type.name.lower())
  elif message_type == MessageType.PAUSE_KEY_CONFIG:
    _require_fields(payload, {"action"}, "pause_key_config")
    action = payload["action"]
    if action not in ("open", "ready", "update"):
      raise ProtocolError("pause_key_config.action is invalid")
    if action in ("open", "update"):
      _require_fields(payload, {"action", "keyboard_keys", "controller_buttons"}, "pause_key_config")
      for name in ("keyboard_keys", "controller_buttons"):
        values = payload[name]
        if (not isinstance(values, (list, tuple)) or len(values) != 4
            or any(not isinstance(value, str) or len(value) > 24 for value in values)):
          raise ProtocolError(f"pause_key_config.{name} must contain four short strings")
  elif message_type == MessageType.TEAM_SUBMIT:
    _require_fields(payload, {"character_ids"}, "team_submit")
    _validate_team(payload["character_ids"], "team_submit.character_ids")
  elif message_type == MessageType.TEAM_ACK:
    _require_fields(payload, {"accepted"}, "team_ack")
    if type(payload["accepted"]) is not bool:
      raise ProtocolError("team_ack.accepted must be a boolean")
    if "reason" in payload and (
        not isinstance(payload["reason"], str) or len(payload["reason"]) > 256
    ):
      raise ProtocolError("team_ack.reason must be at most 256 characters")
  elif message_type == MessageType.MATCH_START:
    _require_fields(
        payload, {"match_id", "rule_set_id", "server_tick", "players"}, "match_start"
    )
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
      _require_fields(item, {"player_id", "character_ids"}, "match_start.players[]")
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
    _require_fields(
        payload,
        {"match_id", "server_tick", "phase", "input_ack", "skill_ack", "players", "ball"},
        "snapshot",
    )
    if not isinstance(payload["match_id"], bytes) or len(payload["match_id"]) != 16:
      raise ProtocolError("snapshot.match_id must be 16 bytes")
    if "countdown_ticks" in payload:
      _uint32(payload["countdown_ticks"], "snapshot.countdown_ticks")
      if payload["countdown_ticks"] > 180:
        raise ProtocolError("countdown exceeds three seconds")
    _uint32(payload["server_tick"], "snapshot.server_tick")
    _uint32(payload["input_ack"], "snapshot.input_ack")
    _uint32(payload["skill_ack"], "snapshot.skill_ack")
    if not isinstance(payload["phase"], str) or payload["phase"] not in (
        "playing", "paused", "finished"
    ):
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
        and (type(payload["winner"]) is not int or payload["winner"] not in (1, 2))
    ):
      raise ProtocolError("snapshot.winner must be player 1, player 2, or null")
  elif message_type == MessageType.MATCH_END:
    _require_fields(payload, {"match_id", "winner", "reason", "server_tick"}, "match_end")
    if not isinstance(payload["match_id"], bytes) or len(payload["match_id"]) != 16:
      raise ProtocolError("match_end.match_id must be 16 bytes")
    if (type(payload["winner"]) is not int and payload["winner"] != "draw") or (
        type(payload["winner"]) is int and payload["winner"] not in (1, 2)
    ):
      raise ProtocolError("match_end.winner is invalid")
    if not isinstance(payload["reason"], str) or payload["reason"] not in (
        "hp_zero",
        "player_left",
    ):
      raise ProtocolError("match_end.reason is invalid")
    _uint32(payload["server_tick"], "match_end.server_tick")
  elif message_type in (MessageType.PING, MessageType.PONG):
    _require_fields(payload, {"ping_seq"}, message_type.name.lower())
    _uint32(payload["ping_seq"], f"{message_type.name.lower()}.ping_seq")
  elif message_type == MessageType.HEARTBEAT:
    if "sent_at_ms" in payload and (
        type(payload["sent_at_ms"]) is not int
        or not 0 <= payload["sent_at_ms"] <= (1 << 64) - 1
    ):
      raise ProtocolError("heartbeat.sent_at_ms must be a uint64")
  elif message_type == MessageType.LEAVE:
    if "reason" in payload and (
        not isinstance(payload["reason"], str)
        or payload["reason"] not in ("intentional", "disconnect", "user_exit")
    ):
      raise ProtocolError("leave.reason is invalid")
  elif message_type == MessageType.ERROR:
    _require_fields(payload, {"code", "retryable"}, "error")
    if not isinstance(payload["code"], str) or not payload["code"]:
      raise ProtocolError("error.code must be a non-empty string")
    if type(payload["retryable"]) is not bool:
      raise ProtocolError("error.retryable must be a boolean")
    if "message" in payload and (
        not isinstance(payload["message"], str) or len(payload["message"]) > 256
    ):
      raise ProtocolError("error.message must be at most 256 characters")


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
      not isinstance(message.request_id, bytes) or len(message.request_id) != 16
  ):
    raise ProtocolError("request_id must be 16 bytes")
  if message.type == MessageType.TEAM_ACK and (
      not isinstance(message.request_id, bytes) or len(message.request_id) != 16
  ):
    raise ProtocolError("team_ack request_id is required and must be 16 bytes")
  payload = _require_map(message.payload, "payload")
  _validate_payload(message.type, payload)
  if (
      message.type == MessageType.WELCOME
      and message.session_id is not None
      and message.session_id != payload["session_id"]
  ):
    raise ProtocolError("welcome session_id must match its header")
  if (
      message.type == MessageType.WELCOME
      and message.server_tick is not None
      and "server_tick" in payload
      and message.server_tick != payload["server_tick"]
  ):
    raise ProtocolError("welcome server_tick must match its header")
  if message.type in (
      MessageType.SNAPSHOT,
      MessageType.MATCH_START,
      MessageType.MATCH_END,
  ):
    if message.server_tick is None:
      raise ProtocolError(f"{message.type.name.lower()} requires a header server_tick")
    if message.server_tick != payload["server_tick"]:
      raise ProtocolError(f"{message.type.name.lower()} server_tick must match its header")
