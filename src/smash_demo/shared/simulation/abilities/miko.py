"""Mikoの加護の抽選、発動、回復と期限管理。"""
import random

from smash_demo.shared.rules.skills import (
    FIXED_COOLDOWNS, MIKO_BLESSINGS, MIKO_HEAL_RATIO_PER_SECOND, MIKO_MAIN_DURATION,
)


def _roll_blessing(previous=None):
  if previous is None:
    return random.randrange(len(MIKO_BLESSINGS))
  result = random.randrange(len(MIKO_BLESSINGS) - 1)
  return result + (result >= previous)


def apply_miko_skill(player, special, _ball):
  blessing = player.miko_next if special else _roll_blessing(player.miko_last_sub)
  duration = MIKO_MAIN_DURATION if special else FIXED_COOLDOWNS[0]
  player.miko_timers[blessing] = max(player.miko_timers[blessing], duration)
  if special:
    player.miko_next = _roll_blessing(blessing)
  else:
    player.miko_last_sub = blessing
  return True, MIKO_MAIN_DURATION if special else None


def advance_miko(player, dt):
  heal_time = min(max(0.0, dt), player.miko_timers[2])
  if heal_time:
    player.restore_hp(player.max_hp * MIKO_HEAL_RATIO_PER_SECOND * heal_time)
  player.miko_timers = [max(0.0, timer - dt) for timer in player.miko_timers]
