"""試合全体の進行状態（プレイヤー・ボール・幾何・フェーズ・勝敗）を保持するデータモデル。"""
from dataclasses import dataclass, field
from typing import Any

from smash_demo.shared.rules.geometry import DEFAULT_GEOMETRY, MatchGeometry


@dataclass
class MatchState:
  """Snapshot-ready container for a running or finished match."""

  players: list[Any]
  ball: Any
  geometry: MatchGeometry = field(default=DEFAULT_GEOMETRY)
  tick: int = 0
  phase: str = "playing"
  winner: str | None = None
  elapsed: float = 0.0
  last_result: str | None = None
