"""Grim Reaper's blood points, temporary stats, and lifesteal."""
from smash_demo.shared.rules.skills import (
    GRIM_BLOOD_THRESHOLD, GRIM_BLOOD_DAMAGE_RATE, GRIM_MAIN_DURATION, GRIM_HP_PER_LEVEL,
    GRIM_SUB_DURATION, GRIM_SUB_LIFESTEAL_RATIO,
    GRIM_SUB_BLOOD_POINTS, GRIM_SUB_BLOOD_USE_LIMIT, GRIM_COOLDOWN_SMASHES,
)


def bind_match(ball, players):
  ball.match_players = tuple(players)
  for player in players:
    player.match_ball = ball


def record_hp_loss(target, amount):
  ball = getattr(target, 'match_ball', None)
  if not ball or amount <= 0:
    return
  for player in ball.match_players:
    if player.fixed_team and player.fixed_team[2] == 'Grim Reaper':
      player.blood_points += amount * GRIM_BLOOD_DAMAGE_RATE
      sync_max_hp(player)


def blood_level(player):
  level = int(player.blood_points / GRIM_BLOOD_THRESHOLD)
  ball = getattr(player, 'match_ball', None)
  team = getattr(player, 'fixed_team', None)
  if team and team[2] == 'Grim Reaper' and ball is not None:
    level += (ball.game_level + 1) // 2
  return level


def award_action_points(player, amount):
  if player.fixed_team and player.fixed_team[2] == 'Grim Reaper':
    player.blood_points += amount
    sync_max_hp(player)


def record_smash(player):
  if player.fixed_team and player.fixed_team[2] == 'Grim Reaper':
    player.grim_smashes_remaining = max(0, player.grim_smashes_remaining - 1)


def award_sub_skill_points(player, skill):
  if not player.fixed_team or player.fixed_team[2] != 'Grim Reaper':
    return
  count = player.grim_sub_blood_uses.get(skill, 0)
  if count < GRIM_SUB_BLOOD_USE_LIMIT:
    player.grim_sub_blood_uses[skill] = count + 1
    player.blood_points += GRIM_SUB_BLOOD_POINTS
    sync_max_hp(player)


def sync_max_hp(player):
  """Apply bonus changes; preserve current HP ratio only when the cap rises."""
  desired = blood_level(player) * GRIM_HP_PER_LEVEL if player.grim_active else 0.0
  change = desired - player.grim_hp_bonus
  if not change:
    return
  old_max = player.max_hp
  old_hp = player.hp
  player.grim_hp_bonus = desired
  player.health_limit[0] = max(0.0, old_max + change)
  if change > 0 and old_max > 0 and old_hp > 0:
    player.hp = min(player.max_hp, old_hp * player.max_hp / old_max)
  else:
    player.hp = min(old_hp, player.max_hp)
  overflow = max(0.0, player.hp + player.shield_amount - player.max_hp)
  if overflow:
    player.absorb_damage(overflow)


def advance_grim_timer(player, dt):
  if not player.grim_active:
    return
  player.grim_main_timer = max(0.0, player.grim_main_timer - dt)
  if player.grim_main_timer <= 0:
    player.grim_active = False
    player.stamina = min(player.stamina, player.max_stamina)
  sync_max_hp(player)


def apply_grim_skill(player, special, ball):
  if special:
    if player.grim_active or player.grim_smashes_remaining > 0 or ball.game_level < 1:
      return False, None
    player.grim_active = True
    player.grim_main_timer = GRIM_MAIN_DURATION
    player.grim_smashes_remaining = GRIM_COOLDOWN_SMASHES
    sync_max_hp(player)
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
      sync_max_hp(player)
