"""キャラクターおよびスキル別の効果処理。"""
from smash_demo.shared.simulation.abilities.booom import (
    advance_booom_charge,
    apply_booom_skill,
    detonate_booom,
    request_booom_remote,
)
from smash_demo.shared.simulation.abilities.cards import apply_card_skill
from smash_demo.shared.simulation.abilities.fixed_skills import (
    apply_fixed_skill,
    request_remote_skill,
)
from smash_demo.shared.simulation.abilities.giant import apply_giant_skill
from smash_demo.shared.simulation.abilities.haste import apply_haste_skill
from smash_demo.shared.simulation.abilities.power import apply_power_skill
from smash_demo.shared.simulation.abilities.rainbless import apply_rainbless_skill
from smash_demo.shared.simulation.abilities.speed import apply_speed_skill

__all__ = [
    "advance_booom_charge",
    "apply_booom_skill",
    "apply_card_skill",
    "apply_fixed_skill",
    "apply_giant_skill",
    "apply_haste_skill",
    "apply_power_skill",
    "apply_rainbless_skill",
    "apply_speed_skill",
    "detonate_booom",
    "request_booom_remote",
    "request_remote_skill",
]
