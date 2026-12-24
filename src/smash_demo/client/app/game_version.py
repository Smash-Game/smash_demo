"""保存データに記録する実行中ゲームのバージョン。"""
from importlib.metadata import PackageNotFoundError, version


def game_version():
  try:
    return version('smash-demo')
  except PackageNotFoundError:
    return 'unknown'
