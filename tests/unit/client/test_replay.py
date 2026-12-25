import tempfile
import unittest
import uuid
from pathlib import Path
from types import SimpleNamespace

import pygame

from smash_demo.client.app.match_factory import create_match_entities
from smash_demo.client.app.replay import ReplayRecorder, adjust_clip_marker, advance, control, load_replay, recover_incomplete, seek, start_clip, start_playback
from smash_demo.client.app.state import ClientAppState
from smash_demo.client.app.mastery_store import MasteryStore
from smash_demo.client.input import KeyConfig


class ReplayTests(unittest.TestCase):
  def test_local_custom_result_menu_offers_replay_and_clip_actions(self):
    from smash_demo.client.app.casual_replay import finish
    from smash_demo.client.app.scenes.actions import activate_gameover_choice, start_after_setup
    from smash_demo.client.app.scenes.keyboard import handle_keydown
    from smash_demo.client.presentation.ui.system_overlays import _draw_gameover

    class FontCapture:
      def __init__(self, font):
        self.font, self.labels = font, []

      def render(self, value, *args):
        self.labels.append(value)
        return self.font.render(value, *args)

    with tempfile.TemporaryDirectory() as folder:
      store = MasteryStore(Path(folder) / 'profile.sqlite3')
      store.create_profile('Player')
      pygame.font.init()
      font = FontCapture(pygame.font.Font(None, 24))
      assets = SimpleNamespace(p1_img=None, p2_img=None, ball_img=None, smash_ball_img=None,
                               font_l=font, font_m=font, font_s=font, use_jp=False)
      app = ClientAppState(fixed_mode=True, mastery_store=store, menu_stage='local')
      app.local_levels['fixed'] = [0, 4]
      app.replay_root = Path(folder) / 'replays'
      start_after_setup(app, pygame, assets)
      recorder = app.replay_recorder
      for tick in range(3):
        app.match_elapsed = tick / 60
        recorder.capture(app)
      finish(app, 1)
      recorder.thread.join(5)
      app.state, app.winner = 'gameover', '1P WIN!'
      self.assertEqual(load_replay(app.replay_root / (recorder.match_id + '.smr'))[0]['cpu_level'], 4)
      screen = pygame.Surface((app.geometry.width, app.geometry.height))
      _draw_gameover(pygame, screen, app.geometry, app, assets, None)
      self.assertTrue({'Rematch', 'Change team', 'My page', 'Play replay', 'Toggle favorite', 'Create clip'} <= set(font.labels))
      for _ in range(5):
        handle_keydown(app, SimpleNamespace(key=pygame.K_DOWN), pygame, assets, SimpleNamespace(auto_assign=True, assignments=[None, None]), False)
      self.assertEqual(app.gameover_selection, 5)
      app.gameover_selection = 4
      activate_gameover_choice(app, assets, pygame)
      self.assertEqual(store.replay_metadata(recorder.match_id)['favorite'], 1)
      app.gameover_selection = 5
      activate_gameover_choice(app, assets, pygame)
      self.assertEqual(app.state, 'replay')
      self.assertEqual(app.replay_playback['match_id'], recorder.match_id)
      control(app, 'clip')
      seek(app, 1)
      control(app, 'clip')
      control(app, 'clip')
      self.assertEqual(store.clips()[0]['match_id'], recorder.match_id)
      store.close()

  def test_local_fixed_interruption_is_registered_and_playable(self):
    from smash_demo.client.app.scenes.actions import back_to_title, start_after_setup
    from smash_demo.client.app.mypage import snapshot

    with tempfile.TemporaryDirectory() as folder:
      store = MasteryStore(Path(folder) / 'profile.sqlite3')
      store.create_profile('Player')
      assets = SimpleNamespace(p1_img=None, p2_img=None, ball_img=None, smash_ball_img=None)
      app = ClientAppState(fixed_mode=True, p2_is_cpu=True, mastery_store=store)
      app.replay_root = Path(folder) / 'replays'
      start_after_setup(app, pygame, assets)
      recorder = app.replay_recorder
      app.match_elapsed = 1 / 60
      recorder.capture(app)
      back_to_title(app)
      recorder.thread.join(5)
      row = snapshot(store, app.replay_root)['history'][0]
      self.assertEqual(row['outcome'], 'casual_abandoned')
      self.assertTrue(row['has_replay'])
      start_playback(app, row['id'], pygame, assets)
      self.assertFalse(app.replay_playback['complete'])
      store.close()

  def test_local_fixed_recordings_appear_in_history_and_support_clips(self):
    from smash_demo.client.app.casual_replay import finish, start
    from smash_demo.client.app.mastery_statistics import summarize
    from smash_demo.client.app.mypage import snapshot
    from smash_demo.client.app.profile_exchange import inspect_profile

    for cpu in (True, False):
      with self.subTest(cpu=cpu), tempfile.TemporaryDirectory() as folder:
        store = MasteryStore(Path(folder) / 'profile.sqlite3')
        store.create_profile('Player')
        assets = SimpleNamespace(p1_img=None, p2_img=None, ball_img=None, smash_ball_img=None)
        app = ClientAppState(fixed_mode=True, p2_is_cpu=cpu, mastery_store=store)
        app.replay_root = Path(folder) / 'replays'
        create_match_entities(pygame, app, assets)
        start(app)
        recorder = app.replay_recorder
        match_id = recorder.match_id
        for tick in range(3):
          app.match_elapsed = tick / 60
          recorder.capture(app)
        finish(app, 1)
        recorder.thread.join(5)
        self.assertIsNone(recorder.failed)
        page = snapshot(store, app.replay_root)
        self.assertEqual(page['overall_matches'], 0)
        self.assertEqual(summarize(store)['matches'], 0)
        self.assertEqual(page['history'][0]['id'], match_id)
        self.assertTrue(page['history'][0]['has_replay'])
        self.assertEqual(page['history'][0]['result']['opponent_cpu'], cpu)
        self.assertEqual(inspect_profile(store.path)['matches'], 1)
        start_playback(app, match_id, pygame, assets)
        control(app, 'clip')
        seek(app, 1)
        control(app, 'clip')
        control(app, 'clip')
        self.assertEqual(store.clips()[0]['match_id'], match_id)
        store.close()

  def test_damage_popups_render_from_recorded_frames_in_replays_and_clips(self):
    from smash_demo.client.app.runner import _draw_match_damage_popups

    with tempfile.TemporaryDirectory() as folder:
      pygame.font.init()
      assets = SimpleNamespace(p1_img=None, p2_img=None, ball_img=None, smash_ball_img=None,
                               font_l=pygame.font.Font(None, 24))
      app = ClientAppState(fixed_mode=True, p2_is_cpu=True)
      app.key_config = KeyConfig(pygame)
      app.replay_root = Path(folder)
      create_match_entities(pygame, app, assets)
      metadata = {'version': 1, 'match_id': 'damage', 'team': app.teams[0],
                  'opponent': app.cpu_team, 'cpu_level': app.cpu_level, 'tick_rate': 60}
      recorder = ReplayRecorder('damage', metadata, folder)
      popup = [500.0, 300.0, 37, 0.2]
      for tick, popups in enumerate(([], [popup], [])):
        app.ball.damage_popups = popups
        app.match_elapsed = tick / 60
        recorder.capture(app)
      recorder.finish()
      recorder.thread.join(timeout=5)
      self.assertFalse(recorder.thread.is_alive())
      self.assertIsNone(recorder.failed)

      def render():
        screen = pygame.Surface((app.geometry.width, app.geometry.height), pygame.SRCALPHA)
        _draw_match_damage_popups(pygame, screen, app.geometry, app, assets)
        return screen

      start_playback(app, 'damage', pygame, assets)
      self.assertEqual(render().get_bounding_rect().size, (0, 0))
      control(app, 'step')
      self.assertEqual(app.ball.damage_popups, [popup])
      app.replay_playback['show_hud'] = False
      first = render()
      self.assertGreater(first.get_bounding_rect().width, 0)
      advance(app, 1)
      self.assertEqual(pygame.image.tobytes(first, 'RGBA'), pygame.image.tobytes(render(), 'RGBA'))
      seek(app, 1)
      self.assertEqual(render().get_bounding_rect().size, (0, 0))

      start_clip(app, {'match_id': 'damage', 'start_tick': 1, 'end_tick': 2}, pygame, assets)
      self.assertEqual(app.ball.damage_popups, [popup])
      self.assertGreater(render().get_bounding_rect().width, 0)
      control(app, 'step')
      self.assertEqual(render().get_bounding_rect().size, (0, 0))

  def test_snapshot_roundtrip_and_playback_do_not_settle_rewards(self):
    with tempfile.TemporaryDirectory() as folder:
      assets = SimpleNamespace(p1_img=None, p2_img=None, ball_img=None, smash_ball_img=None)
      app = ClientAppState(fixed_mode=True, p2_is_cpu=True)
      app.key_config = KeyConfig(pygame)
      app.replay_root = Path(folder)
      create_match_entities(pygame, app, assets)
      metadata = {'version': 1, 'match_id': 'example', 'team': app.teams[0],
                  'opponent': app.cpu_team, 'cpu_level': app.cpu_level, 'tick_rate': 60}
      recorder = ReplayRecorder('example', metadata, folder)
      app.ball.x = 500.125
      app.ball.spin_distance = 125.5
      app.ball.rub_speed.multiplier = 1.25
      app.p1.hp = 75
      app.p1.stamina_regen_delay = 1.75
      app.match_elapsed = 1 / 60
      recorder.capture(app)
      app.ball.x = 510.25
      app.p1.hp = 60
      app.p1.break_timer = 2
      app.replay_edges = [[0], []]
      app.match_elapsed = 2 / 60
      recorder.capture(app)
      recorder.finish()
      recorder.thread.join(timeout=5)
      self.assertFalse(recorder.thread.is_alive())
      self.assertIsNone(recorder.failed)
      header, frames, complete = load_replay(Path(folder) / 'example.smr')
      self.assertTrue(complete)
      self.assertEqual(header['match_id'], 'example')
      self.assertEqual(len(frames), 2)
      self.assertIn(['damage', 1], frames[1]['events'])
      self.assertIn(['break', 1], frames[1]['events'])
      self.assertEqual(frames[1]['input_edges'], [[0], []])
      start_playback(app, 'example', pygame, assets)
      self.assertEqual(app.state, 'replay')
      self.assertEqual(app.ball.x, 500.125)
      self.assertEqual(app.p1.hp, 75)
      self.assertEqual(app.ball.spin_distance, 125.5)
      self.assertEqual(app.ball.rub_speed.multiplier, 1.25)
      self.assertEqual(app.p1.stamina_regen_delay, 1.75)
      control(app, 'step')
      self.assertEqual(app.ball.x, 510.25)
      self.assertEqual(app.p1.hp, 60)
      seek(app, 0)
      self.assertEqual(app.ball.x, 500.125)
      control(app, 'inputs')
      self.assertTrue(app.replay_playback['show_inputs'])
      control(app, 'details')
      control(app, 'trajectory')
      control(app, 'filter')
      from smash_demo.client.presentation.menu_renderer import draw_overlay
      pygame.font.init()
      font = pygame.font.Font(None, 24)
      assets.font_s = assets.font_m = assets.font_l = font
      assets.use_jp = False
      screen = pygame.Surface((app.geometry.width, app.geometry.height))
      draw_overlay(pygame, screen, app.geometry, app, assets, None)
      self.assertIsNone(app.rating_match_id)

  def test_corrupt_file_is_rejected(self):
    with tempfile.TemporaryDirectory() as folder:
      path = Path(folder) / 'bad.smr'
      path.write_bytes(b'SMR1broken')
      with self.assertRaises(ValueError):
        load_replay(path)

  def test_interrupted_stream_recovers_only_available_frames(self):
    with tempfile.TemporaryDirectory() as folder:
      match = str(uuid.uuid4())
      assets = SimpleNamespace(p1_img=None, p2_img=None, ball_img=None, smash_ball_img=None)
      app = ClientAppState(fixed_mode=True, p2_is_cpu=True)
      app.key_config = KeyConfig(pygame)
      create_match_entities(pygame, app, assets)
      metadata = {'version': 1, 'match_id': match, 'team': app.teams[0],
                  'opponent': app.cpu_team, 'cpu_level': app.cpu_level, 'tick_rate': 60}
      recorder = ReplayRecorder(match, metadata, folder)
      for tick in range(130):
        app.match_elapsed = tick / 60
        recorder.capture(app)
      recorder.finish()
      recorder.thread.join(5)
      complete = Path(folder) / (match + '.smr')
      partial = Path(folder) / (match + '.tmp')
      partial.write_bytes(complete.read_bytes()[:-8])
      complete.unlink()
      self.assertTrue(recover_incomplete(match, folder))
      _, frames, finished = load_replay(complete)
      self.assertFalse(finished)
      self.assertEqual(len(frames), 130)
      self.assertTrue(partial.exists())

  def test_high_speed_spin_and_teleport_states_roundtrip_exactly(self):
    with tempfile.TemporaryDirectory() as folder:
      match = str(uuid.uuid4())
      assets = SimpleNamespace(p1_img=None, p2_img=None, ball_img=None, smash_ball_img=None)
      app = ClientAppState(fixed_mode=True, p2_is_cpu=True)
      app.key_config = KeyConfig(pygame)
      app.replay_root = Path(folder)
      create_match_entities(pygame, app, assets)
      metadata = {'version': 1, 'match_id': match, 'team': app.teams[0],
                  'opponent': app.cpu_team, 'cpu_level': app.cpu_level, 'tick_rate': 60}
      recorder = ReplayRecorder(match, metadata, folder)
      expected = []
      for tick in range(80):
        app.ball.x = 450.125 + tick * 2.9375
        app.ball.vx = (-1 if tick >= 40 else 1) * 2000.125
        app.ball.curve_rate = tick / 137
        app.p1.x = 200 if tick < 40 else 600
        app.match_elapsed = tick / 60
        expected.append((app.ball.x, app.ball.vx, app.ball.curve_rate, app.p1.x))
        recorder.capture(app)
      recorder.finish()
      recorder.thread.join(5)
      start_playback(app, match, pygame, assets)
      for tick in (0, 39, 40, 79):
        seek(app, tick / 79)
        self.assertEqual((app.ball.x, app.ball.vx, app.ball.curve_rate, app.p1.x), expected[tick])

  def test_clip_references_original_replay_and_plays_only_range(self):
    with tempfile.TemporaryDirectory() as folder:
      assets = SimpleNamespace(p1_img=None, p2_img=None, ball_img=None, smash_ball_img=None)
      store = MasteryStore(Path(folder) / 'store.sqlite3')
      store.create_profile('Player')
      app = ClientAppState(fixed_mode=True, p2_is_cpu=True, mastery_store=store)
      app.key_config = KeyConfig(pygame)
      app.replay_root = Path(folder)
      create_match_entities(pygame, app, assets)
      match = store.begin_match(app.teams[0][2], 3, app.teams[0], app.cpu_team)
      store.finish_match(match, True, 1, 1, active_seconds=1)
      before = store.profile()['total']
      recorder = ReplayRecorder(match, {'version': 1, 'match_id': match, 'team': app.teams[0],
                                        'opponent': app.cpu_team, 'cpu_level': 3, 'tick_rate': 60}, folder)
      for index in range(3):
        app.ball.x = 500 + index
        app.match_elapsed = index / 60
        recorder.capture(app)
      recorder.finish()
      recorder.thread.join(timeout=5)
      start_playback(app, match, pygame, assets)
      control(app, 'clip')
      control(app, 'step')
      control(app, 'clip')
      self.assertEqual(app.replay_playback['clip_end'], 1)
      adjust_clip_marker(app, 'end', 1)
      self.assertEqual(app.replay_playback['clip_end'], 2)
      control(app, 'preview')
      advance(app, 1)
      self.assertEqual(app.replay_playback['index'], 2)
      self.assertTrue(app.replay_playback['paused'])
      adjust_clip_marker(app, 'end', 0.5)
      control(app, 'clip')
      clip = store.clips()[0]
      self.assertEqual((clip['start_tick'], clip['end_tick']), (0, 1))
      store.update_clip(clip['id'], title='Edited', note='Interesting moment', start_tick=1, end_tick=2)
      clip = store.clips()[0]
      self.assertEqual((clip['title'], clip['note']), ('Edited', 'Interesting moment'))
      start_clip(app, clip, pygame, assets)
      control(app, 'right')
      self.assertEqual(app.replay_playback['index'], 2)
      self.assertEqual(store.profile()['total'], before)
      store.delete_clip(clip['id'])
      self.assertTrue((Path(folder) / (match + '.smr')).exists())
      store.close()
