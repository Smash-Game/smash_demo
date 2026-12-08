"""キャラクターIDとチーム検証。"""
from smash_demo.shared.rules.skills import CARD_SKILLS, FIXED_COOLDOWNS


ENABLE_EXPERIMENTAL_DOMAIN = True
CHARACTERS = ("Power", "Rainbless", "Speed", "Giant", "Haste", "Booom") + (
    ("Domain",) if ENABLE_EXPERIMENTAL_DOMAIN else ()
)


def team_is_valid(team) -> bool:
  """重複のない3体の既知キャラクターで構成されている場合に True を返す。"""
  return len(team) == 3 and len(set(team)) == 3 and all(name in CHARACTERS for name in team)


__all__ = ["CARD_SKILLS", "CHARACTERS", "FIXED_COOLDOWNS", "team_is_valid"]
