"""キャラクターIDとチーム検証。"""
from dataclasses import dataclass

from smash_demo.shared.rules.player import BASE_ATK, BASE_DEF, BASE_MAG
from smash_demo.shared.rules.skills import CARD_SKILLS, FIXED_COOLDOWNS


CHARACTERS = ("Power", "Rainbless", "Speed", "Giant", "Haste", "Booom", "Drinker", "Shrine Maiden", "Grim Reaper")


@dataclass(frozen=True)
class CharacterStats:
  atk: int
  defense: int
  mag: int
  max_hp: float = 120
  max_stamina: float = 50
  speed: float = 370


# メインキャラクターごとに独立して調整する。カードモードは共通値を使う。
CHARACTER_STATS = {
    "Power": CharacterStats(atk=20, defense=10, mag=10, max_hp=120, max_stamina=50, speed=370),
    "Rainbless": CharacterStats(atk=20, defense=6, mag=10, max_hp=140, max_stamina=50, speed=370),
    "Speed": CharacterStats(atk=20, defense=10, mag=10, max_hp=120, max_stamina=50, speed=370),
    "Giant": CharacterStats(atk=20, defense=10, mag=10, max_hp=120, max_stamina=50, speed=370),
    "Haste": CharacterStats(atk=20, defense=10, mag=10, max_hp=120, max_stamina=50, speed=370),
    "Booom": CharacterStats(atk=20, defense=10, mag=10, max_hp=120, max_stamina=50, speed=370),
    "Drinker": CharacterStats(atk=20, defense=10, mag=10, max_hp=120, max_stamina=50, speed=370),
    "Shrine Maiden": CharacterStats(atk=15, defense=7, mag=18, max_hp=120, max_stamina=50, speed=370),
    "Grim Reaper": CharacterStats(atk=20, defense=10, mag=2, max_hp=130, max_stamina=50, speed=370),
}
CARD_MODE_STATS = CharacterStats(atk=BASE_ATK, defense=BASE_DEF, mag=BASE_MAG)


def team_is_valid(team) -> bool:
  """重複のない3体の既知キャラクターで構成されている場合に True を返す。"""
  return len(team) == 3 and len(set(team)) == 3 and all(name in CHARACTERS for name in team)


__all__ = ["CARD_SKILLS", "CHARACTERS", "CHARACTER_STATS", "CARD_MODE_STATS",
           "CharacterStats", "FIXED_COOLDOWNS", "team_is_valid"]
