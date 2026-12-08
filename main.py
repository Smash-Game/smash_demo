"""クライアント起動口兼・既存テスト向け互換ファサード。

本体実装は `src/smash_demo/client/` に分割されており、
このファイルは `python main.py` での起動と互換シンボル再エクスポートを担当する。
"""
import asyncio
from pathlib import Path
import sys

# src/ レイアウトを未インストール環境でもそのまま import できるようパスを追加
_SRC_DIR = str(Path(__file__).resolve().parent / "src")
if _SRC_DIR not in sys.path:
  sys.path.insert(0, _SRC_DIR)

from game_logic import *  # noqa: F401, F403
from smash_demo.client.app import (
    FPS,
    cycle_doubles_roles,
    lobby_leave_choices,
    main as _run_client,
    online_gameover_choices,
    online_roster_has_matchup,
    summarize_frame_times,
)
from smash_demo.client.input import (
    CONTROLLER_DEADZONE,
    MENU_STICK_REPEAT_DELAY,
    MENU_STICK_REPEAT_INTERVAL,
    MOUSE_CONTROL_DISTANCE,
    ControllerManager,
    append_username_text,
    controller_skill_edges,
    menu_stick_repeat,
    mouse_move_input,
    move_menu_cursor,
    sanitize_username_text,
    validate_username,
)


class GameoverInputGuard:
  """Delays menu input after entering gameover state to prevent accidental presses."""

  def __init__(self):
    self._last_state = None
    self._gameover_entered_at = None
    self._stick_states = {}  # {(state, controller_id): stick_value}

  def update(self, state, now):
    """Update current game state."""
    if state == "gameover" and self._last_state != "gameover":
      self._gameover_entered_at = now
      self._stick_states.clear()  # Clear stick states when entering new gameover
    self._last_state = state

  def observe_stick(self, state, controller_id, stick):
    """Record stick position for a specific controller."""
    self._stick_states[(state, controller_id)] = stick

  def blocked(self, state, now, controller_id=None):
    """Check if input should be blocked."""
    if state != "gameover":
      return False
    if self._gameover_entered_at is None:
      return False
    elapsed = now - self._gameover_entered_at
    if elapsed < 0.5:
      return True
    # After 0.5s, check if this specific controller is allowed to move
    if controller_id is not None:
      # Check if stick was observed for this controller
      stick = self._stick_states.get((state, controller_id))
      if stick is not None:
        # If stick was observed, only allow movement if it's released (0,0)
        return stick != (0.0, 0.0)
      else:
        # If stick was never observed, assume it's still held and block
        return True
    return False


from smash_demo.client.net import SNAPSHOT_TICK_RATE, OnlineClient
from smash_demo.client.prediction import (
    apply_online_snapshot,
    interpolate_online_state,
    predict_online_player,
)
from smash_demo.client.presentation import (
    BLACK,
    BLUE,
    CYAN,
    DARK_GRAY,
    GRAY,
    GREEN,
    PANEL_BG,
    RED,
    SKILL_COLORS,
    WHITE,
    YELLOW,
    damage_popup_style,
    doubles_player_label,
    draw_damage_popups as _draw_damage_popups,
    draw_health_bar as _draw_health_bar,
    draw_howto_panel as _draw_howto_panel,
)

pygame = None
game_controller = None


def draw_health_bar(screen, player, x, y, width, height):
  return _draw_health_bar(screen, player, x, y, width, height, pygame_mod=pygame)


def draw_damage_popups(screen, ball, font):
  return _draw_damage_popups(screen, ball, font, pygame_mod=pygame)


def draw_howto_panel(screen, font_s, font_m, use_jp):
  return _draw_howto_panel(screen, font_s, font_m, use_jp, pygame_mod=pygame)


async def main():
  await _run_client()


if __name__ == "__main__":
  asyncio.run(main())
