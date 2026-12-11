"""起動時ユーザー名検証・サーバー表示名・ロビー離脱確認のテスト。"""
import socket
import subprocess
import sys
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

import main
import pygame
from online_net import OnlineClient
from protocol import Message, MessageType, ProtocolError, encode_message
from smash_demo.client.app.scenes.keyboard import handle_keydown
from smash_demo.client.app.scenes.controller import handle_controller_inputs
from smash_demo.client.app.state import ClientAppState
from smash_demo.client.input.controller import ControllerManager
from smash_demo.server.room.room_manager import RoomManager


ROOT = Path(__file__).resolve().parents[2]
TEAM = ["Power", "Rainbless", "Haste"]


def unused_udp_port():
  probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
  probe.bind(("127.0.0.1", 0))
  port = probe.getsockname()[1]
  probe.close()
  return port


class UsernameAndLobbyTests(unittest.TestCase):
  def test_enter_accepts_default_or_entered_name(self):
    controllers = ControllerManager()
    for value, expected in (("", "Player"), ("  ", "Player"), (" Alice ", "Alice")):
      with self.subTest(value=value):
        state = ClientAppState(player_name=value)
        handle_keydown(state, SimpleNamespace(key=pygame.K_RETURN), pygame, None, controllers, True)
        self.assertEqual((state.state, state.player_name), ("title", expected))
    state = ClientAppState(ime_text="変換中")
    handle_keydown(state, SimpleNamespace(key=pygame.K_RETURN), pygame, None, controllers, True)
    self.assertEqual(state.state, "username")

  def test_controller_confirm_accepts_name_without_interrupting_ime(self):
    controllers = ControllerManager()
    controllers.assign(42)
    data = {'stick': (0, 0), 'vertical_edge': 0, 'vertical_repeated': False,
            'horizontal_edge': 0, 'confirm_edge': True, 'options_edge': False,
            'skill_edges': [False] * 4}
    for value, expected in (("", "Player"), (" Alice ", "Alice")):
      state = ClientAppState(player_name=value)
      handle_controller_inputs(state, {42: data}, [], controllers, None, pygame, True)
      self.assertEqual((state.state, state.player_name), ("title", expected))
    state = ClientAppState(ime_text="変換中")
    handle_controller_inputs(state, {42: data}, [], controllers, None, pygame, True)
    self.assertEqual(state.state, "username")

  def test_room_default_names_are_distinct_and_stable(self):
    manager = RoomManager()
    code, room, _, _ = manager.create_or_join(create=True, endpoint=('host', 1),
        client_id='1', team=TEAM, name='Player', room_code=None, now=0)
    for index, name in enumerate(('Player 2', 'Player', 'Player'), start=2):
      manager.create_or_join(create=False, endpoint=('guest', index), client_id=str(index),
          team=TEAM, name=name, room_code=code, now=0)
    self.assertEqual([member['display_name'] for member in manager.roster(room)],
                     ['Player', 'Player 2', 'Player 3', 'Player 4'])
    manager.remove_member(code, ('guest', 2))
    self.assertEqual([member['display_name'] for member in manager.roster(room)],
                     ['Player', 'Player 3', 'Player 4'])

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
    first = second = third = fourth = None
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

      third = OnlineClient(address, TEAM, room_code=first.room_code, name="Player")
      fourth = OnlineClient(address, TEAM, room_code=first.room_code, name="Player")
      third.start()
      deadline = time.monotonic() + 5.0
      while time.monotonic() < deadline and len(first.roster) < 3:
        first.poll()
        third.poll()
        time.sleep(0.01)
      self.assertEqual(len(first.roster), 3)
      fourth.start()
      deadline = time.monotonic() + 5.0
      while time.monotonic() < deadline and (len(first.roster) < 4 or len(fourth.roster) < 4):
        first.poll()
        third.poll()
        fourth.poll()
        time.sleep(0.01)
      expected_names = ["ホスト太郎", "GuestBob", "Player", "Player 2"]
      self.assertEqual([member["name"] for member in first.roster], expected_names)
      self.assertEqual([member["name"] for member in fourth.roster], expected_names)
    finally:
      if first is not None:
        first.close()
      if second is not None:
        second.close()
      if third is not None:
        third.close()
      if fourth is not None:
        fourth.close()
      process.terminate()
      try:
        process.wait(timeout=3.0)
      except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=3.0)


if __name__ == "__main__":
  unittest.main()
