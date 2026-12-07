"""Character-specific fixed skill effects."""
from smash_demo.shared.simulation.abilities.fixed_skills import (
    apply_fixed_skill,
    request_remote_skill,
)
from smash_demo.shared.simulation.abilities.booom import detonate_booom

__all__ = ["apply_fixed_skill", "detonate_booom", "request_remote_skill"]
