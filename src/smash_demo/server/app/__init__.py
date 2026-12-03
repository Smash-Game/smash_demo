"""Server application entrypoints and runtime wiring."""
from smash_demo.server.app.cli import WindowsTimerResolution, parse_args
from smash_demo.server.app.game_server import MATCH_END_DELAY, TICK_RATE, GameServer, main
from smash_demo.server.app.stats import ServerStats

__all__ = [
    "GameServer",
    "MATCH_END_DELAY",
    "ServerStats",
    "TICK_RATE",
    "WindowsTimerResolution",
    "main",
    "parse_args",
]
