import tempfile
import unittest
from pathlib import Path

from smash_demo.client.app.mastery_store import MasteryStore
from smash_demo.client.app.profile_exchange import export_profile, import_profile, inspect_profile


class ProfileExchangeTests(unittest.TestCase):
  def test_export_import_preserves_previous_profile_and_validates_confirmation(self):
    with tempfile.TemporaryDirectory() as folder:
      root = Path(folder)
      first = MasteryStore(root / 'first.sqlite3')
      second = MasteryStore(root / 'second.sqlite3')
      try:
        first.create_profile('First')
        second.create_profile('Second')
        match = first.begin_match('Power', 1, [], [])
        first.finish_match(match, True, 42, 1, active_seconds=42)
        exported = export_profile(first, root / 'shared.sqlite3')
        info = inspect_profile(exported)
        self.assertEqual((info['name'], info['matches']), ('First', 1))
        with self.assertRaisesRegex(ValueError, 'changed'):
          import_profile(second, exported, 'wrong digest')
        self.assertEqual(second.profile()['name'], 'Second')
        previous = import_profile(second, exported, info['sha256'])
        self.assertEqual(second.profile()['name'], 'First')
        self.assertEqual(second.profile()['total'], 42)
        self.assertEqual(inspect_profile(previous)['name'], 'Second')
        with self.assertRaises(FileExistsError):
          export_profile(first, exported)
      finally:
        first.close()
        second.close()

  def test_import_refuses_pending_match(self):
    with tempfile.TemporaryDirectory() as folder:
      root = Path(folder)
      store = MasteryStore(root / 'profile.sqlite3')
      try:
        store.create_profile('Player')
        exported = export_profile(store, root / 'shared.sqlite3')
        store.begin_match('Power', 1, [], [])
        with self.assertRaisesRegex(ValueError, 'pending'):
          import_profile(store, exported)
        self.assertIsNotNone(store.pending_match())
      finally:
        store.close()

  def test_import_migrates_previous_version_without_changing_export(self):
    with tempfile.TemporaryDirectory() as folder:
      root = Path(folder)
      source = MasteryStore(root / 'old.sqlite3')
      target = MasteryStore(root / 'new.sqlite3')
      try:
        source.create_profile('Old')
        target.create_profile('New')
        source.db.execute('DROP TABLE highlights')
        for column in ('cpu_fixed_count', 'player_selection', 'cpu_selection'):
          source.db.execute('ALTER TABLE matches DROP COLUMN ' + column)
        source.db.execute('PRAGMA user_version=3')
        path = export_profile(source, root / 'shared.sqlite3')
        info = inspect_profile(path)
        self.assertEqual(info['version'], 3)
        import_profile(target, path, info['sha256'])
        self.assertEqual(target.profile()['name'], 'Old')
        self.assertEqual(target.db.execute('PRAGMA user_version').fetchone()[0], 6)
        self.assertEqual(inspect_profile(path)['version'], 3)
      finally:
        source.close()
        target.close()
