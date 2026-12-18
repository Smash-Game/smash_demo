"""サーバー Snapshot の適用と他プレイヤー／ボール座標の時間補間処理。"""
import math

from smash_demo.client.net.online_client import SNAPSHOT_TICK_RATE
from smash_demo.shared.model import (
    ONLINE_BALL_STATE_FIELDS,
    ONLINE_PLAYER_STATE_FIELDS,
)
from smash_demo.shared.rules.characters import CARD_MODE_STATS, CHARACTER_STATS


def apply_online_snapshot(players, ball, state) -> None:
  for player, data in zip(players, state.get("players", [])):
    if isinstance(data, list):
      if len(data) < len(ONLINE_PLAYER_STATE_FIELDS) - 10:
        continue
      data = dict(zip(ONLINE_PLAYER_STATE_FIELDS, data))
    if not isinstance(data, dict):
      continue
    team = data.get("fixed_team", player.fixed_team)
    player.initial_max_hp = CHARACTER_STATS[team[2]].max_hp if team else CARD_MODE_STATS.max_hp
    for field in ONLINE_PLAYER_STATE_FIELDS:
      if field in data:
        if field == 'max_hp':
          player.health_limit[0] = data[field]
        else:
          setattr(player, field, data[field])
    player.is_cpu = False
  data = state.get("ball", {})
  for field in ONLINE_BALL_STATE_FIELDS:
    if field in data:
      setattr(ball, field, data[field])


def _position_at(samples, target_tick):
  if not samples:
    return None
  if target_tick <= samples[0][0]:
    return samples[0][1], samples[0][2]
  for before, after in zip(samples, samples[1:]):
    if target_tick <= after[0]:
      span = after[0] - before[0]
      if span <= 0:
        return after[1], after[2]
      amount = (target_tick - before[0]) / span
      return (
          before[1] + (after[1] - before[1]) * amount,
          before[2] + (after[2] - before[2]) * amount,
      )
  return samples[-1][1], samples[-1][2]


def interpolate_online_state(
    players,
    ball,
    snapshots,
    local_pid,
    now,
    delay_ticks,
    player_lead_ticks: float = 0.0,
) -> None:
  if not snapshots:
    return

  latest_received, latest_packet = snapshots[-1]
  latest_tick = latest_packet.get("tick")
  if type(latest_tick) is not int:
    return
  base_tick = (
      latest_tick
      - delay_ticks
      + max(0.0, now - latest_received) * SNAPSHOT_TICK_RATE
  )
  player_target_tick = min(float(latest_tick), base_tick)
  ball_target_tick = min(float(latest_tick), base_tick + player_lead_ticks)

  player_samples = [[], []]
  ball_samples = []
  for _, packet in snapshots:
    tick = packet.get("tick")
    state = packet.get("state")
    if type(tick) is not int or not isinstance(state, dict):
      continue
    player_states = state.get("players")
    if isinstance(player_states, list) and len(player_states) == 2:
      for pid, data in enumerate(player_states, start=1):
        if isinstance(data, list) and len(data) > 1:
          position = data[0], data[1]
        elif isinstance(data, dict):
          position = data.get("x"), data.get("y")
        else:
          continue
        try:
          x, y = float(position[0]), float(position[1])
        except (TypeError, ValueError, OverflowError):
          continue
        if math.isfinite(x) and math.isfinite(y):
          player_samples[pid - 1].append((tick, x, y))
    ball_state = state.get("ball")
    if isinstance(ball_state, dict):
      try:
        x, y = float(ball_state["x"]), float(ball_state["y"])
      except (KeyError, TypeError, ValueError, OverflowError):
        continue
      if math.isfinite(x) and math.isfinite(y):
        ball_samples.append((tick, x, y))

  for pid, player in enumerate(players, start=1):
    if pid != local_pid:
      position = _position_at(player_samples[pid - 1], player_target_tick)
      if position is not None:
        player.x, player.y = position
  ball_position = _position_at(ball_samples, ball_target_tick)
  if ball_position is not None:
    ball.x, ball.y = ball_position
