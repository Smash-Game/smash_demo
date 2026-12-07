"""Compatibility imports for client screen handlers and actions."""
from smash_demo.client.app.scenes.actions import (
    _confirm_shared_pause_key_config,
    _cycle_character,
    _ensure_key_config,
    _pause_key_config_display,
    _publish_pause_key_config,
    _toggle_online_pause,
    activate_gameover_choice,
    activate_online_gameover_choice,
    activate_pause_choice,
    back_one_step,
    back_to_title,
    menu_back,
    menu_confirm,
    proceed_to_setup,
)
from smash_demo.client.app.scenes.controller import handle_controller_inputs
from smash_demo.client.app.scenes.keyboard import handle_keydown

__all__ = [
    "activate_gameover_choice",
    "activate_online_gameover_choice",
    "activate_pause_choice",
    "back_one_step",
    "back_to_title",
    "handle_controller_inputs",
    "handle_keydown",
    "menu_back",
    "menu_confirm",
    "proceed_to_setup",
]
