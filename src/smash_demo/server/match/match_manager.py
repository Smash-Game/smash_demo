"""試合の生成（make_match）・入力適用・60Hz 固定tick更新を行う MatchManager。"""
import secrets

from smash_demo.shared.rules import (
    FIELD_LEFT,
    FIELD_RIGHT,
    SINGLES_GEOMETRY,
)
from smash_demo.shared.simulation import Ball, Player, determine_winner
from smash_demo.shared.simulation.abilities.grim_reaper import bind_match


def make_match(teams=None):
  if teams is None:
    teams = (["Power", "Rainbless", "Speed"], ["Power", "Rainbless", "Giant"])
  geom = SINGLES_GEOMETRY
  p1 = Player(
      1,
      FIELD_LEFT + 140,
      geom.center_y_int,
      (70, 150, 255),
      {},
      [],
      None,
      fixed_team=teams[0],
      geometry=geom,
  )
  p2 = Player(
      2,
      FIELD_RIGHT - 140,
      geom.center_y_int,
      (255, 85, 85),
      {},
      [],
      None,
      fixed_team=teams[1],
      geometry=geom,
  )
  ball = Ball(None, geometry=geom)
  bind_match(ball, (p1, p2))
  return [p1, p2], ball


class MatchManager:
  @staticmethod
  def start(room, teams, make_match_fn=make_match):
    room["players"], room["ball"] = make_match_fn(teams)
    room["match_id"] = secrets.token_bytes(16)
    room["winner"] = None
    room["winner_pid"] = None
    room["last_result"] = ""
    room["finished_at"] = None
    room["finished_snapshot_sent"] = False
    room["last_finished_status"] = None

  @staticmethod
  def apply_input(room, client, converted):
    if converted["seq"] is not None:
      client["last_seq"] = converted["seq"]
      client["move"] = [0.0, 0.0] if room.get("countdown_ticks") else list(converted["move"])
    for event in converted.get("events", ()):
      event_no = int(event["n"])
      slot = int(event["slot"])
      if (
          event_no > client["ack"]
          and slot in range(4)
          and event_no not in client["events"]
      ):
        client["events"].add(event_no)
        if not room.get("countdown_ticks"):
          room["players"][client["pid"] - 1].use_skill(slot, room["ball"])
        while client["ack"] + 1 in client["events"]:
          client["ack"] += 1
          client["events"].discard(client["ack"])

  @staticmethod
  def update(room, dt, determine_winner_fn=determine_winner):
    players, ball = room["players"], room["ball"]
    for client in room["clients"].values():
      if client["pid"] in (1, 2):
        players[client["pid"] - 1].update(
            dt, None, ball, move_override=tuple(client["move"])
        )
    ball.update(dt, players[0], players[1])
    return determine_winner_fn(players[0], players[1])
