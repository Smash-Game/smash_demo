"""MessagePack バイナリ形式へのエンコード・デコードおよび Snapshot 固定順序配列の変換処理。"""
from typing import Any, Mapping

import msgpack

from smash_demo.shared.protocol.types import (
    BALL_STATE_ORDER,
    MAX_DATAGRAM_SIZE,
    PLAYER_STATE_ORDER,
    Message,
    MessageType,
    ProtocolError,
)
from smash_demo.shared.protocol.validators import (
    _require_fields,
    _require_map,
    validate_message,
)


def _encode_wire_payload(
    message_type: MessageType, payload: Mapping[str, Any]
) -> Mapping[str, Any]:
  if message_type != MessageType.SNAPSHOT:
    return payload
  wire_payload = dict(payload)
  domain_fields = ("domain_timer", "domain_slow_timer", "domain_dot_timer")
  has_domain = any(
      "Domain" in (player.get("fixed_team") or ())
      or any(player.get(field, 0) for field in domain_fields)
      for player in payload["players"]
  ) or payload["ball"].get("domain_smash_owner") is not None
  wire_payload["players"] = [
      [player[field] for field in PLAYER_STATE_ORDER]
      + ([player["booom_stacks"]] if "booom_stacks" in player else [])
      + ([player["booom_flinch_timer"]] if "booom_flinch_timer" in player else [])
      for player in payload["players"]
  ]
  ball = payload["ball"]
  wire_payload["ball"] = [ball[field] for field in BALL_STATE_ORDER] + (
      [ball.get("booom_owner"), ball.get("booom_stacks", 0), ball.get("booom_blast")]
      if "booom_stacks" in ball else []
  )
  if has_domain:
    wire_payload["domain"] = {
        "players": [[player.get(field, 0.0) for field in domain_fields]
                    for player in payload["players"]],
        "smash_owner": ball.get("domain_smash_owner"),
    }
  return wire_payload


def _decode_wire_payload(message_type: MessageType, payload: Any) -> Any:
  if message_type != MessageType.SNAPSHOT:
    return payload
  wire_payload = _require_map(payload, "payload")
  players = wire_payload.get("players")
  ball = wire_payload.get("ball")
  if not isinstance(players, list) or not isinstance(ball, list):
    raise ProtocolError("snapshot players and ball must use compact arrays")
  if (
      any(
          not isinstance(player, list)
          or len(player) not in (
              len(PLAYER_STATE_ORDER), len(PLAYER_STATE_ORDER) + 1,
              len(PLAYER_STATE_ORDER) + 2,
          )
          for player in players
      )
      or len(ball) not in (len(BALL_STATE_ORDER), len(BALL_STATE_ORDER) + 3)
  ):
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
    decoded_payload["ball"].update(
        zip(("booom_owner", "booom_stacks", "booom_blast"),
            ball[len(BALL_STATE_ORDER):len(BALL_STATE_ORDER) + 3])
    )
  if "domain" in wire_payload:
    extension = _require_map(wire_payload["domain"], "snapshot.domain")
    _require_fields(extension, {"players", "smash_owner"}, "snapshot.domain")
    values = extension["players"]
    if (not isinstance(values, list) or len(values) != len(players)
        or any(not isinstance(item, list) or len(item) != 3 for item in values)):
      raise ProtocolError("snapshot.domain.players must contain three timers per player")
    for state, item in zip(decoded_payload["players"], values):
      state.update(zip(("domain_timer", "domain_slow_timer", "domain_dot_timer"), item))
    decoded_payload["ball"]["domain_smash_owner"] = extension["smash_owner"]
    decoded_payload.pop("domain")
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
  _require_fields(packet, {"protocol_version", "type", "seq", "payload"}, "packet")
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
