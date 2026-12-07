"""Backward-compatible exports for the split gameplay rule constants."""
from smash_demo.shared.rules.ball import *  # noqa: F401,F403
from smash_demo.shared.rules.field import *  # noqa: F401,F403
from smash_demo.shared.rules.modes import *  # noqa: F401,F403
from smash_demo.shared.rules.player import *  # noqa: F401,F403
from smash_demo.shared.rules.skills import *  # noqa: F401,F403

__all__ = [name for name in globals() if name.isupper()]
