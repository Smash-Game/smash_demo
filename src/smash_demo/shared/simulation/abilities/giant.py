"""Giantキャラクターの固定スキル効果処理。"""
from smash_demo.shared.rules.modes import DOUBLES_BASIC_STAMINA_RECOVERY
from smash_demo.shared.rules.player import MAX_STAMINA
from smash_demo.shared.rules.skills import GIANT_MAIN_COOLDOWN


def apply_giant_skill(player, special: bool, _ball) -> tuple[bool, float | None]:
  """Apply Giant's size-up main skill or stamina recovery sub skill."""
  if special:
    player.giant_timer = 4.0
    return True, GIANT_MAIN_COOLDOWN
  else:
    amount = DOUBLES_BASIC_STAMINA_RECOVERY if player.doubles else MAX_STAMINA / 4
    player.stamina = min(MAX_STAMINA, player.stamina + amount)
  return True, None
