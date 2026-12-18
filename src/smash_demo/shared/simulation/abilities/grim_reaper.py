"""Grim Reaper's persistent healing, blood points, and lifesteal."""
from smash_demo.shared.rules.skills import (
    GRIM_BLOOD_THRESHOLD, GRIM_BLOOD_BASE_RATE, GRIM_BLOOD_RATE_PER_GAME_LEVEL,
    GRIM_HEAL_PER_SECOND, GRIM_SUB_DURATION, GRIM_SUB_LIFESTEAL_RATIO,
    GRIM_SUB_BLOOD_POINTS, GRIM_SUB_BLOOD_USE_LIMIT,
)


def bind_match(ball, players):
  ball.match_players = tuple(players)
  for player in players:
    player.match_ball = ball


def record_healing(target, amount):
  ball = getattr(target, 'match_ball', None)
  if not ball or amount <= 0:
    return
  for player in ball.match_players:
    if player.side != target.side and player.grim_active:
      player.blood_points += amount * (GRIM_BLOOD_BASE_RATE + GRIM_BLOOD_RATE_PER_GAME_LEVEL * ball.game_level)


def blood_level(player):
  level = int(player.blood_points / GRIM_BLOOD_THRESHOLD)
  ball = getattr(player, 'match_ball', None)
  if getattr(player, 'grim_active', False) and ball is not None:
    level += (ball.game_level + 1) // 2
  return level


def award_action_points(player, amount):
  if player.grim_active:
    player.blood_points += amount


def award_sub_skill_points(player, skill):
  if not player.grim_active:
    return
  count = player.grim_sub_blood_uses.get(skill, 0)
  if count < GRIM_SUB_BLOOD_USE_LIMIT:
    player.grim_sub_blood_uses[skill] = count + 1
    player.blood_points += GRIM_SUB_BLOOD_POINTS


def apply_grim_skill(player, special, ball):
  if special:
    if player.grim_active or ball.game_level < 1:
      return False, None
    player.grim_active = True
    return True, 0.0
  player.grim_sub_timer = GRIM_SUB_DURATION
  return True, None


def heal_from_damage(attacker, target, damage):
  if attacker.side != target.side and attacker.grim_sub_timer > 0 and damage > 0:
    attacker.restore_hp(damage * GRIM_SUB_LIFESTEAL_RATIO)


def advance_grim_effects(ball, players, dt):
  bind_match(ball, players)
  for player in players:
    if player.grim_active:
      target = next((p for p in players if p.side != player.side), None)
      if target is not None and target.hp > 0:
        target.restore_hp(GRIM_HEAL_PER_SECOND * dt)
