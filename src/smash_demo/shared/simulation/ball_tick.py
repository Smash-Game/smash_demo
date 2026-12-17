"""Ball tick前半の経過時間・イベント・派生Player値の更新。"""
import math

from smash_demo.shared.rules.player import (
    PLAYER_BASE_SPEED,
    PLAYER_SPEED_GROWTH_RATIO,
    PLAYER_SPEED_MARGIN,
    PLAYER_SPEED_MIN_MARGIN,
)
from smash_demo.shared.rules.skills import BOOOM_BASIC_DURATION
from smash_demo.shared.simulation.ball_timers import advance_blast_lifetime
from smash_demo.shared.simulation import player_stats


def prepare_ball_tick(ball, dt, players) -> float:
  """Advance start-of-tick Ball events and update derived Player growth values."""
  ball.elapsed += dt
  advance_blast_lifetime(ball, dt)
  if ball.booom_remote_requested:
    ball.booom_remote_requested = False
    ball.detonate_booom(players)
  for side in ball.booom_basic_events:
    for player in players:
      if player.side != side:
        player.booom_debuff_timer = BOOOM_BASIC_DURATION
  ball.booom_basic_events.clear()
  for player in players:
    ball.aura_timers.setdefault(player.pid, 0.0)
    ball.aura_locked.setdefault(player.pid, False)
    ball.in_aura.setdefault(player.pid, False)
    ball.rubbing.setdefault(player.pid, 0.0)

  normal_speed = ball.normal_speed
  for player in players:
    growth = ball.progress
    shrinking_margin = PLAYER_SPEED_MARGIN - PLAYER_SPEED_MIN_MARGIN
    convergence_scale = shrinking_margin / (1.0 - PLAYER_SPEED_GROWTH_RATIO)
    speed_margin = PLAYER_SPEED_MIN_MARGIN + shrinking_margin * math.exp(-growth / convergence_scale)
    offset = player_stats.base_stats(player).speed - PLAYER_BASE_SPEED
    player.base_speed = (normal_speed / ball.scale + speed_margin + offset) * player.scale
  return normal_speed
