"""MessagePackオンラインクライアントのループバックテスト。"""
import socket
import subprocess
import sys
import time
import unittest
from pathlib import Path

from online_net import OnlineClient
from smash_demo.shared.rules.characters import ENABLE_EXPERIMENTAL_DOMAIN


ROOT = Path(__file__).resolve().parents[2]
TEAM = ["Power", "Rainbless", "Haste"]


def unused_udp_port():
  probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
  probe.bind(("127.0.0.1", 0))
  port = probe.getsockname()[1]
  probe.close()
  return port


class OnlineClientIntegrationTests(unittest.TestCase):
  def test_client_completes_room_match_and_snapshot_flow(self):
    self._exercise_room(TEAM)

  @unittest.skipUnless(ENABLE_EXPERIMENTAL_DOMAIN, 'Domain experiment is disabled')
  def test_domain_activates_and_reaches_opponent_snapshot(self):
    self._exercise_room(['Power', 'Speed', 'Domain'])

  def _exercise_room(self, first_team):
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

    def pump_until(clients, condition, timeout=5.0):
      deadline = time.monotonic() + timeout
      while time.monotonic() < deadline:
        for client in clients:
          client.poll()
          client.send_input((0.0, 0.0), [], 1 / 60)
        if condition():
          return
        time.sleep(0.005)
      raise AssertionError("online clients did not reach the expected state")

    try:
      address = f"127.0.0.1:{port}"
      first = OnlineClient(address, first_team, create_room=True)
      first.start()
      pump_until([first], lambda: first.member_id is not None)
      self.assertTrue(first.is_owner)
      self.assertEqual(first.pid, None)

      second = OnlineClient(address, TEAM, room_code=first.room_code)
      second.start()
      pump_until([first, second], lambda: second.member_id is not None)
      self.assertFalse(second.is_owner)
      self.assertEqual(second.member_id, 2)

      first.set_member_role(first.member_id, "1P")
      pump_until([first, second], lambda: (
          len(first.roster) == 2
          and first.roster[0]["room_role"] == "1P"
      ))
      first.set_member_role(second.member_id, "2P")
      pump_until([first, second], lambda: (
          len(first.roster) == 2
          and first.roster[1]["room_role"] == "2P"
      ))
      first.select_players([first.member_id, second.member_id])
      pump_until([first, second], lambda: (
          first.phase == "team_select" and second.phase == "team_select"
      ))

      first.submit_team(first_team)
      second.submit_team(TEAM)
      pump_until([first, second], lambda: (
          first.phase == "playing" and second.phase == "playing"
          and first.pid == 1 and second.pid == 2
      ))
      pump_until([first, second], lambda: (
          bool(first.snapshot_history) and bool(second.snapshot_history)
      ))
      self.assertEqual(first.role, "player")
      self.assertEqual(second.role, "player")
      self.assertEqual(len(first.snapshot_history[-1][1]["state"]["players"]), 2)
      self.assertEqual(
          first.snapshot_history[-1][1]["state"]["mode"], "fixed")
      if first_team[2] == 'Domain':
        first.send_input((0.0, 0.0), [2], 1 / 60)
        pump_until([first, second], lambda: (
            second.snapshot_history[-1][1]['state']['players'][0].get('domain_timer', 0) > 0
        ))
      initial_x = first.snapshot_history[-1][1]["state"]["players"][0]["x"]
      deadline = time.monotonic() + 3.0
      while time.monotonic() < deadline:
        first.poll()
        second.poll()
        first.send_input((1.0, 0.0), [], 1 / 60)
        second.send_input((0.0, 0.0), [], 1 / 60)
        latest_x = first.snapshot_history[-1][1]["state"]["players"][0]["x"]
        if latest_x > initial_x + 1.0:
          break
        time.sleep(0.005)
      self.assertGreater(latest_x, initial_x + 1.0)

      first.close()
      first = None
      pump_until([second], lambda: second.phase == "finished")
      self.assertEqual(second.last_result, "2P WIN!")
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
