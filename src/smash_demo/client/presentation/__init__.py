"""Client presentation layer (pygame rendering, HUD, menus, theme)."""
from smash_demo.client.presentation.field_renderer import (
    draw_field,
    draw_power_ball_effect,
    draw_special_effect,
)
from smash_demo.client.presentation.hud_renderer import (
    doubles_player_label,
    draw_damage_popups,
    draw_doubles_sp_gauge,
    draw_doubles_stamina,
    draw_health_bar,
    draw_hud,
)
from smash_demo.client.presentation.menu_renderer import (
    draw_howto_panel,
    draw_overlay,
)
from smash_demo.client.presentation.theme import (
    BLACK,
    BLUE,
    CYAN,
    DARK_GRAY,
    GRAY,
    GREEN,
    PANEL_BG,
    RED,
    SKILL_COLORS,
    WHITE,
    YELLOW,
    ClientAssets,
    load_assets,
    load_image_or_none,
    setup_fonts,
)

__all__ = [
    "BLACK",
    "BLUE",
    "CYAN",
    "ClientAssets",
    "DARK_GRAY",
    "GRAY",
    "GREEN",
    "PANEL_BG",
    "RED",
    "SKILL_COLORS",
    "WHITE",
    "YELLOW",
    "doubles_player_label",
    "draw_damage_popups",
    "draw_doubles_sp_gauge",
    "draw_doubles_stamina",
    "draw_field",
    "draw_health_bar",
    "draw_howto_panel",
    "draw_hud",
    "draw_overlay",
    "draw_power_ball_effect",
    "draw_special_effect",
    "load_assets",
    "load_image_or_none",
    "setup_fonts",
]
