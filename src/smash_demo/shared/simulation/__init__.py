"""権威シミュレーションコンポーネント。"""
from smash_demo.shared.simulation.ball_physics import Ball
from smash_demo.shared.simulation.damage import (
    apply_castle_damage,
    determine_winner,
)
from smash_demo.shared.simulation.abilities.haste import (
    haste_slash_contact,
    haste_slash_effect_factor,
    haste_slash_launch_velocity,
    haste_slash_size,
)
from smash_demo.shared.simulation.player_sim import Player

__all__ = [
    "Ball",
    "Player",
    "apply_castle_damage",
    "determine_winner",
    "haste_slash_contact",
    "haste_slash_effect_factor",
    "haste_slash_launch_velocity",
    "haste_slash_size",
]
