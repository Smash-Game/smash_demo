"""権威サーバーヘルパーとプロトコル状態変換のテスト。"""
import unittest

from smash_demo.server.match import InputValidator, MatchManager, make_match
from smash_demo.shared.rules import MAX_SP
from smash_demo.server.net import ConnectionManager
from smash_demo.server.snapshot import SnapshotManager, ball_state
from smash_demo.shared.protocol import Message, MessageType, ProtocolError, decode_message, encode_message


class ServerComponentTests(unittest.TestCase):
  def test_server_resolves_haste_and_smash_in_input_order(self):
    for slots, expected_smash, expected_slash in (([2, 3], None, True), ([3, 2], 1, False)):
      with self.subTest(slots=slots):
        players, ball = make_match()
        attacker = players[0]
        attacker.fixed_team = ('Power', 'Rainbless', 'Haste')
        attacker.slots = list(attacker.fixed_team) + ['Smash Ball']
        attacker.haste_rift = [attacker.x, attacker.y]
        attacker.x += 100
        attacker.sp = MAX_SP
        room = {'players': players, 'ball': ball}
        client = {'pid': 1, 'ack': 0, 'events': set()}
        events = [{'n': index + 1, 'slot': slot} for index, slot in enumerate(slots)]
        MatchManager.apply_input(room, client, {'seq': None, 'events': events})
        self.assertEqual(ball.smash_owner, expected_smash)
        self.assertEqual(attacker.haste_slash is not None, expected_slash)
        self.assertEqual(attacker.haste_rift is not None, expected_smash is not None)
        if expected_smash is not None:
          self.assertIsNone(attacker.haste_warp_trail)
          self.assertEqual(attacker.slot_cooldowns[2], 0)
        self.assertEqual(attacker.sp, MAX_SP if expected_smash is None else 0)
        self.assertEqual(client['ack'], 2)

  def test_connection_manager_reuses_handshake_and_wraps_sequences(self):
    manager = ConnectionManager()
    endpoint = ("127.0.0.1", 12345)
    session = manager.establish(endpoint, b"a" * 16, 1.0)
    self.assertIs(manager.establish(endpoint, b"a" * 16, 2.0), session)
    self.assertIsNone(manager.establish(endpoint, b"b" * 16, 2.0))
    session.last_received_seq = 0xFFFFFFFE
    self.assertTrue(manager.accept_sequence(session, 1))
    self.assertFalse(manager.accept_sequence(session, 1))
    self.assertIsNone(manager.get(endpoint, b"b" * 16))
    self.assertIs(manager.get(endpoint, session.session_id), session)

  def test_input_validator_accepts_only_new_active_player_inputs(self):
    manager = ConnectionManager()
    session = manager.establish(("127.0.0.1", 12345), b"a" * 16, 1.0)
    room = {"phase": "playing"}
    client = {"pid": 1, "last_seq": 5}
    message = Message(
        type=MessageType.INPUT,
        seq=1,
        session_id=session.session_id,
        payload={
            "input_seq": 6,
            "move_x": 0.6,
            "move_y": 0.8,
            "skill_events": [{"event_seq": 2, "slot": 1}],
        },
    )
    converted = InputValidator.validate(message, session, client, room)
    self.assertEqual(converted["seq"], 6)
    self.assertEqual(converted["events"], [{"n": 2, "slot": 1}])
    self.assertIsNone(InputValidator.validate(
        Message(
            type=MessageType.INPUT,
            seq=2,
            session_id=session.session_id,
            payload={"input_seq": 5, "move_x": 0.0, "move_y": 0.0},
        ),
        session, client, room))
    with self.assertRaisesRegex(ProtocolError, "active player"):
      InputValidator.validate(message, session, {"pid": None}, room)

  def test_snapshot_manager_serializes_real_game_state_under_datagram_limit(self):
    players, ball = make_match()
    players[0].haste_rift = (100.0, 200.0)
    players[0].haste_slash = (300.0, 320.0, 0.2, False)
    players[0].haste_smash_sealed = True
    players[0].haste_warp_trail = (1.0, 2.0, 3.0, 4.0, 0.1)
    players[0].shields = [{"amount": 12.5, "remaining": 1.0}]
    players[0].alcohol = 75.0
    players[0].drinker_bottles = 1
    players[0].drinker_charge = 3.0
    players[0].drinker_phase = 1.0
    room = {
        "players": players,
        "ball": ball,
        "match_id": b"m" * 16,
        "phase": "playing",
        "winner_pid": None,
    }
    client = {"last_seq": -1, "ack": 0}
    payload = SnapshotManager.payload(room, client, 1, ball_state)
    packet = encode_message(Message(
        type=MessageType.SNAPSHOT,
        seq=1,
        session_id=b"s" * 16,
        server_tick=1,
        payload=payload,
    ))
    self.assertLessEqual(len(packet), 1200)
    restored = decode_message(packet).payload["players"][0]
    self.assertEqual(restored["alcohol"], 75.0)
    self.assertEqual(restored["drinker_bottles"], 1)
    self.assertIs(restored["haste_smash_sealed"], True)


if __name__ == "__main__":
  unittest.main()
