"""Playerのスタミナ消費・回復、Break、SP獲得。"""

from math import expm1

from smash_demo.shared.rules.ball import GAME_LEVEL_PROGRESS_INTERVAL

from smash_demo.shared.rules.modes import DOUBLES_STAMINA_MULTIPLIER
from smash_demo.shared.rules.player import (
    BREAK_DURATION,
    STAMINA_REGEN_DELAY,
    HIT_COOLDOWN,
    MAX_SMASH_STOCK,
    MAX_SP,
    SP_READY_FLASH_DURATION,
    STAMINA_REGEN_RATIO_PER_SEC,
    STAMINA_REGEN_MAX_RATIO,
    STAMINA_REGEN_PROGRESS_SCALE,
    STAMINA_COST_ON_HIT,
)


def calculate_stamina_cost(player, amount):
  if player.doubles:
    amount *= DOUBLES_STAMINA_MULTIPLIER
  if player.giant_timer > 0:
    amount *= 0.80
  return max(0.0, amount)


def register_ball_hit(player, extra_stamina_cost=0.0):
  if player.hit_cooldown_timer > 0 or player.is_broken:
    return False
  player.hit_cooldown_timer = HIT_COOLDOWN
  player.consume_stamina(
      STAMINA_COST_ON_HIT + extra_stamina_cost, ball_contact=True
  )
  return True


def consume_stamina(player, amount, ball_contact=False):
  spent = min(player.stamina, calculate_stamina_cost(player, amount))
  player.stamina -= spent
  if ball_contact:
    old_sp = player.sp
    player.sp = min(MAX_SP * MAX_SMASH_STOCK, player.sp + spent * (player.upr / 100.0))
    if int(old_sp // MAX_SP) < int(player.sp // MAX_SP):
      player.sp_flash_timer = SP_READY_FLASH_DURATION
  if player.stamina <= 0:
    player.stamina = 0.0
    player.break_timer = break_duration(getattr(player, "match_ball", None))


def timing_scale(progress):
  """GLv1からGLv8までBreak時間と回復待ちを最大30%短縮する。"""
  level = progress / GAME_LEVEL_PROGRESS_INTERVAL
  fraction = min(1.0, max(0.0, (level - 1.0) / 7.0))
  return 1.0 - 0.3 * fraction


def regen_delay(progress):
  return STAMINA_REGEN_DELAY * timing_scale(progress)


def break_duration(ball):
  return BREAK_DURATION * timing_scale(getattr(ball, "progress", 0.0))


def regen_ratio(progress):
  """Natural recovery per second as a fraction of current maximum stamina."""
  growth = -expm1(-max(0.0, progress) / STAMINA_REGEN_PROGRESS_SCALE)
  return STAMINA_REGEN_RATIO_PER_SEC + (STAMINA_REGEN_MAX_RATIO - STAMINA_REGEN_RATIO_PER_SEC) * growth


def advance_stamina(player, dt, forced_delay, progress=0.0):
  regen_dt = max(
      0.0,
      dt
      - max(
          forced_delay,
          0.0 if player.giant_timer > 0 else player.stamina_regen_delay,
      ),
  )
  player.stamina_regen_delay = max(0.0, player.stamina_regen_delay - dt)
  if player.is_broken:
    player.break_timer -= dt
    if player.break_timer <= 0:
      player.break_timer = 0.0
      player.stamina = player.max_stamina
      from smash_demo.shared.simulation.abilities.drinker import finish_drinker_break
      finish_drinker_break(player)
  elif player.stamina < player.max_stamina:
    player.stamina = min(
        player.max_stamina, player.stamina + player.max_stamina * regen_ratio(progress) * regen_dt
    )

