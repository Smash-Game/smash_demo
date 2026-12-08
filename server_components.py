"""サーバーコンポーネント群の互換ファサード。

本体実装は `src/smash_demo/server/` 配下の各モジュールに分割されている。
"""
from pathlib import Path
import sys

# src/ レイアウトを未インストール環境でもそのまま import できるようパスを追加
_SRC_DIR = str(Path(__file__).resolve().parent / "src")
if _SRC_DIR not in sys.path:
  sys.path.insert(0, _SRC_DIR)
from smash_demo.server.match import InputValidator, MatchManager
from smash_demo.server.net import ClientSession, ConnectionManager
from smash_demo.server.room import RoomManager
from smash_demo.server.snapshot import SnapshotManager

__all__ = [
    "ClientSession",
    "ConnectionManager",
    "InputValidator",
    "MatchManager",
    "RoomManager",
    "SnapshotManager",
]
