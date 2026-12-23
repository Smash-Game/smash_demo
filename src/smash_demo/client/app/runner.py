"""pygame 初期化・60FPS メインループ・画面スケーリングを担当するクライアント実行本体。"""
import asyncio
import logging
import os
import sys
import time

from smash_demo.client.app.pacing import (
    Countdown, LocalClock, Presenter, Spikes, blend, positions, render_limit,
)
from smash_demo.client.presentation.hud_renderer import _damage_number_font
from smash_demo.client.app.online_session import (
    leave_online_session,
    step_online_session,
)
from smash_demo.client.app.local_match import step_local_match
from smash_demo.client.app.tutorial import advance_tutorial, observe_tutorial, prepare_tutorial_tick, recover_practice_health
from smash_demo.client.app.tutorial_comparison import advance_comparison
from smash_demo.client.app.match_factory import create_match_entities
from smash_demo.client.app.screen_handlers import (
    handle_controller_inputs,
    handle_keydown,
)
from smash_demo.client.app.state import (
    ClientAppState,
    summarize_frame_times,
)
from smash_demo.client.input import (
    ControllerManager,
    KeyConfig,
    append_username_text,
)
from smash_demo.client.input.controller import KEY_MOUSE_DEVICE
from smash_demo.client.input.sdl_controller import create_sdl_controller_backend
from smash_demo.client.presentation import (
    draw_damage_popups,
    draw_field,
    draw_hud,
    draw_overlay,
    load_assets,
)
from smash_demo.client.presentation.effects import prepare_slime_textures, prepare_match_lights
from smash_demo.shared.rules import (
    BALL_RADIUS,
    PLAYER_CORE_RADIUS,
    MatchGeometry,
)

FPS = 60
logger = logging.getLogger(__name__)


def _import_pygame():
  try:
    import pygame as pygame_module
  except ModuleNotFoundError as exc:
    if exc.name != "pygame":
      raise
    raise RuntimeError("pygame is required to run the game client") from exc
  try:
    from pygame._sdl2 import controller as game_controller
  except (ImportError, ModuleNotFoundError) as exc:
    try:
      game_controller = create_sdl_controller_backend(pygame_module)
    except (OSError, AttributeError) as fallback_exc:
      logger.warning("Controller input is unavailable: %s; SDL fallback: %s", exc, fallback_exc)
      game_controller = None
  return pygame_module, game_controller


def _resolve_server_address(argv) -> tuple[bool, str]:
  online_mode = "--online" in argv
  server_address = os.environ.get("SMASH_SERVER", "127.0.0.1:8765")
  if "--server" in argv:
    server_index = argv.index("--server")
    if server_index + 1 < len(argv):
      server_address = argv[server_index + 1]
  return online_mode, server_address


async def main() -> None:
  pygame_mod, game_controller = _import_pygame()
  pygame_mod.init()
  mouse = pygame_mod.mouse
  if not mouse:
    logger.warning("Mouse input is unavailable; use a keyboard or controller.")
  if game_controller is not None:
    game_controller.init()
  controllers = ControllerManager(pygame_mod, game_controller)

  geom = MatchGeometry.singles()
  pygame_mod.display.set_mode((geom.width, geom.height), pygame_mod.RESIZABLE)
  screen = pygame_mod.Surface((geom.width, geom.height))
  pygame_mod.display.set_caption("Air Hockey Skill Battle")
  if sys.platform != "emscripten":
    try:
      from pygame._sdl2.video import Window

      Window.from_display_module().maximize()
    except (ImportError, AttributeError, pygame_mod.error):
      pass
  assets = load_assets(pygame_mod, PLAYER_CORE_RADIUS, BALL_RADIUS)
  prepare_slime_textures(pygame_mod)
  online_mode, server_address = _resolve_server_address(sys.argv)
  app_state = ClientAppState(
      server_address=server_address,
      online_mode=online_mode,
      geometry=geom,
  )
  app_state.key_config = KeyConfig(pygame_mod, KeyConfig.DEFAULT_SETTINGS_PATH)
  create_match_entities(pygame_mod, app_state, assets)
  first_player_device = None

  def sync_canvas(doubles: bool) -> None:
    nonlocal screen
    target = MatchGeometry.for_mode(doubles)
    app_state.geometry = target
    if screen.get_size() != (target.width, target.height):
      screen = pygame_mod.Surface((target.width, target.height))

  clock = LocalClock(FPS)
  presenter = Presenter()
  spikes = Spikes()
  previous = None
  prepared_ball = None
  countdown = None
  last_positions = None
  render_fps = render_limit(os.getenv("SMASH_FPS"))
  frame = 0
  previous_frame_time = time.perf_counter()
  next_frame_time = previous_frame_time
  frame_interval = 1.0 / FPS
  while app_state.running:
    fast_draw = (
        render_fps > FPS and app_state.state == "playing"
        and app_state.online_client is None and app_state.tutorial is None
        and not app_state.show_help_in_game and app_state.match_elapsed > 0
    )
    next_frame_time += 1 / render_fps if fast_draw else frame_interval
    remaining = next_frame_time - time.perf_counter()
    if remaining > 0:
      if sys.platform == "emscripten":
        await asyncio.sleep(remaining)
      else:
        time.sleep(remaining)
    else:
      # Do not render a burst of catch-up frames after a slow frame.
      next_frame_time = time.perf_counter()
    frame_started_at = time.perf_counter()
    frame += 1
    if previous is not None:
      spikes.record(*previous, frame_started_at)
    previous = None
    frame_time_ms = (frame_started_at - previous_frame_time) * 1000.0
    previous_frame_time = frame_started_at
    dt = min(frame_time_ms / 1000.0, 0.05)

    if app_state.online_client is not None and app_state.state in (
        "playing",
        "paused",
        "gameover",
    ):
      app_state.frame_time_samples.append((frame_started_at, frame_time_ms))
      cutoff = frame_started_at - 2.0
      while (
          app_state.frame_time_samples
          and app_state.frame_time_samples[0][0] < cutoff
      ):
        app_state.frame_time_samples.popleft()
      if frame_started_at >= app_state.next_frame_metrics_update:
        app_state.frame_metrics = summarize_frame_times(
            app_state.frame_time_samples
        )
        app_state.next_frame_metrics_update = frame_started_at + 0.5
    else:
      app_state.frame_time_samples.clear()
      app_state.frame_metrics = None
      app_state.next_frame_metrics_update = 0.0

    if app_state.state == "username" and not app_state.text_input_active:
      pygame_mod.key.start_text_input()
      pygame_mod.key.set_text_input_rect(
          pygame_mod.Rect(
              app_state.geometry.center_x - 240,
              app_state.geometry.height // 2 - 15,
              480,
              56,
          )
      )
      app_state.text_input_active = True
    elif app_state.state != "username" and app_state.text_input_active:
      pygame_mod.key.stop_text_input()
      app_state.ime_text = ""
      app_state.text_input_active = False

    was_playing = app_state.state == "playing" and not app_state.show_help_in_game
    pairing_events = []
    for event in pygame_mod.event.get():
      if event.type == pygame_mod.QUIT:
        app_state.running = False
      elif (app_state.state == "ranking" and event.type == pygame_mod.MOUSEBUTTONDOWN):
        if event.button == 1:
          w,h=pygame_mod.display.get_surface().get_size()
          if w>0 and h>0:
            scale=min(w/app_state.geometry.width,h/app_state.geometry.height)
            left=(w-app_state.geometry.width*scale)/2
            top=(h-app_state.geometry.height*scale)/2
            x,y=event.pos
            app_state.ranking.click((x-left)/scale,(y-top)/scale,app_state)
        elif event.button in (4,5):
          app_state.ranking.page_by(-1 if event.button==4 else 1)
      elif app_state.state == "ranking" and event.type == pygame_mod.MOUSEWHEEL:
        app_state.ranking.page_by(-event.y)
      elif app_state.state == "username" and event.type == pygame_mod.TEXTEDITING:
        app_state.ime_text = event.text
      elif app_state.state == "username" and event.type == pygame_mod.TEXTINPUT:
        app_state.ime_text = ""
        app_state.player_name = append_username_text(
            app_state.player_name, event.text, 24
        )
        app_state.player_name_error = ""
      elif (
          app_state.state == "pairing"
          and event.type == pygame_mod.MOUSEBUTTONDOWN
          and event.button == 1
      ):
        controllers.assign(KEY_MOUSE_DEVICE)
      elif (
          app_state.state == "pairing"
          and event.type == pygame_mod.CONTROLLERBUTTONDOWN
          and event.button
          in (pygame_mod.CONTROLLER_BUTTON_GUIDE, pygame_mod.CONTROLLER_BUTTON_A)
      ):
        device_id = getattr(event, "instance_id", getattr(event, "which", None))
        if device_id in controllers.devices:
          controllers.assign(device_id)
        else:
          pairing_events.append(device_id)
      elif event.type == pygame_mod.KEYDOWN:
        handle_keydown(
            app_state, event, pygame_mod, assets, controllers, assets.use_jp
        )

    inputs = controllers.poll()
    if controllers.assignments[0] != first_player_device:
      first_player_device = controllers.assignments[0]
      app_state.key_config.apply_first_player_device(first_player_device)
    sticks = handle_controller_inputs(
        app_state,
        inputs,
        pairing_events,
        controllers,
        assets,
        pygame_mod,
        assets.use_jp,
    )

    if app_state.state in (
        "username",
        "title",
        "tutorial_select",
        "ranking",
        "setup",
        "doubles_setup",
        "connecting",
        "room_menu",
        "room_code",
        "room_lobby",
    ):
      sync_canvas(False)
    elif app_state.state in ("playing", "paused", "gameover"):
      sync_canvas(
          app_state.doubles_mode
          and app_state.online_client is None
          and len(app_state.extra_players) == 2
      )

    active_geom = app_state.geometry
    mouse_canvas_pos = None
    if (
        app_state.state == "playing"
        and not app_state.show_help_in_game
        and mouse
        and mouse.get_pressed()[0]
    ):
      display_width, display_height = pygame_mod.display.get_surface().get_size()
      if display_width > 0 and display_height > 0:
        mouse_scale = min(
            display_width / active_geom.width, display_height / active_geom.height
        )
        mouse_width = round(active_geom.width * mouse_scale)
        mouse_height = round(active_geom.height * mouse_scale)
        mouse_left = (display_width - mouse_width) / 2
        mouse_top = (display_height - mouse_height) / 2
        mouse_x, mouse_y = mouse.get_pos()
        mouse_canvas_pos = (
            (mouse_x - mouse_left) / mouse_scale,
            (mouse_y - mouse_top) / mouse_scale,
        )

    input_done = time.perf_counter()
    local_play = (
        app_state.online_client is None and app_state.state == "playing"
        and not app_state.show_help_in_game and app_state.tutorial is None
    )
    app_state.draw_positions = None
    remaining_start = None
    if not local_play or not was_playing:
      clock.reset()
      last_positions = None
    if local_play:
      if prepared_ball is not app_state.ball:
        prepared_ball = app_state.ball
        countdown = Countdown(prepare_match_lights(
            pygame_mod, prepared_ball,
            [app_state.p1, app_state.p2, *app_state.extra_players],
        ))
        _damage_number_font(pygame_mod)
        last_positions = None
        clock.reset()
        dt = 0.0
      if not app_state.match_elapsed and countdown.advance(dt):
        remaining_start = max(0.001, 3 - countdown.elapsed)
      else:
        if not app_state.match_elapsed:
          dt = clock.step
        for _ in range(clock.ticks(dt)):
          if render_fps > FPS:
            last_positions = positions(app_state)
          step_local_match(app_state, pygame_mod, clock.step, sticks, mouse_canvas_pos, controllers)
          if app_state.state != "playing":
            break
        if fast_draw and last_positions and app_state.state == "playing":
          app_state.draw_positions = blend(
              last_positions, positions(app_state), max(0, clock.credit)
          )
        if app_state.match_elapsed < 0.4:
          remaining_start = 0
    elif app_state.online_client is not None:
      step_online_session(
          app_state,
          pygame_mod,
          dt,
          sticks,
          inputs,
          controllers,
          mouse_canvas_pos,
          assets.use_jp,
      )
      client = app_state.online_client
      ticks = getattr(client, "countdown_ticks", 0)
      if client and app_state.state == "playing" and ticks:
        match_id = getattr(client, "match_id", None)
        if countdown is None or prepared_ball != match_id:
          prepared_ball = match_id
          countdown = Countdown(prepare_match_lights(
              pygame_mod, app_state.ball, [app_state.p1, app_state.p2],
          ))
          _damage_number_font(pygame_mod)
        countdown.advance(dt)
        remaining_start = ticks / FPS
      elif client and countdown and 0 < app_state.match_elapsed < 0.4:
        remaining_start = 0
    elif app_state.state == "playing" and not app_state.show_help_in_game:
      if app_state.tutorial is None or app_state.tutorial.mode in ("active", "success", "comparison_active"):
        observe_tutorial(app_state)
        if app_state.tutorial is None or app_state.tutorial.mode in ("active", "success", "comparison_active"):
          if app_state.tutorial is not None:
            app_state.ball.zone_hold_time = [0.0, 0.0]
            prepare_tutorial_tick(app_state)
          step_local_match(app_state, pygame_mod, dt, sticks, mouse_canvas_pos, controllers)
          if app_state.tutorial is not None:
            advance_comparison(app_state, dt)
          advance_tutorial(app_state, assets, pygame_mod, dt)
          if app_state.tutorial is not None:
            recover_practice_health(app_state, dt)

    if app_state.state != "paused" and (
        app_state.online_client is not None or app_state.state != "playing"
    ):
      app_state.ball.advance_damage_popups(dt)

    updated = time.perf_counter()
    if app_state.ranking is not None:
      app_state.ranking.poll()
    if app_state.state != "ranking":
      draw_field(pygame_mod, screen, active_geom, app_state, assets)
    field_done = time.perf_counter()
    if app_state.state != "ranking":
      draw_hud(pygame_mod, screen, active_geom, app_state, assets, controllers)
    draw_overlay(pygame_mod, screen, active_geom, app_state, assets, controllers)
    if app_state.state in ("playing", "paused", "gameover"):
      draw_damage_popups(
          screen, app_state.ball, assets.font_l, active_geom, pygame_mod=pygame_mod,
          wind_popups=getattr(getattr(app_state, '_wind_spin_tracker', None), 'popup_flags', ()),
          haste_popups=getattr(getattr(app_state, '_haste_visual_tracker', None), 'popup_flags', ()),
          skill_popups=getattr(getattr(app_state, '_damage_skill_tracker', None), 'popup_styles', ()),
      )

    if remaining_start is not None and app_state.state == "playing":
      countdown.draw(pygame_mod, screen, assets.font_l, remaining_start)
    hud_done = time.perf_counter()
    display = pygame_mod.display.get_surface()
    if min(display.get_size()) > 0:
      presenter.draw(pygame_mod, screen, display)
      scaled = time.perf_counter()
      pygame_mod.display.flip()
      if local_play and app_state.match_elapsed > 0:
        previous = (frame, frame_started_at, input_done, updated, field_done,
                    hud_done, scaled, time.perf_counter())
    await asyncio.sleep(0)

  if app_state.ranking is not None:
    app_state.ranking.close()
  leave_online_session(app_state)
  pygame_mod.quit()
  if sys.platform != "emscripten":
    try:
      spikes.save(".local/frame_spikes.csv")
    except OSError:
      logging.warning("Could not save frame timings")
