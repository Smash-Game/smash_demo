"""既存キャラクター表示名とローカル記録用の固定ID。"""

ID_BY_NAME = {
    'Power': 'power', 'Rainbless': 'rainbless', 'Speed': 'speed',
    'Giant': 'giant', 'Haste': 'haste', 'Booom': 'booom',
    'Drinker': 'drinker', 'Shrine Maiden': 'shrine_maiden',
    'Grim Reaper': 'grim_reaper', 'Poisoner': 'poisoner',
}
NAME_BY_ID = {identifier: name for name, identifier in ID_BY_NAME.items()}


def character_id(name):
  return ID_BY_NAME.get(name, name)


def character_name(identifier):
  return NAME_BY_ID.get(identifier, identifier)
