"""レート戦の計算。表示、永続化、既存の対戦シミュレーションに依存しない。"""

from dataclasses import dataclass
from fractions import Fraction
from math import isqrt


BASE_POINTS = (1, 2, 4, 8, 20)
RULE_VERSION = 2


def _nonnegative_int(value: int, name: str) -> int:
  if isinstance(value, bool) or not isinstance(value, int) or value < 0:
    raise ValueError(f"{name} must be a nonnegative integer")
  return value


def _round_half_up(value: Fraction) -> int:
  return (2 * value.numerator + value.denominator) // (2 * value.denominator)


def base_points(cpu_level: int) -> int:
  if isinstance(cpu_level, bool) or not isinstance(cpu_level, int) or not 1 <= cpu_level <= 5:
    raise ValueError("CPU level must be between 1 and 5")
  return BASE_POINTS[cpu_level - 1]


def rank(points: int) -> int:
  """整数演算で閾値ちょうどでも精度を失わず、任意サイズのポイントに対応する。"""
  _nonnegative_int(points, "points")
  return (1 + isqrt(1 + points // 25)) // 2


def rank_progress(points: int) -> tuple[int, int, int]:
  """現在ランク、そのランクでの獲得分、次ランクまでの幅。"""
  current = rank(points)
  return current, points - 100 * current * (current - 1), 200 * current


def entry_fee(points: int, cpu_level: int) -> int:
  _nonnegative_int(points, "points")
  base = base_points(cpu_level)
  if points <= base * 5000:
    return 0
  t = min(Fraction(points - base * 5000, base * 70000), Fraction(1))
  return _round_half_up(base * (30 + 100 * t * t * (3 - 2 * t)))


def glv_multiplier(glv: int) -> Fraction:
  _nonnegative_int(glv, "glv")
  if glv <= 3:
    return Fraction(1)
  bonuses = {4: 1, 5: 2, 6: 3, 7: 5, 8: 7, 9: 9}
  return Fraction(10 + (bonuses[glv] if glv < 10 else 11 + 2 * (glv - 10)), 10)


def streak_multiplier(streak: int) -> Fraction:
  _nonnegative_int(streak, "streak")
  return Fraction(6, 5) ** max(0, streak - 1)


@dataclass(frozen=True)
class MatchAward:
  gross: int
  fee: int
  delta: int
  points_after: int
  streak_after: int
  multiplier: Fraction
  guaranteed_seconds: bool


def settle(points: int, cpu_level: int, seconds, glv: int, streak: int,
           won: bool, *, fee: int | None = None, cpu_fixed_count: int = 0) -> MatchAward:
  """試合開始時の fee を渡せる純粋計算。重複精算防止は保存層の責務。"""
  _nonnegative_int(points, "points")
  _nonnegative_int(streak, "streak")
  _nonnegative_int(cpu_fixed_count, "cpu_fixed_count")
  if cpu_fixed_count > 3:
    raise ValueError('cpu_fixed_count must be between 0 and 3')
  base = base_points(cpu_level)
  bonus = glv_multiplier(glv)
  if not isinstance(won, bool):
    raise ValueError("won must be a boolean")
  try:
    elapsed = Fraction(str(seconds))
  except (ValueError, ZeroDivisionError) as exc:
    raise ValueError("seconds must be a finite nonnegative number") from exc
  if elapsed < 0:
    raise ValueError("seconds must be a finite nonnegative number")
  if fee is None:
    fee = entry_fee(points, cpu_level)
  _nonnegative_int(fee, "fee")
  eligible = cpu_level >= 5
  after_streak = (streak + 1 if won else 0) if eligible else streak
  multiplier = streak_multiplier(after_streak) if eligible and won else Fraction(1)
  guaranteed = won and eligible and elapsed < 100
  selection_multiplier = Fraction(10 - cpu_fixed_count, 10)
  gross = _round_half_up(base * (max(elapsed, 100) if eligible else elapsed) * bonus * multiplier * selection_multiplier) if won else 0
  delta = max(0, gross - fee) if won else -min(points, fee)
  return MatchAward(gross, fee, delta, points + delta, after_streak, multiplier, guaranteed)
