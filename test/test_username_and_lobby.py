"""Tests for startup username validation, server display names, and lobby leave confirmation."""
import socket
import subprocess
import sys
import time
import unittest
from pathlib import Path

import main
from online_net import OnlineClient
from protocol import Message, MessageType, ProtocolError, encode_message


ROOT = Path(__file__).resolve().parent.parent
TEAM = ["Power", "Rainbless", "Haste"]


def unused_udp_port():
  probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
  probe.bind(("127.0.0.1", 0))
  port = probe.getsockname()[1]
  probe.close()
  return port


class UsernameAndLobbyTests(unittest.TestCase):
  def test_username_input_sanitization_length_and_validation(self):
    self.assertEqual(main.sanitize_username_text("Abc\n\t123"), "Abc123")
    text = main.append_username_text("", "あいうえお" * 6, max_len=24)
    self.assertEqual(len(text), 24)
    self.assertEqual(main.validate_username("   ", True), ("", "1文字以上入力してください"))
    self.assertEqual(main.validate_username("  Alice  ", False), ("Alice", ""))

  def test_lobby_leave_choices_labels(self):
    self.assertEqual(
        main.lobby_leave_choices(True),
        (("leave", "退出する"), ("cancel", "キャンセル")),
    )
    self.assertEqual(
        main.lobby_leave_choices(False),
        (("leave", "Leave"), ("cancel", "Cancel")),
    )

  def test_protocol_rejects_overlong_room_name(self):
    message = Message(
        type=MessageType.ROOM_CREATE,
        seq=1,
        session_id=b"s" * 16,
        request_id=b"r" * 16,
        payload={"team": TEAM, "name": "x" * 33},
    )
    with self.assertRaisesRegex(ProtocolError, "32 characters"):
      encode_message(message)

  def test_server_propagates_client_username_in_room_roster(self):
    port = unused_udp_port()
    process = subprocess.Popen(
        [
            sys.executable, "-u", "server.py",
            "--host", "127.0.0.1", "--port", str(port),
        ],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    first = second = None
    try:
      address = f"127.0.0.1:{port}"
      first = OnlineClient(address, TEAM, create_room=True, name="ホスト太郎")
      first.start()
      deadline = time.monotonic() + 5.0
      while time.monotonic() < deadline and not first.room_code:
        first.poll()
        time.sleep(0.01)
      self.assertTrue(first.room_code)

      second = OnlineClient(address, TEAM, room_code=first.room_code, name="GuestBob")
      second.start()
      deadline = time.monotonic() + 5.0
      while time.monotonic() < deadline and len(first.roster) < 2:
        first.poll()
        second.poll()
        time.sleep(0.01)

      self.assertEqual(
          [member["name"] for member in first.roster],
          ["ホスト太郎", "GuestBob"],
      )
    finally:
      if first is not None:
        first.close()
      if second is not None:
        second.close()
      process.terminate()
      try:
        process.wait(timeout=3.0)
      except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=3.0)


if __name__ == "__main__":
  unittest.main()
