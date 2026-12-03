"""オンラインクライアント通信クラスの互換ファサード。

本体実装は `src/smash_demo/client/net/` に分割されている。
"""
from pathlib import Path
import sys

# src/ レイアウトを未インストール環境でもそのまま import できるようパスを追加
_SRC_DIR = str(Path(__file__).resolve().parent / "src")
if _SRC_DIR not in sys.path:
  sys.path.insert(0, _SRC_DIR)
from smash_demo.client.net import (
    CONTROL_RETRY_INTERVAL,
    SNAPSHOT_TICK_RATE,
    OnlineClient,
)

__all__ = [
    "CONTROL_RETRY_INTERVAL",
    "OnlineClient",
    "SNAPSHOT_TICK_RATE",
]
