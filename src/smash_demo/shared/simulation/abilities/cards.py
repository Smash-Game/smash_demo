"""カードモードのスキル効果処理。"""
from smash_demo.shared.rules.player import MAX_SP, MAX_STAMINA
from smash_demo.shared.rules.skills import (
    HEAL_AMOUNT,
    POWER_DURATION,
    SKILL_COOLDOWN,
    SMASH_COOLDOWN,
    SPEED_DURATION,
)
from smash_demo.shared.simulation.abilities.domain import in_domain


def _card_heal(player, _ball) -> tuple[bool, float, bool]:
  player.restore_hp(HEAL_AMOUNT)
  player.deck.extend(["heal", "power"])
  return True, SKILL_COOLDOWN, True


def _card_power(player, _ball) -> tuple[bool, float, bool]:
  player.power_timer = POWER_DURATION
  player.deck.extend(["power", "speed"])
  return True, SKILL_COOLDOWN, True


def _card_speed(player, _ball) -> tuple[bool, float, bool]:
  player.break_timer = 0.0
  player.stamina = MAX_STAMINA
  player.speed_timer = SPEED_DURATION
  player.deck.extend(["heal", "speed"])
  return True, SKILL_COOLDOWN, True


def _card_smash_ball(player, ball) -> tuple[bool, float, bool]:
  if player.sp < MAX_SP or ball.is_smashed:
    return False, 0.0, False
  ball.activate_smash(player.pid, player.current_mag)
  ball.domain_smash_owner = player.pid if in_domain(player, ball) else None
  player.sp -= MAX_SP
  player.sp_flash_timer = 0.0
  return True, SMASH_COOLDOWN, False


_CARD_SKILL_EFFECTS = {
    "heal": _card_heal,
    "power": _card_power,
    "speed": _card_speed,
    "Smash Ball": _card_smash_ball,
}


def apply_card_skill(player, skill: str, ball) -> tuple[bool, float, bool]:
  """Execute one card skill; return (activated, cooldown, should_draw_next)."""
  effect = _CARD_SKILL_EFFECTS.get(skill)
  if effect is None:
    return False, 0.0, False
  return effect(player, ball)
