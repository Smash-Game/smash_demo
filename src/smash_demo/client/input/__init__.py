"""Client keyboard, mouse, controller, and text input adapters."""
from smash_demo.client.input.controller import (
    CONTROLLER_DEADZONE,
    MENU_STICK_REPEAT_DELAY,
    MENU_STICK_REPEAT_INTERVAL,
    ControllerManager,
    controller_skill_edges,
    menu_stick_repeat,
    move_menu_cursor,
)
from smash_demo.client.input.local_input import (
    MOUSE_CONTROL_DISTANCE,
    mouse_move_input,
)
from smash_demo.client.input.key_config import KeyConfig
from smash_demo.client.input.text_input import (
    append_username_text,
    sanitize_username_text,
    validate_username,
)

__all__ = [
    "CONTROLLER_DEADZONE",
    "ControllerManager",
    "KeyConfig",
    "MENU_STICK_REPEAT_DELAY",
    "MENU_STICK_REPEAT_INTERVAL",
    "MOUSE_CONTROL_DISTANCE",
    "append_username_text",
    "controller_skill_edges",
    "menu_stick_repeat",
    "mouse_move_input",
    "move_menu_cursor",
    "sanitize_username_text",
    "validate_username",
]
