"""Client application orchestration and screen handlers."""
from smash_demo.client.app.runner import FPS, main
from smash_demo.client.app.state import (
    ClientAppState,
    cycle_doubles_roles,
    lobby_leave_choices,
    online_gameover_choices,
    online_roster_has_matchup,
    summarize_frame_times,
)

__all__ = [
    "ClientAppState",
    "FPS",
    "cycle_doubles_roles",
    "lobby_leave_choices",
    "main",
    "online_gameover_choices",
    "online_roster_has_matchup",
    "summarize_frame_times",
]
