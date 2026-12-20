"""Rainblessキャラクターの固定スキル効果処理。"""
from smash_demo.shared.rules.modes import BASIC_HEAL_AMOUNT
from smash_demo.shared.rules.skills import (
    BASIC_HEAL_SHIELD_DURATION, RAINBLESS_MAIN_COOLDOWN, RAINBLESS_SHIELD_CAP,
)


def apply_rainbless_skill(player, special: bool, _ball) -> tuple[bool, float | None]:
  """Apply Rainbless's main or sub skill effect."""
  if special:
    player.heal_timer = 5.0
    return True, RAINBLESS_MAIN_COOLDOWN
  else:
    player.restore_hp(BASIC_HEAL_AMOUNT)
    player.add_shield(RAINBLESS_SHIELD_CAP, BASIC_HEAL_SHIELD_DURATION)
  return True, None

