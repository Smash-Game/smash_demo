"""Shared gameplay rule definitions and geometry."""
from smash_demo.shared.rules.characters import CHARACTERS, team_is_valid
from smash_demo.shared.rules.constants import *  # noqa: F401,F403
from smash_demo.shared.rules.geometry import (
    DEFAULT_GEOMETRY,
    DOUBLES_GEOMETRY,
    SINGLES_GEOMETRY,
    MatchGeometry,
)
from smash_demo.shared.rules.skills import CARD_SKILLS, FIXED_COOLDOWNS
