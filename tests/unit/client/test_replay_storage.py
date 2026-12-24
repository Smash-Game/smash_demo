import tempfile
import unittest
import uuid
from pathlib import Path
import pygame

from smash_demo.client.app.mastery_store import MasteryStore
from smash_demo.client.app.replay_storage import cleanup, delete_replay, save_thumbnail, size_report


class ReplayStorageTests(unittest.TestCase):
  def test_thumbnail_is_saved_as_image(self):
    with tempfile.TemporaryDirectory() as folder:
      surface = pygame.Surface((640, 360))
      surface.fill((20, 30, 40))
      path = save_thumbnail(pygame, surface, folder, str(uuid.uuid4()))
      self.assertEqual(pygame.image.load(str(path)).get_size(), (160, 90))

  def test_cleanup_preserves_favorites_clips_and_history(self):
    with tempfile.TemporaryDirectory() as folder:
      root = Path(folder) / 'replays'
      root.mkdir()
      store = MasteryStore(Path(folder) / 'profile.sqlite3')
      try:
        store.create_profile('Player')
        matches = []
        for character in ('Power', 'Speed', 'Giant'):
          match = store.begin_match(character, 1, [], [])
          store.finish_match(match, True, 1, 1, active_seconds=1)
          (root / (match + '.smr')).write_bytes(b'x' * 100)
          matches.append(match)
        store.update_replay_metadata(matches[0], favorite=True)
        store.create_clip(matches[1], 0, 1, 'clip')
        result = cleanup(store, 0, root)
        self.assertEqual(result['removed'], [matches[2]])
        self.assertTrue(result['over_limit'])
        self.assertEqual(size_report(store, root)['replay_count'], 2)
        self.assertEqual(len(store.history()), 3)
        self.assertEqual(store.profile()['total'], 3)
        with self.assertRaises(ValueError):
          delete_replay(store, matches[1], root=root)
        delete_replay(store, matches[1], confirm_clips=True, root=root)
        self.assertEqual(len(store.clips()), 1)
        self.assertEqual(store.profile()['total'], 3)
      finally:
        store.close()
