"""リプレイのハイライト候補の閾値と区間生成。"""
from dataclasses import dataclass

from smash_demo.shared.rules.ball import BALL_BASE_SPEED


@dataclass(frozen=True)
class HighlightConfig:
  tick_rate: int = 60
  before_seconds: int = 5
  after_seconds: int = 3
  fast_ball_speed: float = BALL_BASE_SPEED * 2.5
  long_rally_seconds: int = 30
  low_hp_fraction: float = 0.2
  high_glv: int = 7
  large_gain: int = 10000
  high_streak: int = 5


DEFAULT_HIGHLIGHTS = HighlightConfig()


def candidates(events, total_ticks, config=DEFAULT_HIGHLIGHTS):
  """重複を除き、記録済みTickの範囲に収まる候補を返す。"""
  seen = set()
  result = []
  for tick, kind in events:
    key = (tick, kind)
    if key in seen:
      continue
    seen.add(key)
    start = max(0, tick - config.before_seconds * config.tick_rate)
    end = min(total_ticks - 1, tick + config.after_seconds * config.tick_rate)
    if end > start:
      result.append({'tick': tick, 'kind': kind, 'start_tick': start, 'end_tick': end})
  return result
