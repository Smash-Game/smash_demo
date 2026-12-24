"""クライアントオーバーレイと遊び方表示の互換ルーター。"""
from smash_demo.client.presentation.theme import CYAN, GRAY, GREEN, PANEL_BG, WHITE, YELLOW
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
from smash_demo.client.presentation.ui.mypage import draw_mypage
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
    "mypage": draw_mypage,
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
  if app_state.state == "replay":
    playback = app_state.replay_playback
    clip_button = pygame_mod.Rect(geom.width - 235, 20, 210, 42)
    pygame_mod.draw.rect(screen, (31, 65, 70), clip_button, border_radius=9)
    pygame_mod.draw.rect(screen, GREEN, clip_button, 2, border_radius=9)
    if playback['clip_mark'] is None:
      clip_text = 'C / Y  クリップを作る' if assets.use_jp else 'C / Y  CREATE CLIP'
    elif playback['clip_end'] is None:
      clip_text = 'C / Y  終了位置を指定' if assets.use_jp else 'C / Y  SET END'
    else:
      clip_text = 'C / Y  クリップを保存' if assets.use_jp else 'C / Y  SAVE CLIP'
    caption = assets.font_s.render(clip_text, True, WHITE)
    if caption.get_width() > clip_button.width - 12:
      caption = pygame_mod.transform.smoothscale(caption, (clip_button.width - 12, caption.get_height()))
    screen.blit(caption, caption.get_rect(center=clip_button.center))
    text = (f"REPLAY {'PAUSED' if playback['paused'] else 'PLAY'}  "
            f"{app_state.match_elapsed:.1f}s  x{playback['speed']:g}  "
            "SPACE: PAUSE  LEFT/RIGHT: 5s  .: STEP  V: SPEED  C: CLIP  ESC: BACK")
    if not playback['complete']:
      text += "  [INCOMPLETE]"
    label = assets.font_s.render(text, True, YELLOW)
    screen.blit(label, label.get_rect(center=(geom.center_x, geom.height - 25)))
    x0, x1, y = 60, geom.width - 60, geom.height - 90
    pygame_mod.draw.line(screen, GRAY, (x0, y), (x1, y), 6)
    span = max(1, playback['end'] - playback['start'])
    if playback['clip_mark'] is not None:
      first = x0 + (x1 - x0) * (playback['clip_mark'] - playback['start']) // span
      if playback['clip_end'] is not None:
        last = x0 + (x1 - x0) * (playback['clip_end'] - playback['start']) // span
        pygame_mod.draw.line(screen, GREEN, (first, y), (last, y), 9)
        pygame_mod.draw.circle(screen, GREEN, (last, y), 9, 2)
      pygame_mod.draw.circle(screen, GREEN, (first, y), 9, 2)
    colors = {'damage': (255, 85, 85), 'heal': (90, 255, 160), 'break': (255, 130, 60),
              'skill': CYAN, 'smash': (240, 100, 255), 'hit': WHITE, 'glv': YELLOW,
              'haste': (125, 170, 255), 'finish': (255, 220, 80),
              'highlight': GREEN, 'clip': (255, 160, 190)}
    markers = playback['markers']
    stride = max(1, len(markers) // 800)
    for tick, kind in markers[::stride]:
      if (playback['start'] <= tick <= playback['end'] and
          playback['event_filter'] in ('all', kind)):
        x = x0 + (x1 - x0) * (tick - playback['start']) // span
        pygame_mod.draw.line(screen, colors.get(kind, WHITE), (x, y - 7), (x, y + 7), 2)
    x = x0 + (x1 - x0) * (playback['index'] - playback['start']) // span
    pygame_mod.draw.circle(screen, YELLOW, (x, y), 7)
    status = assets.font_s.render(f"MARKERS: {playback['event_filter']} (M)   H: HUD  I: INPUTS  T: TRAIL  D: DETAILS  Q/E: 10s", True, WHITE)
    screen.blit(status, status.get_rect(center=(geom.center_x, geom.height - 110)))
    frame = playback['frames'][playback['index']]
    if playback['show_inputs']:
      inputs = frame.get('inputs', 'unavailable')
      edges = frame.get('input_edges', 'unavailable')
      label = assets.font_s.render(f"INPUTS {inputs}   ACTIONS {edges}", True, CYAN)
      screen.blit(label, (15, 105))
    if playback['show_details']:
      p, b = app_state.p1, app_state.ball
      lines = (f"TICK {playback['index']}  P1 ({p.x:.1f}, {p.y:.1f})  HP {p.hp:.1f} ST {p.stamina:.1f}",
               f"BALL ({b.x:.1f}, {b.y:.1f}) V ({b.vx:.1f}, {b.vy:.1f}) SPIN {b.curve_rate:.3f}",
               f"ATK {p.current_atk:g} DEF {p.current_def:g} MAG {p.current_mag:g}  COOLDOWNS {p.slot_cooldowns}")
      for row, line in enumerate(lines):
        label = assets.font_s.render(line, True, WHITE)
        screen.blit(label, (15, 135 + row * 24))
    if app_state.rating_error:
      label = assets.font_s.render(app_state.rating_error, True, YELLOW)
      screen.blit(label, label.get_rect(center=(geom.center_x, geom.height - 53)))
    if playback.get('version_warning'):
      label = assets.font_s.render(playback['version_warning'], True, YELLOW)
      screen.blit(label, label.get_rect(center=(geom.center_x, 78)))
    return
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
