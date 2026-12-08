"""城へのダメージ計算と勝敗判定。"""
import math

from smash_demo.shared.rules.ball import (
    CASTLE_DAMAGE_COOLDOWN,
)
from smash_demo.shared.rules.modes import (
    DOUBLES_DAMAGE_MULTIPLIER,
)
from smash_demo.shared.rules.skills import (
    HASTE_DAMAGE_BONUS,
)
from smash_demo.shared.simulation.abilities.domain import (
    DOMAIN_CASTLE_DOT_DURATION, DOMAIN_SMASH_MULTIPLIER,
)



def apply_castle_damage(ball, target_player, attacker) -> None:
  """Apply authoritative castle hit damage, shield absorption, and popup spawn."""
  if ball.castle_damage_cooldowns[target_player.pid] > 0:
    return
  dmg = attacker.current_atk
  if ball.smash_owner == attacker.pid:
    dmg *= DOMAIN_SMASH_MULTIPLIER if ball.domain_smash_owner == attacker.pid else 2
    dmg += ball.smash_mag_bonus
    if ball.domain_smash_owner == attacker.pid and attacker.side != target_player.side:
      target_player.domain_dot_timer = DOMAIN_CASTLE_DOT_DURATION
      target_player.domain_dot_accumulator = 0.0
  dmg *= 1.0 + HASTE_DAMAGE_BONUS * ball.haste_strength()
  dmg = math.ceil(dmg)
  if target_player.doubles:
    dmg = math.ceil(dmg * DOUBLES_DAMAGE_MULTIPLIER)
  dmg = target_player.absorb_damage(dmg)
  if dmg > 0 and target_player.hp > 0:
    popup_x = (
        ball.geometry.field_left + 80
        if target_player.side == 1
        else ball.geometry.field_right - 80
    )
    ball.damage_popups.append([popup_x, ball.y, dmg, 0.0])
  target_player.hp = max(0, target_player.hp - dmg)
  ball.castle_damage_cooldowns[target_player.pid] = CASTLE_DAMAGE_COOLDOWN


def determine_winner(p1, p2) -> int | None:
  if p1.hp <= 0:
    return 2
  if p2.hp <= 0:
    return 1
  return None
