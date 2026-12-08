"""Ballの一時表示・クールダウン・爆発寿命タイマー。"""

from smash_demo.shared.rules.ball import DAMAGE_POPUP_DURATION


def advance_damage_popups(ball, dt) -> None:
  for popup in ball.damage_popups:
    popup[3] += dt
  ball.damage_popups = [
      popup for popup in ball.damage_popups if popup[3] < DAMAGE_POPUP_DURATION
  ]


def advance_blast_lifetime(ball, dt) -> None:
  if ball.booom_blast is None:
    return
  ball.booom_blast[3] -= dt
  if ball.booom_blast[3] <= 0:
    ball.booom_blast = None


def advance_castle_damage_cooldowns(ball, dt) -> None:
  for pid in ball.castle_damage_cooldowns:
    ball.castle_damage_cooldowns[pid] = max(
        0.0, ball.castle_damage_cooldowns[pid] - dt
    )
