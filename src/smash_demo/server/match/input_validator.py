"""クライアント入力パケットのシーケンス番号・移動量・権限を検証する InputValidator。"""
import math

from smash_demo.shared.protocol import MessageType, ProtocolError
from smash_demo.shared.rules import MOUSE_MAX_SPEED_MULTIPLIER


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
    dx = float(payload["move_x"])
    dy = float(payload["move_y"])
    if not math.isfinite(dx) or not math.isfinite(dy):
      raise ProtocolError("input movement must be finite")
    magnitude = math.hypot(dx, dy)
    if magnitude > MOUSE_MAX_SPEED_MULTIPLIER:
      dx *= MOUSE_MAX_SPEED_MULTIPLIER / magnitude
      dy *= MOUSE_MAX_SPEED_MULTIPLIER / magnitude
    if not InputValidator.sequence_is_newer(payload["input_seq"], last_seq):
      return None
    events = [
        {"n": event["event_seq"], "slot": event["slot"]}
        for event in payload.get("skill_events", ())
    ]
    return {
        "seq": payload["input_seq"],
        "move": [dx, dy],
        "events": events,
    }
