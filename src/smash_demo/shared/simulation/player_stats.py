"""Playerの攻撃力、魔力、実効移動速度の算出。"""

from smash_demo.shared.rules.player import (
    BASE_ATK,
    BREAK_SPEED_MULTIPLIER,
)
from smash_demo.shared.rules.skills import (
    BASIC_POWER_ATK_BONUS,
    HASTE_MAG_BONUS,
    POWER_ATK_BONUS,
    SPEED_MULTIPLIER,
)
from smash_demo.shared.simulation.abilities.domain import DOMAIN_SLOW_FACTOR


def current_atk(player):
  atk = BASE_ATK + player.attack_growth
  if player.power_timer > 0:
    atk += POWER_ATK_BONUS
  if player.basic_power_timer > 0:
    atk += BASIC_POWER_ATK_BONUS
  return atk


def current_mag(player):
  return HASTE_MAG_BONUS if player.haste_mag_timer > 0 else 0


def current_speed(player):
  speed = player.base_speed
  if player.is_broken:
    speed *= BREAK_SPEED_MULTIPLIER
  elif player.speed_timer > 0:
    speed *= SPEED_MULTIPLIER
  if player.domain_slow_timer > 0:
    speed *= DOMAIN_SLOW_FACTOR
  return speed
