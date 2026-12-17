"""Playerの攻撃力、魔力、実効移動速度の算出。"""

from smash_demo.shared.rules.player import (
    BASE_ATK,
    BASE_DEF,
    BASE_MAG,
    BREAK_SPEED_MULTIPLIER,
)
from smash_demo.shared.rules.skills import (
    BASIC_POWER_ATK_BONUS,
    HASTE_MAG_BONUS,
    MIKO_STAT_BONUS,
    POWER_ATK_BONUS,
    SPEED_MULTIPLIER,
    DRINKER_ALCOHOL_PER_ATK,
)


def current_atk(player):
  atk = BASE_ATK + int(player.alcohol / DRINKER_ALCOHOL_PER_ATK)
  if player.fixed_team and player.fixed_team[2] == '神子':
    atk -= 5
  if player.power_timer > 0:
    atk += POWER_ATK_BONUS
  if player.basic_power_timer > 0:
    atk += BASIC_POWER_ATK_BONUS
  if player.miko_timers[0] > 0:
    atk += MIKO_STAT_BONUS
  return atk


def current_def(player):
  return (BASE_DEF - (3 if player.fixed_team and player.fixed_team[2] == '神子' else 0)
          + (MIKO_STAT_BONUS if player.miko_timers[1] > 0 else 0))


def current_mag(player):
  return (BASE_MAG + (8 if player.fixed_team and player.fixed_team[2] == '神子' else 0)
          + (HASTE_MAG_BONUS if player.haste_mag_timer > 0 else 0))


def current_speed(player):
  speed = player.base_speed
  if player.is_broken:
    speed *= BREAK_SPEED_MULTIPLIER
  elif player.speed_timer > 0:
    speed *= SPEED_MULTIPLIER
  return speed
