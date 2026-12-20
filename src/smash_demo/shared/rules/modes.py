"""モードのゲームルール定数。"""
from smash_demo.shared.rules.player import MAX_STAMINA
from smash_demo.shared.rules.skills import GIANT_SUB_STAMINA_RECOVERY, HEAL_AMOUNT

DOUBLES_SCALE = 1.0
DOUBLES_LEVEL_GROWTH = 1.2
DOUBLES_STAMINA_MULTIPLIER = 1.5
BASIC_HEAL_AMOUNT = 13
DOUBLES_BASIC_STAMINA_RECOVERY = GIANT_SUB_STAMINA_RECOVERY * 2 / 3
DOUBLES_DAMAGE_MULTIPLIER = 1.25

__all__ = [name for name in globals() if name.isupper()]

