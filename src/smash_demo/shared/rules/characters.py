"""キャラクター一覧・固定クールダウン・チーム編成ルールを定義するモジュール。"""

CHARACTERS = ("Power", "Rainbless", "Speed", "Giant", "Haste", "Booom")  # 選択可能な固定スキルキャラ
FIXED_COOLDOWNS = (8.0, 8.0, 14.0)  # 固定スキル（基礎1, 基礎2, 特殊）のクールダウン秒数
CARD_SKILLS = ("heal", "power", "speed", "Smash Ball")  # カードモードのスキル種別


def team_is_valid(team) -> bool:
  """重複のない3体の既知キャラクターで構成されている場合に True を返す。"""
  return len(team) == 3 and len(set(team)) == 3 and all(name in CHARACTERS for name in team)
