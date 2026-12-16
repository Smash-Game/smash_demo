"""Powerキャラクターの固定スキル効果処理。"""
from smash_demo.shared.rules.skills import POWER_DURATION, POWER_MAIN_COOLDOWN


def apply_power_skill(player, special: bool, _ball) -> tuple[bool, float | None]:
  """Apply Power's main or sub skill effect."""
  if special:
    player.power_timer = POWER_DURATION
    return True, POWER_MAIN_COOLDOWN
  else:
    player.basic_power_timer = 4.0
  return True, None
