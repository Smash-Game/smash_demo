import tempfile
import unittest
import json
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pygame
from smash_demo.client.app.match_factory import create_match_entities
from smash_demo.client.app.mastery_store import MasteryStore
from smash_demo.client.app.replay import ReplayRecorder
from smash_demo.client.app.replay_exchange import export_clip, export_replay, import_clip, import_replay
from smash_demo.client.app.state import ClientAppState
from smash_demo.client.input import KeyConfig


class ReplayExchangeTests(unittest.TestCase):
  def test_export_and_import_do_not_change_local_rewards(self):
    with tempfile.TemporaryDirectory() as folder:
      root = Path(folder)
      source = MasteryStore(root / 'source.sqlite3')
      dest = MasteryStore(root / 'dest.sqlite3')
      try:
        source.create_profile('Source')
        dest.create_profile('Destination')
        app = ClientAppState(fixed_mode=True, p2_is_cpu=True)
        app.key_config = KeyConfig(pygame)
        assets = SimpleNamespace(p1_img=None, p2_img=None, ball_img=None, smash_ball_img=None)
        create_match_entities(pygame, app, assets)
        match = source.begin_match(app.teams[0][2], 3, app.teams[0], app.cpu_team)
        source.finish_match(match, True, 2, 1, active_seconds=2)
        path = root / 'source-replays'
        recorder = ReplayRecorder(match, {'version': 1, 'match_id': match, 'team': app.teams[0],
                                         'opponent': app.cpu_team, 'cpu_level': 3, 'tick_rate': 60}, path)
        for tick in range(3):
          app.match_elapsed = tick / 60
          recorder.capture(app)
        recorder.finish()
        recorder.thread.join(5)
        self.assertIsNone(recorder.failed)
        clip = source.create_clip(match, 0, 2, 'Shared clip', 'note')
        exported = export_replay(match, root / 'shared.smr', path)
        package = export_clip(source, clip, root / 'shared.smclip', path)
        imported = import_replay(dest, exported, root / 'dest-replays')
        self.assertEqual(imported, match)
        self.assertEqual(dest.profile()['total'], 0)
        self.assertEqual(dest.profile()['thanks'], 0)
        self.assertEqual(dest.history()[0]['outcome'], 'imported')
        new_clip = import_clip(dest, package, root / 'dest-replays')
        self.assertEqual(dest.clips()[0]['id'], new_clip)
        self.assertEqual(dest.clips()[0]['title'], 'Shared clip')
        self.assertEqual(dest.profile()['total'], 0)
        with self.assertRaises(FileExistsError):
          export_replay(match, exported, path)
      finally:
        source.close()
        dest.close()

  def test_invalid_clip_archive_does_not_change_profile(self):
    with tempfile.TemporaryDirectory() as folder:
      root = Path(folder)
      store = MasteryStore(root / 'profile.sqlite3')
      try:
        store.create_profile('Player')
        bad = root / 'bad.smclip'
        with zipfile.ZipFile(bad, 'w') as archive:
          archive.writestr('manifest.json', json.dumps([]))
          archive.writestr('replay.smr', b'not a replay')
        with self.assertRaises(ValueError):
          import_clip(store, bad, root / 'replays')
        self.assertEqual(store.profile()['total'], 0)
        self.assertEqual(store.history(), [])
      finally:
        store.close()


if __name__ == '__main__':
  unittest.main()
