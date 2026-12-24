import tempfile
import unittest
from pathlib import Path

from smash_demo.client.app.highlights import candidates
from smash_demo.client.app.mastery_store import MasteryStore


class HighlightTests(unittest.TestCase):
  def test_candidates_are_clamped_and_auto_clip_is_idempotent(self):
    events = [(10, 'break'), (10, 'break'), (190, 'perfect')]
    found = candidates(events, 200)
    self.assertEqual(found, [{'tick': 10, 'kind': 'break', 'start_tick': 0, 'end_tick': 190},
                             {'tick': 190, 'kind': 'perfect', 'start_tick': 0, 'end_tick': 199}])
    with tempfile.TemporaryDirectory() as folder:
      store = MasteryStore(Path(folder) / 'profile.sqlite3')
      try:
        store.create_profile('Player')
        match = store.begin_match('Power', 1, [], [])
        store.finish_match(match, True, 3, 1, active_seconds=3)
        store.add_highlights(match, found, auto_clip=True)
        store.add_highlights(match, found, auto_clip=True)
        self.assertEqual(len(store.highlights()), 2)
        self.assertEqual(len(store.clips()), 2)
        self.assertEqual(store.profile()['total'], 3)
      finally:
        store.close()
