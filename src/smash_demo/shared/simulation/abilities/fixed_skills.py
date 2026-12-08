"""固定スキルモードのキャラクター効果ディスパッチャ。"""
from smash_demo.shared.simulation.abilities.booom import (
    apply_booom_skill,
    request_booom_remote,
)
from smash_demo.shared.simulation.abilities.giant import apply_giant_skill
from smash_demo.shared.simulation.abilities.domain import apply_domain_skill
from smash_demo.shared.rules.characters import ENABLE_EXPERIMENTAL_DOMAIN
from smash_demo.shared.simulation.abilities.haste import apply_haste_skill
from smash_demo.shared.simulation.abilities.power import apply_power_skill
from smash_demo.shared.simulation.abilities.rainbless import apply_rainbless_skill
from smash_demo.shared.simulation.abilities.speed import apply_speed_skill

_FIXED_SKILL_EFFECTS = {
    "Power": apply_power_skill,
    "Rainbless": apply_rainbless_skill,
    "Speed": apply_speed_skill,
    "Giant": apply_giant_skill,
    "Haste": apply_haste_skill,
    "Booom": apply_booom_skill,
}
if ENABLE_EXPERIMENTAL_DOMAIN:
  _FIXED_SKILL_EFFECTS["Domain"] = apply_domain_skill


def apply_fixed_skill(player, slot_idx: int, skill: str, ball) -> tuple[bool, float | None]:
  """Apply one character effect; return success and optional cooldown override."""
  effect = _FIXED_SKILL_EFFECTS.get(skill)
  if effect is None:
    # Preserve the old dispatcher behavior: an unknown slot value still used
    # the common cooldown path, although valid teams should never reach it.
    return True, None
  return effect(player, slot_idx == 2, ball)


def request_remote_skill(player, slot_idx: int, skill: str, ball) -> bool:
  """Handle Booom's second main-skill press without entering generic activation."""
  return request_booom_remote(player, slot_idx, skill, ball)
