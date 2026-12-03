"""シングルス／ダブルスの試合フィールド幾何情報（MatchGeometry）を定義するモジュール。

グローバル変数の書き換えを避け、各エンティティや描画関数へ明示的に受け渡すために使用する。
"""
from dataclasses import dataclass

from smash_demo.shared.rules.constants import (
    BASE_FIELD_BOTTOM,
    BASE_HEIGHT,
    CENTER_X,
    DOUBLES_FIELD_BOTTOM,
    DOUBLES_HEIGHT,
    FIELD_LEFT,
    FIELD_RIGHT,
    FIELD_TOP,
    LEFT_MOVE_LIMIT,
    RIGHT_MOVE_LIMIT,
    WIDTH,
)


@dataclass(frozen=True)
class MatchGeometry:
  """Explicit field dimensions passed into simulation and rendering."""

  width: int = WIDTH
  height: int = BASE_HEIGHT
  field_top: int = FIELD_TOP
  field_bottom: int = BASE_FIELD_BOTTOM
  field_left: int = FIELD_LEFT
  field_right: int = FIELD_RIGHT
  center_x: int = CENTER_X
  left_move_limit: int = LEFT_MOVE_LIMIT
  right_move_limit: int = RIGHT_MOVE_LIMIT

  @property
  def field_height(self) -> int:
    return self.field_bottom - self.field_top

  @property
  def center_y(self) -> float:
    return (self.field_top + self.field_bottom) / 2

  @property
  def center_y_int(self) -> int:
    return (self.field_top + self.field_bottom) // 2

  @classmethod
  def singles(cls) -> "MatchGeometry":
    return SINGLES_GEOMETRY

  @classmethod
  def doubles(cls) -> "MatchGeometry":
    return DOUBLES_GEOMETRY

  @classmethod
  def for_mode(cls, doubles: bool) -> "MatchGeometry":
    return DOUBLES_GEOMETRY if doubles else SINGLES_GEOMETRY


SINGLES_GEOMETRY = MatchGeometry()
DOUBLES_GEOMETRY = MatchGeometry(
    height=DOUBLES_HEIGHT,
    field_bottom=DOUBLES_FIELD_BOTTOM,
)
DEFAULT_GEOMETRY = SINGLES_GEOMETRY
