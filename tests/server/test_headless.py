"""Verify that simulation and server imports work without pygame installed."""
import socket
import subprocess
import sys
import textwrap
import time
import unittest
from pathlib import Path

from protocol import Message, MessageType, decode_message, encode_message


ROOT = Path(__file__).resolve().parents[2]


class HeadlessImportTests(unittest.TestCase):
  def test_game_logic_and_server_run_without_pygame(self):
    script = textwrap.dedent("""
      import importlib.abc
      import sys

      class BlockPygame(importlib.abc.MetaPathFinder):
        def find_spec(self, fullname, path=None, target=None):
          if fullname == "pygame" or fullname.startswith("pygame."):
            raise ModuleNotFoundError("pygame blocked for headless test", name="pygame")
          return None

      sys.meta_path.insert(0, BlockPygame())
      import game_logic
      import online_net
      import server

      assert "pygame" not in sys.modules
      players, ball = server.make_match()
      assert game_logic.determine_winner(*players) is None
      players[0].hp = 0
      assert game_logic.determine_winner(*players) == 2
      players[0].hp = 1
      players[1].hp = 0
      assert game_logic.determine_winner(*players) == 1
      players[0].hp = 1
      players[1].hp = 1
      players[0].update(1 / 60, None, ball, move_override=(1, 0))
      ball.update(1 / 60, players[0], players[1])
      assert players[0].x > 200
      assert game_logic.Ball is type(ball)
    """)
    result = subprocess.run(
        [sys.executable, "-c", script],
        capture_output=True,
        text=True,
        check=False,
    )
    self.assertEqual(result.returncode, 0, result.stderr)

  def test_server_process_starts_and_handshakes_without_pygame(self):
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
    probe.close()

    script = textwrap.dedent("""
      import importlib.abc
      import runpy
      import sys

      class BlockPygame(importlib.abc.MetaPathFinder):
        def find_spec(self, fullname, path=None, target=None):
          if fullname == "pygame" or fullname.startswith("pygame."):
            raise ModuleNotFoundError("pygame blocked for headless test", name="pygame")
          return None

      sys.meta_path.insert(0, BlockPygame())
      sys.argv = ["server.py", "--host", "127.0.0.1", "--port", sys.argv[1]]
      runpy.run_module("server", run_name="__main__")
    """)
    process = subprocess.Popen(
        [sys.executable, "-c", script, str(port)],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    client = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    client.settimeout(0.1)
    endpoint = ("127.0.0.1", port)
    hello = encode_message(Message(
        type=MessageType.HELLO,
        seq=0,
        payload={"client_nonce": b"h" * 16},
    ))
    welcome = None
    deadline = time.monotonic() + 5.0
    try:
      while welcome is None and time.monotonic() < deadline:
        if process.poll() is not None:
          self.fail("headless server process exited before handshake")
        client.sendto(hello, endpoint)
        try:
          message = decode_message(client.recvfrom(4096)[0])
        except (socket.timeout, ConnectionResetError):
          continue
        if message.type == MessageType.WELCOME:
          welcome = message
      self.assertIsNotNone(welcome, "headless server did not send WELCOME")
      self.assertEqual(len(welcome.payload["session_id"]), 16)
    finally:
      client.close()
      process.terminate()
      try:
        process.wait(timeout=3.0)
      except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=3.0)


if __name__ == "__main__":
  unittest.main()
