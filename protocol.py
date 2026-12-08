"""MessagePack 通信プロトコルの互換ファサード。

本体実装は `src/smash_demo/shared/protocol/` に分割されている。
"""
from pathlib import Path
import sys

# src/ レイアウトを未インストール環境でもそのまま import できるようパスを追加
_SRC_DIR = str(Path(__file__).resolve().parent / "src")
if _SRC_DIR not in sys.path:
  sys.path.insert(0, _SRC_DIR)
from smash_demo.shared.protocol import *  # noqa: F401, F403
from smash_demo.shared.protocol import __all__  # noqa: F401
