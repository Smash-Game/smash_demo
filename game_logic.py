"""共有ゲームルール・状態モデル・シミュレーションの互換ファサード。

本体実装は `src/smash_demo/shared/` に分割されている。
"""
from pathlib import Path
import sys

# src/ レイアウトを未インストール環境でもそのまま import できるようパスを追加
_SRC_DIR = str(Path(__file__).resolve().parent / "src")
if _SRC_DIR not in sys.path:
  sys.path.insert(0, _SRC_DIR)
from smash_demo.shared.model import ONLINE_PLAYER_STATE_FIELDS
from smash_demo.shared.rules import *  # noqa: F401, F403
from smash_demo.shared.rules import MatchGeometry
from smash_demo.shared.simulation import (
    Ball,
    Player,
    determine_winner,
    haste_reflect_velocity,
    haste_slash_contact,
    haste_slash_effect_factor,
    haste_slash_size,
    haste_slash_steer_strength,
    haste_steer_velocity,
)
from smash_demo.client.presentation import damage_popup_style


def set_match_geometry(doubles):
  """Legacy global geometry toggle retained for pre-Step-4 main.py compatibility."""
  global HEIGHT, FIELD_BOTTOM
  HEIGHT = DOUBLES_HEIGHT if doubles else BASE_HEIGHT  # noqa: F405
  FIELD_BOTTOM = DOUBLES_FIELD_BOTTOM if doubles else BASE_FIELD_BOTTOM  # noqa: F405


__all__ = [
    name
    for name in list(globals())
    if name.isupper()
    or name
    in {
        "Ball",
        "MatchGeometry",
        "Player",
        "set_match_geometry",
        "haste_slash_size",
        "haste_slash_steer_strength",
        "haste_slash_effect_factor",
        "haste_steer_velocity",
        "haste_reflect_velocity",
        "haste_slash_contact",
        "determine_winner",
        "damage_popup_style",
    }
]
