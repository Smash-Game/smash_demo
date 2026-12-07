"""Character identifiers and team validation."""
from smash_demo.shared.rules.skills import CARD_SKILLS, FIXED_COOLDOWNS


CHARACTERS = ("Power", "Rainbless", "Speed", "Giant", "Haste", "Booom")  # 選択可能な固定スキルキャラ


def team_is_valid(team) -> bool:
  """重複のない3体の既知キャラクターで構成されている場合に True を返す。"""
  return len(team) == 3 and len(set(team)) == 3 and all(name in CHARACTERS for name in team)


__all__ = ["CARD_SKILLS", "CHARACTERS", "FIXED_COOLDOWNS", "team_is_valid"]
