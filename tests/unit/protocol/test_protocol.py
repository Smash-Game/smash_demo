"""バージョン管理されたMessagePackワイヤーフォーマットのテスト。"""
import math
import unittest
from dataclasses import replace

import msgpack

from protocol import (
    MAX_DATAGRAM_SIZE,
    PROTOCOL_VERSION,
    Message,
    MessageType,
    ProtocolError,
    decode_message,
    encode_message,
)


SESSION_ID = bytes(range(16))
REQUEST_ID = bytes(reversed(range(16)))
MATCH_ID = b"m" * 16


def player_state(player_id):
  return {
      "player_id": player_id,
      "side": "left" if player_id == 1 else "right",
      "x": float(player_id * 100),
      "y": 250.0,
      "hp": 120.0,
      "stamina": 50.0,
      "break_timer": 0.0,
      "hit_cooldown_timer": 0.0,
      "power_timer": 0.0,
      "speed_timer": 0.0,
      "skill_cooldown": 0.0,
      "slots": ["Power", "Rainbless", "Haste", "Smash Ball"],
      "deck": [],
      "sp": 0.0,
      "sp_flash_timer": 0.0,
      "base_speed": 370.0,
      "attack_growth": 0,
      "vx": 0.0,
      "vy": 0.0,
      "fixed_team": ["Power", "Rainbless", "Haste"],
      "slot_cooldowns": [0.0, 0.0, 0.0],
      "basic_power_timer": 0.0,
      "heal_timer": 0.0,
      "giant_timer": 0.0,
      "radius": 26.0,
      "dash_timer": 0.0,
      "dash_direction": [0.0, 0.0],
      "basic_uses": [2, 2],
      "shields": [],
      "haste_mag_timer": 0.0,
      "haste_rift": None,
      "haste_slash": None,
      "haste_warp_trail": None,
      "max_hp": 120.0,
      "corrosion_flash": 0.0,
  }


def sample_snapshot():
  return Message(
      type=MessageType.SNAPSHOT,
      seq=19,
      session_id=SESSION_ID,
      server_tick=420,
      payload={
          "match_id": MATCH_ID,
          "server_tick": 420,
          "phase": "playing",
          "input_ack": 17,
          "skill_ack": 3,
          "players": [player_state(1), player_state(2)],
          "ball": {
              "x": 600.0,
              "y": 360.0,
              "vx": 290.0,
              "vy": 0.0,
              "elapsed": 1.0,
              "hit_count": 0,
              "smash_owner": None,
              "last_touch_pid": None,
              "curve_rate": 0.0,
              "spin_elapsed": 0.0,
              "speed_hit_credit": 0.0,
              "smash_mag_bonus": 0.0,
              "haste_boost": 0.0,
              "haste_distance": 0.0,
              "zone_hold_time": [0.0, 0.0],
              "damage_popups": [],
          },
          "winner": None,
      },
  )


class ProtocolTests(unittest.TestCase):
  def test_miko_character_id_and_previous_protocol_version(self):
    message = sample_snapshot()
    message.payload['players'][0]['fixed_team'] = ['Power', 'Speed', 'Shrine Maiden']
    message.payload['players'][0]['slots'] = ['Power', 'Speed', 'Shrine Maiden', 'Smash Ball']
    decoded = decode_message(encode_message(message))
    self.assertEqual(decoded.payload['players'][0]['fixed_team'][2], 'Shrine Maiden')
    with self.assertRaises(ProtocolError):
      encode_message(replace(message, protocol_version=0x0500))

  def test_haste_smash_seal_round_trip_and_type_validation(self):
    message = sample_snapshot()
    state = message.payload["players"][0]
    state.update({"booom_stacks": 0, "booom_flinch_timer": 0.0, "alcohol": 0.0,
                  "drinker_bottles": 0, "drinker_charge": 0.0, "drinker_phase": 0.0,
                  "haste_smash_sealed": True})
    decoded = decode_message(encode_message(message))
    self.assertIs(decoded.payload["players"][0]["haste_smash_sealed"], True)
    state["haste_smash_sealed"] = 1
    with self.assertRaises(ProtocolError):
      encode_message(message)

  def test_previous_protocol_major_is_rejected(self):
    message = replace(sample_snapshot(), protocol_version=0x0300)
    with self.assertRaises(ProtocolError):
      encode_message(message)

  def test_drinker_state_round_trip_and_bounds(self):
    message = sample_snapshot()
    state = message.payload["players"][0]
    state.update({"fixed_team": ["Power", "Speed", "Drinker"],
                  "slots": ["Power", "Speed", "Drinker", "Smash Ball"],
                  "booom_stacks": 0, "booom_flinch_timer": 0.0,
                  "alcohol": 75.0, "drinker_bottles": 1,
                  "drinker_charge": 3.0, "drinker_phase": 1.0})
    decoded = decode_message(encode_message(message))
    restored = decoded.payload["players"][0]
    self.assertEqual(restored["alcohol"], 75.0)
    self.assertEqual(restored["drinker_bottles"], 1)
    self.assertEqual(restored["drinker_charge"], 3.0)
    self.assertEqual(restored["drinker_phase"], 1.0)
    state["drinker_bottles"] = 4
    with self.assertRaises(ProtocolError):
      encode_message(message)

  def test_room_status_without_minor_extension_remains_decodable(self):
    message = Message(
        type=MessageType.ROOM_STATUS,
        seq=4,
        session_id=SESSION_ID,
        payload={
            "room_id": "234567",
            "phase": "lobby",
            "owner_member_id": 1,
            "members": [{
                "member_id": 1,
                "display_name": "Player 1",
                "role": "spectator",
                "ready": False,
                "in_match": False,
            }],
        },
    )
    decoded = decode_message(encode_message(message))
    self.assertNotIn("self_member_id", decoded.payload)

  def test_room_status_identifies_this_session_member(self):
    message = Message(
        type=MessageType.ROOM_STATUS,
        seq=4,
        session_id=SESSION_ID,
        payload={
            "room_id": "234567",
            "phase": "lobby",
            "owner_member_id": 1,
            "self_member_id": 2,
            "members": [
                {
                    "member_id": 1,
                    "display_name": "Player 1",
                    "role": "1p",
                    "ready": False,
                    "in_match": False,
                },
                {
                    "member_id": 2,
                    "display_name": "Player 2",
                    "role": "spectator",
                    "ready": False,
                    "in_match": False,
                },
            ],
        },
    )
    decoded = decode_message(encode_message(message))
    self.assertEqual(decoded.payload["self_member_id"], 2)

  def test_room_status_rejects_unknown_self_member(self):
    message = Message(
        type=MessageType.ROOM_STATUS,
        seq=4,
        session_id=SESSION_ID,
        payload={
            "room_id": "234567",
            "phase": "lobby",
            "owner_member_id": 1,
            "self_member_id": 3,
            "members": [{
                "member_id": 1,
                "display_name": "Player 1",
                "role": "spectator",
                "ready": False,
                "in_match": False,
            }],
        },
    )
    with self.assertRaisesRegex(ProtocolError, "self_member_id"):
      encode_message(message)

  def test_input_round_trip_preserves_version_session_and_sequence(self):
    message = Message(
        type=MessageType.INPUT,
        seq=50,
        ack=48,
        ack_bits=0b101,
        server_tick=700,
        session_id=SESSION_ID,
        payload={
            "input_seq": 21,
            "move_x": 0.6,
            "move_y": 0.8,
            "skill_events": [{"event_seq": 4, "slot": 2}],
        },
    )
    decoded = decode_message(encode_message(message))
    self.assertEqual(decoded.type, MessageType.INPUT)
    self.assertEqual(decoded.protocol_version, PROTOCOL_VERSION)
    self.assertEqual(decoded.seq, 50)
    self.assertEqual(decoded.ack_bits, 0b101)
    self.assertEqual(decoded.session_id, SESSION_ID)
    self.assertEqual(decoded.payload["skill_events"][0]["slot"], 2)

  def test_snapshot_round_trip_matches_header_tick_and_full_state_shape(self):
    encoded = encode_message(sample_snapshot())
    self.assertLessEqual(len(encoded), MAX_DATAGRAM_SIZE)
    wire_packet = msgpack.unpackb(encoded, raw=False)
    self.assertIsInstance(wire_packet["payload"]["players"][0], list)
    decoded = decode_message(encoded)
    self.assertEqual(decoded.server_tick, 420)
    self.assertEqual(decoded.payload["players"][0]["hp"], 120)
    self.assertEqual(decoded.payload["ball"]["vx"], 290.0)

  def test_rejects_malformed_compact_snapshot_array(self):
    message = sample_snapshot()
    packet = msgpack.unpackb(encode_message(message), raw=False)
    packet["payload"]["players"][0].pop()
    with self.assertRaisesRegex(ProtocolError, "field count"):
      decode_message(msgpack.packb(packet, use_bin_type=True))

  def test_welcome_carries_assigned_session_id(self):
    message = Message(
        type=MessageType.WELCOME,
        seq=1,
        payload={
            "session_id": SESSION_ID,
            "heartbeat_interval_ms": 500,
            "timeout_ms": 5000,
        },
    )
    decoded = decode_message(encode_message(message))
    self.assertIsNone(decoded.session_id)
    self.assertEqual(decoded.payload["session_id"], SESSION_ID)

  def test_rejects_unsupported_major_and_unknown_message_type(self):
    packet = {
        "protocol_version": 0x0102,
        "type": int(MessageType.PING),
        "seq": 0,
        "payload": {"ping_seq": 0},
    }
    with self.assertRaisesRegex(ProtocolError, "major"):
      decode_message(msgpack.packb(packet, use_bin_type=True))
    packet["protocol_version"] = PROTOCOL_VERSION
    packet["type"] = 250
    with self.assertRaisesRegex(ProtocolError, "unknown"):
      decode_message(msgpack.packb(packet, use_bin_type=True))

  def test_rejects_invalid_input_and_non_finite_numbers(self):
    invalid_move = Message(
        type=MessageType.INPUT,
        seq=1,
        session_id=SESSION_ID,
        payload={"input_seq": 1, "move_x": 2.0, "move_y": 0.0},
    )
    with self.assertRaisesRegex(ProtocolError, "magnitude"):
      encode_message(invalid_move)
    non_finite = Message(
        type=MessageType.INPUT,
        seq=1,
        session_id=SESSION_ID,
        payload={"input_seq": 1, "move_x": math.nan, "move_y": 0.0},
    )
    with self.assertRaisesRegex(ProtocolError, "finite"):
      encode_message(non_finite)
    with self.assertRaisesRegex(ProtocolError, "float32"):
      encode_message(Message(
          type=MessageType.INPUT,
          seq=2,
          session_id=SESSION_ID,
          payload={"input_seq": 2, "move_x": 1, "move_y": 0.0},
      ))

  def test_rejects_duplicate_characters_and_missing_control_request_id(self):
    duplicate_team = Message(
        type=MessageType.TEAM_SUBMIT,
        seq=1,
        session_id=SESSION_ID,
        request_id=REQUEST_ID,
        payload={"character_ids": ["Power", "Power", "Haste"]},
    )
    with self.assertRaisesRegex(ProtocolError, "different known"):
      encode_message(duplicate_team)
    missing_request = Message(
        type=MessageType.ROOM_CREATE,
        seq=1,
        session_id=SESSION_ID,
        payload={"team": ["Power", "Rainbless", "Haste"]},
    )
    with self.assertRaisesRegex(ProtocolError, "request_id"):
      encode_message(missing_request)

  def test_rejects_truncated_and_oversized_packets(self):
    with self.assertRaises(ProtocolError):
      decode_message(b"\x82")
    with self.assertRaisesRegex(ProtocolError, "1200"):
      decode_message(b"\x00" * (MAX_DATAGRAM_SIZE + 1))

  def test_rejects_header_payload_tick_mismatch_and_encoded_oversize(self):
    message = sample_snapshot()
    message.payload["server_tick"] = message.server_tick + 1
    with self.assertRaisesRegex(ProtocolError, "match its header"):
      encode_message(message)
    oversized = Message(
        type=MessageType.HEARTBEAT,
        seq=0,
        session_id=SESSION_ID,
        payload={"diagnostic": "x" * MAX_DATAGRAM_SIZE},
    )
    with self.assertRaisesRegex(ProtocolError, "1200"):
      encode_message(oversized)

  def test_rejects_negative_attack_growth(self):
    message = sample_snapshot()
    message.payload["players"][0]["attack_growth"] = -1
    with self.assertRaisesRegex(ProtocolError, "attack_growth"):
      encode_message(message)


if __name__ == "__main__":
  unittest.main()
