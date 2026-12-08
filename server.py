"""権威UDPマッチサーバーの起動口兼・互換ファサード。

本体実装は `src/smash_demo/server/` に分割されており、
このファイルは `python server.py` での起動と互換シンボル再エクスポートを担当する。
"""
from pathlib import Path
import sys

# src/ レイアウトを未インストール環境でもそのまま import できるようパスを追加
_SRC_DIR = str(Path(__file__).resolve().parent / "src")
if _SRC_DIR not in sys.path:
  sys.path.insert(0, _SRC_DIR)
from smash_demo.server.app import MATCH_END_DELAY, TICK_RATE, GameServer, main
from smash_demo.server.match import make_match
from smash_demo.server.room import MAX_ROOM_MEMBERS, ROOM_ALPHABET, ROOM_CODE_LENGTH
from smash_demo.server.snapshot import ball_state, player_state

__all__ = [
    "GameServer",
    "MATCH_END_DELAY",
    "MAX_ROOM_MEMBERS",
    "ROOM_ALPHABET",
    "ROOM_CODE_LENGTH",
    "TICK_RATE",
    "ball_state",
    "main",
    "make_match",
    "player_state",
]

if __name__ == "__main__":
  main()
