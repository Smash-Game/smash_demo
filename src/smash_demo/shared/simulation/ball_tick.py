"""Ball tick前半の経過時間・イベント・派生Player値の更新。"""
import math

from smash_demo.shared.rules.ball import (
    ATTACK_GROWTH_AMOUNT,
    ATTACK_GROWTH_INTERVAL,
    BALL_BASE_SPEED,
)
from smash_demo.shared.rules.player import (
    PLAYER_SPEED_GROWTH_RATIO,
    PLAYER_SPEED_MARGIN,
)
from smash_demo.shared.rules.skills import BOOOM_BASIC_DURATION


def prepare_ball_tick(ball, dt, players) -> float:
  """Advance start-of-tick Ball events and update derived Player growth values."""
  ball.elapsed += dt
  if ball.booom_blast is not None:
    ball.booom_blast[3] -= dt
    if ball.booom_blast[3] <= 0:
      ball.booom_blast = None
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
    growth = max(0.0, normal_speed / ball.scale - BALL_BASE_SPEED)
    convergence_scale = PLAYER_SPEED_MARGIN / (1.0 - PLAYER_SPEED_GROWTH_RATIO)
    speed_margin = PLAYER_SPEED_MARGIN * math.exp(-growth / convergence_scale)
    player.base_speed = (normal_speed / ball.scale + speed_margin) * player.scale
    player.attack_growth = (
        int(ball.elapsed * ball.level_growth / ATTACK_GROWTH_INTERVAL)
        * ATTACK_GROWTH_AMOUNT
    )
  return normal_speed
