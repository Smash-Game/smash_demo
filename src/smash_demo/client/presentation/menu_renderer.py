"""クライアントオーバーレイと遊び方表示の互換ルーター。"""
from smash_demo.client.presentation.theme import CYAN, GRAY, PANEL_BG, WHITE, YELLOW
from smash_demo.client.presentation.ui.lobby import (
    _draw_connecting,
    _draw_room_code,
    _draw_room_lobby,
    _draw_room_menu,
)
from smash_demo.client.presentation.ui.main_menu import (
    _draw_doubles_setup,
    _draw_setup,
    _draw_title,
    _draw_username,
)
from smash_demo.client.presentation.ui.menu_common import draw_howto_panel
from smash_demo.client.presentation.ui.tutorial import draw_tutorial
from smash_demo.client.presentation.ui.ranking import draw_ranking
from smash_demo.client.presentation.ui.system_overlays import (
    _draw_gameover,
    _draw_help_overlay,
    _draw_options,
    _draw_pairing,
    _draw_paused,
)

_OVERLAY_RENDERERS = {
    "username": _draw_username,
    "title": _draw_title,
    "ranking": draw_ranking,
    "room_menu": _draw_room_menu,
    "room_code": _draw_room_code,
    "room_lobby": _draw_room_lobby,
    "doubles_setup": _draw_doubles_setup,
    "connecting": _draw_connecting,
    "setup": _draw_setup,
    "options": _draw_options,
    "pairing": _draw_pairing,
    "paused": _draw_paused,
    "gameover": _draw_gameover,
}


def draw_overlay(pygame_mod, screen, geom, app_state, assets, controllers) -> None:
  draw_tutorial(pygame_mod, screen, geom, app_state, assets, controllers)
  if app_state.state == "playing" and app_state.show_help_in_game:
    _draw_help_overlay(pygame_mod, screen, geom, app_state, assets, controllers)
    return
  if app_state.state == "keybinds":
    client = app_state.online_client
    if client is not None and app_state.key_config_return == "paused":
      local_device_id = controllers.assignments[0]
      app_state.key_config.draw_online(
          screen, client.pid, client.pause_key_config_bindings, local_device_id,
          assets.font_s, assets.font_m, assets.font_l, geom.width, geom.height,
          geom.center_x, PANEL_BG, WHITE, GRAY, CYAN, YELLOW, assets.use_jp,
      )
    else:
      app_state.key_config.draw(
          screen, controllers, assets.font_s, assets.font_m, assets.font_l,
          geom.width, geom.height, geom.center_x, PANEL_BG, WHITE, GRAY, CYAN,
          YELLOW, assets.use_jp,
      )
    if (
        client is not None
        and app_state.key_config_return == "paused"
        and client.pause_key_config_ready
    ):
      waiting_text = (
          "相手の決定を待っています"
          if assets.use_jp
          else "Waiting for the other player to confirm"
      )
      rendered = assets.font_m.render(waiting_text, True, YELLOW)
      screen.blit(rendered, rendered.get_rect(center=(geom.center_x, geom.height - 72)))
    return
  renderer = _OVERLAY_RENDERERS.get(app_state.state)
  if renderer is not None:
    renderer(pygame_mod, screen, geom, app_state, assets, controllers)
