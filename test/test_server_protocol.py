"""Loopback integration tests for the MessagePack authoritative server path."""
import json
import socket
import subprocess
import sys
import time
import unittest
from pathlib import Path

from protocol import Message, MessageType, decode_message, encode_message


ROOT = Path(__file__).resolve().parent
TEAM = ["Power", "Rainbless", "Haste"]


class ProtocolClient:
  def __init__(self, server, nonce):
    self.server = server
    self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    self.sock.settimeout(0.1)
    self.pending = []
    self.session_id = None
    hello = Message(
        type=MessageType.HELLO,
        seq=0,
        payload={"client_nonce": nonce},
    )
    deadline = time.monotonic() + 5.0
    while self.session_id is None and time.monotonic() < deadline:
      self.sock.sendto(encode_message(hello), self.server)
      try:
        message = decode_message(self.sock.recvfrom(4096)[0])
      except (socket.timeout, ConnectionResetError):
        continue
      if message.type == MessageType.WELCOME:
        self.session_id = message.payload["session_id"]
    if self.session_id is None:
      self.sock.close()
      raise AssertionError("server did not complete the protocol handshake")
    self.seq = 1

  def send(self, message_type, payload, request_id=None):
    message = Message(
        type=message_type,
        seq=self.seq,
        session_id=self.session_id,
        request_id=request_id,
        payload=payload,
    )
    self.seq = (self.seq + 1) & 0xFFFFFFFF
    self.sock.sendto(encode_message(message), self.server)

  def receive(self, message_type, timeout=3.0):
    for index, message in enumerate(self.pending):
      if message.type == message_type:
        return self.pending.pop(index)
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
      try:
        message = decode_message(self.sock.recvfrom(4096)[0])
      except (socket.timeout, ConnectionResetError):
        continue
      if message.type == message_type:
        return message
      self.pending.append(message)
    raise AssertionError(f"server did not send {message_type.name}")

  def close(self):
    self.sock.close()


class ServerProtocolIntegrationTests(unittest.TestCase):
  def test_room_setup_match_start_and_authoritative_snapshot(self):
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
    probe.close()

    process = subprocess.Popen(
        [
            sys.executable, "-u", "server.py",
            "--host", "127.0.0.1", "--port", str(port),
        ],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    first = second = legacy = None
    try:
      endpoint = ("127.0.0.1", port)
      first = ProtocolClient(endpoint, b"a" * 16)
      first.send(MessageType.PING, {"ping_seq": 10})
      self.assertEqual(
          first.receive(MessageType.PONG).payload["ping_seq"], 10)
      first.sock.sendto(b"\x82", endpoint)
      first.send(MessageType.PING, {"ping_seq": 11})
      self.assertEqual(
          first.receive(MessageType.PONG).payload["ping_seq"], 11)
      first.send(
          MessageType.INPUT,
          {"input_seq": 1, "move_x": 0.0, "move_y": 0.0},
      )
      self.assertEqual(
          first.receive(MessageType.ERROR).payload["code"], "INVALID_PHASE")
      first.send(
          MessageType.ROOM_CREATE,
          {"team": TEAM},
          request_id=b"c" * 16,
      )
      status = first.receive(MessageType.ROOM_STATUS)
      room_code = status.payload["room_id"]
      self.assertEqual(len(room_code), 6)
      self.assertEqual(status.payload["self_member_id"], 1)
      first.send(
          MessageType.ROOM_CREATE,
          {"team": TEAM},
          request_id=b"c" * 16,
      )
      self.assertEqual(
          first.receive(MessageType.ROOM_STATUS).payload["room_id"], room_code)

      second = ProtocolClient(endpoint, b"b" * 16)
      second.send(
          MessageType.ROOM_JOIN,
          {"room_code": room_code, "team": TEAM},
          request_id=b"j" * 16,
      )
      second_status = second.receive(MessageType.ROOM_STATUS)
      self.assertEqual(second_status.payload["self_member_id"], 2)

      first.send(
          MessageType.ROLE_ASSIGN,
          {"member_id": 1, "role": "1p"},
          request_id=b"1" * 16,
      )
      first.receive(MessageType.ROOM_STATUS)
      first.send(
          MessageType.ROLE_ASSIGN,
          {"member_id": 2, "role": "2p"},
          request_id=b"2" * 16,
      )
      first.receive(MessageType.ROOM_STATUS)
      first.send(
          MessageType.SELECT_PLAYERS,
          {"member_ids": [1, 2]},
          request_id=b"s" * 16,
      )
      first.receive(MessageType.ROOM_STATUS)

      first.send(
          MessageType.TEAM_SUBMIT,
          {"character_ids": TEAM},
          request_id=b"t" * 16,
      )
      self.assertTrue(first.receive(MessageType.TEAM_ACK).payload["accepted"])
      second.send(
          MessageType.TEAM_SUBMIT,
          {"character_ids": TEAM},
          request_id=b"u" * 16,
      )
      self.assertTrue(second.receive(MessageType.TEAM_ACK).payload["accepted"])
      first.receive(MessageType.MATCH_START)
      second.receive(MessageType.MATCH_START)

      first.send(
          MessageType.INPUT,
          {"input_seq": 1, "move_x": 1.0, "move_y": 0.0},
      )
      deadline = time.monotonic() + 3.0
      snapshot = None
      while time.monotonic() < deadline:
        snapshot = first.receive(
            MessageType.SNAPSHOT,
            timeout=max(0.01, deadline - time.monotonic()),
        )
        if snapshot.payload["input_ack"] == 1:
          break
      self.assertEqual(snapshot.payload["phase"], "playing")
      self.assertEqual(snapshot.payload["input_ack"], 1)
      self.assertEqual(len(snapshot.payload["players"]), 2)

      first.send(
          MessageType.LEAVE,
          {"reason": "intentional"},
          request_id=b"l" * 16,
      )
      match_end = second.receive(MessageType.MATCH_END)
      self.assertEqual(match_end.payload["winner"], 2)
      self.assertEqual(match_end.payload["reason"], "player_left")

      legacy = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
      legacy.settimeout(3.0)
      legacy.sendto(json.dumps({
          "type": "create_room",
          "id": "legacy-client",
          "team": TEAM,
      }).encode("utf-8"), endpoint)
      legacy_status = json.loads(legacy.recvfrom(4096)[0].decode("utf-8"))
      self.assertEqual(legacy_status["type"], "status")
      self.assertEqual(legacy_status["phase"], "lobby")
    finally:
      if first is not None:
        first.close()
      if second is not None:
        second.close()
      if legacy is not None:
        legacy.close()
      process.terminate()
      try:
        process.wait(timeout=3.0)
      except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=3.0)

  def test_server_handles_four_rooms_and_eight_live_clients(self):
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
    probe.close()

    process = subprocess.Popen(
        [
            sys.executable, "-u", "server.py",
            "--host", "127.0.0.1", "--port", str(port),
        ],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    clients = []
    try:
      endpoint = ("127.0.0.1", port)
      for room_index in range(4):
        owner = ProtocolClient(
            endpoint, bytes((room_index * 2 + 1,)) * 16)
        clients.append(owner)
        owner.send(
            MessageType.ROOM_CREATE,
            {"team": TEAM},
            request_id=bytes((0xA0 + room_index,)) * 16,
        )
        room_code = owner.receive(MessageType.ROOM_STATUS).payload["room_id"]

        guest = ProtocolClient(
            endpoint, bytes((room_index * 2 + 2,)) * 16)
        clients.append(guest)
        guest.send(
            MessageType.ROOM_JOIN,
            {"room_code": room_code, "team": TEAM},
            request_id=bytes((0xB0 + room_index,)) * 16,
        )
        self.assertEqual(
            guest.receive(MessageType.ROOM_STATUS).payload["room_id"],
            room_code,
        )

      for ping_seq, client in enumerate(clients, start=1):
        client.send(MessageType.PING, {"ping_seq": ping_seq})
      for ping_seq, client in enumerate(clients, start=1):
        self.assertEqual(
            client.receive(MessageType.PONG).payload["ping_seq"], ping_seq)
    finally:
      for client in clients:
        client.close()
      process.terminate()
      try:
        process.wait(timeout=3.0)
      except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=3.0)


if __name__ == "__main__":
  unittest.main()
