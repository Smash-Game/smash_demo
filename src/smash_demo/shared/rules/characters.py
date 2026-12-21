"""キャラクターIDとチーム検証。"""
from dataclasses import dataclass, replace

from smash_demo.shared.rules.player import BASE_ATK, BASE_DEF, BASE_MAG
from smash_demo.shared.rules.skills import CARD_SKILLS, FIXED_COOLDOWNS


CHARACTERS = ("Power", "Rainbless", "Speed", "Giant", "Haste", "Booom", "Drinker", "Shrine Maiden", "Grim Reaper", "Poisoner")


@dataclass(frozen=True)
class CharacterStats:
  atk: int
  defense: int
  mag: int
  max_hp: float = 120
  max_stamina: float = 50
  speed: float = 370
  upr: int = 100  # ボール接触による実消費STからUPへの変換効率（%）


# メインキャラクターごとに独立して調整する。カードモードは共通値を使う。
BASE_CHARACTER_STATS = {
    "Power": CharacterStats(atk=22, defense=9, mag=9, max_hp=120, max_stamina=51, speed=370, upr=96),
    "Rainbless": CharacterStats(atk=20, defense=6, mag=10, max_hp=140, max_stamina=50, speed=370),
    "Speed": CharacterStats(atk=16, defense=9, mag=13, max_hp=115, max_stamina=54, speed=370, upr=108),
    "Giant": CharacterStats(atk=20, defense=10, mag=10, max_hp=120, max_stamina=50, speed=370, upr=100),
    "Haste": CharacterStats(atk=19, defense=10, mag=12, max_hp=115, max_stamina=48, speed=370, upr=108),
    "Booom": CharacterStats(atk=21, defense=10, mag=10, max_hp=115, max_stamina=50, speed=370, upr=100),
    "Drinker": CharacterStats(atk=20, defense=9, mag=10, max_hp=125, max_stamina=51, speed=370, upr=96),
    "Shrine Maiden": CharacterStats(atk=14, defense=8, mag=17, max_hp=120, max_stamina=50, speed=370, upr=108),
    "Poisoner": CharacterStats(atk=20, defense=8, mag=16, max_hp=120, max_stamina=50, speed=370, upr=108),
    "Grim Reaper": CharacterStats(atk=20, defense=10, mag=4, max_hp=130, max_stamina=50, speed=370, upr=100),
}


def _main_stats(name, base):
  if name == "Poisoner":
    return replace(base, atk=base.atk-5)
  if name != "Grim Reaper":
    return base
  # メイン固有の常時効果。初期6ステの減少量をHP5、ST2、ATK・DEF・MAG各1、UPR8ptとし、血Lv補正はその後に加算。
  return replace(base, max_hp=base.max_hp - 5, max_stamina=base.max_stamina - 2,
                 atk=base.atk - 1, defense=base.defense - 1, mag=base.mag - 1,
                 upr=base.upr - 8)


CHARACTER_STATS = {name: _main_stats(name, stats) for name, stats in BASE_CHARACTER_STATS.items()}
CARD_MODE_STATS = CharacterStats(atk=BASE_ATK, defense=BASE_DEF, mag=BASE_MAG)


def team_is_valid(team) -> bool:
  """重複のない3体の既知キャラクターで構成されている場合に True を返す。"""
  return len(team) == 3 and len(set(team)) == 3 and all(name in CHARACTERS for name in team)


__all__ = ["CARD_SKILLS", "CHARACTERS", "BASE_CHARACTER_STATS", "CHARACTER_STATS", "CARD_MODE_STATS",
           "CharacterStats", "FIXED_COOLDOWNS", "team_is_valid"]
