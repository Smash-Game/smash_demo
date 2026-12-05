"""Authoritative simulation components."""
from smash_demo.shared.simulation.ball_physics import Ball
from smash_demo.shared.simulation.damage import (
    apply_castle_damage,
    damage_popup_style,
    determine_winner,
)
from smash_demo.shared.simulation.haste import (
    haste_reflect_velocity,
    haste_slash_contact,
    haste_slash_effect_factor,
    haste_slash_size,
    haste_slash_steer_strength,
    haste_steer_velocity,
)
from smash_demo.shared.simulation.player_sim import Player

__all__ = [
    "Ball",
    "Player",
    "apply_castle_damage",
    "damage_popup_style",
    "determine_winner",
    "haste_reflect_velocity",
    "haste_slash_contact",
    "haste_slash_effect_factor",
    "haste_slash_size",
    "haste_slash_steer_strength",
    "haste_steer_velocity",
]
