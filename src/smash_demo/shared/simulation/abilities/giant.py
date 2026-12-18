"""Giantキャラクターの固定スキル効果処理。"""
from smash_demo.shared.rules.skills import GIANT_MAIN_COOLDOWN, GIANT_SUB_STAMINA_RECOVERY


def apply_giant_skill(player, special: bool, _ball) -> tuple[bool, float | None]:
  """Apply Giant's size-up main skill or stamina recovery sub skill."""
  if special:
    player.giant_timer = 4.0
    return True, GIANT_MAIN_COOLDOWN
  else:
    amount = GIANT_SUB_STAMINA_RECOVERY * (2 / 3 if player.doubles else 1)
    player.stamina = min(player.max_stamina, player.stamina + amount)
  return True, None
