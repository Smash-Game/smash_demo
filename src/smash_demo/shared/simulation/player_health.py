"""Player HP、シールド、腐食による最大HP変化の処理。"""

from smash_demo.shared.rules.player import CORROSION_FLASH_DURATION


def apply_corrosion(player, amount, flash=False):
  if amount <= 0 or player.max_hp <= 0:
    return
  before = player.hp
  player.max_hp = player.max_hp - amount
  player.hp = min(player.hp, player.max_hp)
  from smash_demo.shared.simulation.abilities.grim_reaper import record_hp_loss
  record_hp_loss(player, before - player.hp)
  overflow = max(0.0, player.hp + player.shield_amount - player.max_hp)
  if overflow:
    player.absorb_damage(overflow)
  if flash:
    player.corrosion_flash = CORROSION_FLASH_DURATION


def shield_amount(player):
  return sum(shield["amount"] for shield in player.shields)


def update_shields(player, dt):
  for shield in player.shields:
    shield["remaining"] -= dt
  player.shields[:] = [
      shield for shield in player.shields
      if shield["remaining"] > 0 and shield["amount"] > 0
  ]


def absorb_damage(player, damage):
  for shield in player.shields:
    absorbed = min(damage, shield["amount"])
    shield["amount"] -= absorbed
    damage -= absorbed
    if damage <= 0:
      break
  player.shields[:] = [shield for shield in player.shields if shield["amount"] > 0]
  return damage


def restore_hp(player, amount):
  player.hp = min(player.max_hp, player.hp + max(0.0, amount))
  overflow = max(0.0, player.hp + player.shield_amount - player.max_hp)
  if overflow:
    player.absorb_damage(overflow)


def add_shield(player, amount, duration):
  capacity = max(0.0, player.max_hp - player.hp - player.shield_amount)
  amount = min(max(0.0, amount), capacity)
  if amount > 0:
    player.shields.append({"amount": amount, "remaining": duration})


def change_temporary_max_hp(player, delta):
  """Preserve the HP ratio when adding a temporary cap; clamp when removing it."""
  old_max, old_hp = player.max_hp, player.hp
  player.health_limit[0] = max(0.0, old_max + delta)
  if delta > 0 and old_max > 0 and old_hp > 0:
    player.hp = min(player.max_hp, old_hp * player.max_hp / old_max)
  else:
    player.hp = min(old_hp, player.max_hp)
  overflow = max(0.0, player.hp + player.shield_amount - player.max_hp)
  if overflow:
    player.absorb_damage(overflow)
