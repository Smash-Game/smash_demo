"""Playerの攻撃力、魔力、実効移動速度の算出。"""

from smash_demo.shared.rules.characters import CARD_MODE_STATS, CHARACTER_STATS
from smash_demo.shared.rules.player import BREAK_SPEED_MULTIPLIER
from smash_demo.shared.rules.skills import (
    BASIC_POWER_ATK_BONUS,
    HASTE_MAG_BONUS,
    MIKO_STAT_BONUS,
    POWER_ATK_BONUS, POWER_MAIN_ATK_MULTIPLIER,
    SPEED_MULTIPLIER,
    DRINKER_ALCOHOL_PER_ATK,
    GRIM_ATK_PER_LEVEL, GRIM_DEF_PER_LEVEL, GRIM_MAG_PER_LEVEL, GRIM_UPR_PER_LEVEL,
    POISON_ATK_BONUS, POISON_DEF_BONUS, POISON_MAG_BONUS, POISON_UPR_BONUS,
    GRIM_STAMINA_PER_LEVEL, GRIM_SPEED_PER_LEVEL, GRIM_SUB_ATK_BONUS,
)
from smash_demo.shared.simulation.abilities.grim_reaper import blood_level


def base_stats(player):
  return CHARACTER_STATS[player.fixed_team[2]] if player.fixed_team else CARD_MODE_STATS


def current_atk(player):
  atk = base_stats(player).atk + int(player.alcohol / DRINKER_ALCOHOL_PER_ATK) + (blood_level(player) * GRIM_ATK_PER_LEVEL if player.grim_active else 0)
  if player.poison_main_timer > 0:
    atk += POISON_ATK_BONUS
  if player.basic_power_timer > 0:
    atk += BASIC_POWER_ATK_BONUS
  if player.miko_timers[0] > 0:
    atk += MIKO_STAT_BONUS
  atk += (GRIM_SUB_ATK_BONUS if player.grim_sub_timer > 0 else 0)
  if player.power_timer > 0:
    return atk * POWER_MAIN_ATK_MULTIPLIER if player.fixed_team else atk + POWER_ATK_BONUS
  return atk


def current_def(player):
  return (base_stats(player).defense + (blood_level(player) * GRIM_DEF_PER_LEVEL if player.grim_active else 0)
          + (MIKO_STAT_BONUS if player.miko_timers[1] > 0 else 0)
          + (POISON_DEF_BONUS if player.poison_main_timer > 0 else 0))


def current_upr(player):
  return (base_stats(player).upr + (blood_level(player) * GRIM_UPR_PER_LEVEL if player.grim_active else 0)
          + (POISON_UPR_BONUS if player.poison_main_timer > 0 else 0))


def current_mag(player):
  return (base_stats(player).mag
          + (blood_level(player) * GRIM_MAG_PER_LEVEL if player.grim_active else 0)
          + (HASTE_MAG_BONUS if player.haste_mag_timer > 0 else 0)
          + (POISON_MAG_BONUS if player.poison_main_timer > 0 else 0))


def current_speed(player):
  speed = player.base_speed + (blood_level(player) * GRIM_SPEED_PER_LEVEL * player.scale
                               if player.grim_active else 0)
  if player.is_broken:
    speed *= BREAK_SPEED_MULTIPLIER
  elif player.speed_timer > 0:
    speed *= SPEED_MULTIPLIER
  return speed


def blood_stamina_bonus(player):
  return blood_level(player) * GRIM_STAMINA_PER_LEVEL if player.grim_active else 0

