"""城へのダメージ計算と勝敗判定。"""
import math

from smash_demo.shared.rules.ball import (
    CASTLE_DAMAGE_COOLDOWN,
)
from smash_demo.shared.rules.modes import (
    DOUBLES_DAMAGE_MULTIPLIER,
)
from smash_demo.shared.rules.player import BASE_MAG
from smash_demo.shared.rules.skills import (
    HASTE_DAMAGE_BONUS,
)



def apply_castle_damage(ball, target_player, attacker) -> None:
  """Apply authoritative castle hit damage, shield absorption, and popup spawn."""
  if ball.castle_damage_cooldowns[target_player.pid] > 0:
    return
  dmg = ball.base_damage + max(0, attacker.current_atk - target_player.current_def)
  if ball.is_smashed:
    dmg = dmg * 1.5 + (BASE_MAG + ball.smash_mag_bonus) * 2
  dmg *= 1.0 + HASTE_DAMAGE_BONUS * ball.haste_strength()
  dmg = math.ceil(dmg)
  if target_player.doubles:
    dmg = math.ceil(dmg * DOUBLES_DAMAGE_MULTIPLIER)
  dmg = target_player.absorb_damage(dmg)
  actual_damage = min(target_player.hp, max(0, dmg))
  if dmg > 0 and target_player.hp > 0:
    popup_x = (
        ball.geometry.field_left + 80
        if target_player.side == 1
        else ball.geometry.field_right - 80
    )
    ball.damage_popups.append([popup_x, ball.y, dmg, 0.0])
  target_player.hp = max(0, target_player.hp - dmg)
  from smash_demo.shared.simulation.abilities.grim_reaper import heal_from_damage, record_hp_loss
  record_hp_loss(target_player, actual_damage)
  heal_from_damage(attacker, target_player, actual_damage)
  from smash_demo.shared.simulation.abilities.poisoner import poison_attack
  poison_attack(ball,attacker,target_player)
  ball.castle_damage_cooldowns[target_player.pid] = CASTLE_DAMAGE_COOLDOWN


def determine_winner(p1, p2) -> int | None:
  if p1.hp <= 0:
    return 2
  if p2.hp <= 0:
    return 1
  return None
