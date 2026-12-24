import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from smash_demo.client.app.mastery_store import MasteryStore


class MasteryStoreTests(unittest.TestCase):
  def setUp(self):
    self.temp = tempfile.TemporaryDirectory()
    self.path = Path(self.temp.name) / 'mastery.sqlite3'
    self.store = MasteryStore(self.path)
    self.store.create_profile('Player')

  def tearDown(self):
    self.store.close()
    self.temp.cleanup()

  def test_settlement_is_atomic_and_idempotent_after_restart(self):
    match = self.store.begin_match('Power', 5, ['Power', 'Speed', 'Haste'], ['Giant', 'Drinker', 'Booom'])
    result = self.store.finish_match(match, True, 60, 5, active_seconds=45)
    self.assertEqual((result['gross'], result['thanks']), (2400, 45))
    self.store.rename('New Name')
    self.store.close()
    self.store = MasteryStore(self.path)
    self.assertEqual(self.store.finish_match(match, True, 60, 5, active_seconds=45), result)
    self.assertEqual(self.store.profile()['thanks'], 45)
    self.assertEqual(self.store.profile()['total'], 2400)
    self.assertEqual(self.store.profile()['name'], 'New Name')
    self.assertEqual(len(self.store.history()), 1)

  def test_pending_match_and_abandonment(self):
    first = self.store.begin_match('Power', 5, [], [])
    self.assertEqual(self.store.pending_match()['id'], first)
    with self.assertRaises(Exception):
      self.store.begin_match('Speed', 5, [], [])
    result = self.store.finish_match(first, True, 30, 1, active_seconds=20, abandoned=True)
    self.assertEqual((result['won'], result['thanks']), (False, 0))
    self.assertIsNone(self.store.pending_match())
    self.assertEqual(self.store.character('Power')['streak'], 0)

  def test_failed_settlement_rolls_back(self):
    match = self.store.begin_match('Power', 3, [], [])
    with self.assertRaises(ValueError):
      self.store.finish_match(match, True, 10, 1, active_seconds=11)
    self.assertEqual(self.store.pending_match()['id'], match)
    self.assertEqual(self.store.profile()['total'], 0)
    self.assertEqual(self.store.history(), [])

  def test_existing_character_name_is_migrated_to_stable_id(self):
    match = self.store.begin_match('Power', 1, [], [])
    self.store.finish_match(match, True, 10, 1, active_seconds=10)
    self.store.db.execute("UPDATE characters SET id='Power' WHERE id='power'")
    self.store.db.execute("UPDATE matches SET character='Power' WHERE character='power'")
    self.store.close()
    self.store = MasteryStore(self.path)
    self.assertEqual(self.store.character('Power')['id'], 'power')
    self.assertEqual(self.store.character('power')['points'], 10)
    self.assertEqual(self.store.history()[0]['character'], 'power')

  def test_corrupt_database_is_preserved_and_restored_from_backup(self):
    match = self.store.begin_match('Power', 1, [], [])
    self.store.finish_match(match, True, 10, 1, active_seconds=10)
    self.store.close()
    self.path.write_bytes(b'corrupted data')
    self.store = MasteryStore(self.path)
    self.assertEqual(self.store.profile()['total'], 10)
    self.assertEqual(self.store.profile()['thanks'], 10)
    self.assertEqual(self.store.recovered_from.read_bytes(), b'corrupted data')
    self.assertEqual(len(self.store.history()), 1)

  def test_backup_failure_does_not_undo_or_repeat_settlement(self):
    match = self.store.begin_match('Power', 1, [], [])
    with patch('smash_demo.client.app.mastery_store.save_backup', side_effect=OSError('disk full')):
      result = self.store.finish_match(match, True, 10, 1, active_seconds=10)
    self.assertEqual(result['delta'], 10)
    self.assertEqual(self.store.profile()['total'], 10)
    self.assertEqual(self.store.backup_error, 'disk full')
    self.assertEqual(self.store.finish_match(match, True, 10, 1, active_seconds=10), result)
    self.assertEqual(self.store.profile()['total'], 10)

  def test_corrupt_database_without_backup_is_not_reset(self):
    self.store.close()
    self.path.write_bytes(b'broken profile')
    Path(str(self.path) + '.bak').unlink()
    with self.assertRaisesRegex(ValueError, 'corrupt'):
      MasteryStore(self.path)
    self.assertEqual(self.path.read_bytes(), b'broken profile')
    self.store = SimpleClosedStore()

  def test_mr100_title_survives_demotion(self):
    self.store.db.execute("INSERT INTO characters VALUES ('power', '989900', '989900', '99', '0', '0')")
    match = self.store.begin_match('Power', 1, [], [])
    result = self.store.finish_match(match, True, 300, 1, active_seconds=300)
    self.assertEqual(result['mr_after'], 100)
    self.assertEqual(self.store.titles()[0]['id'], 'mr100:power')
    self.store.equip_title('mr100:power')
    next_match = self.store.begin_match('Power', 1, [], [])
    loss = self.store.finish_match(next_match, False, 10, 1, active_seconds=10)
    self.assertEqual(loss['mr_after'], 99)
    self.assertEqual(self.store.profile()['title'], 'mr100:power')
    self.assertEqual(len(self.store.titles()), 1)

  def test_cpu_selection_and_penalty_survive_restart_and_are_idempotent(self):
    match = self.store.begin_match('Power', 5, ['Speed', 'Giant', 'Power'], ['Giant', 'Speed', 'Haste'],
                                   cpu_fixed_count=2, player_selection=['Random', 'Giant', 'Power'],
                                   cpu_selection=['Giant', 'Random', 'Haste'])
    self.store.close()
    self.store = MasteryStore(self.path)
    pending = self.store.pending_match()
    self.assertEqual(pending['cpu_fixed_count'], 2)
    self.assertIn('Random', pending['cpu_selection'])
    result = self.store.finish_match(match, True, 100, 3, active_seconds=100)
    self.assertEqual((result['gross'], result['delta'], result['cpu_fixed_count']), (1600, 1600, 2))
    self.assertEqual(self.store.finish_match(match, True, 100, 3, active_seconds=100), result)
    self.assertEqual(self.store.profile()['total'], 1600)

  def test_previous_rule_pending_match_keeps_old_reward_after_upgrade(self):
    match = self.store.begin_match('Power', 5, [], [])
    self.store.db.execute('UPDATE matches SET rule_version=1 WHERE id=?', (match,))
    for column in ('cpu_fixed_count', 'player_selection', 'cpu_selection'):
      self.store.db.execute('ALTER TABLE matches DROP COLUMN ' + column)
    self.store.db.execute('PRAGMA user_version=5')
    self.store.close()
    self.store = MasteryStore(self.path)
    pending = self.store.pending_match()
    self.assertEqual((pending['rule_version'], pending['cpu_fixed_count']), (1, 0))
    self.assertEqual(self.store.finish_match(match, True, 100, 3, active_seconds=100)['gross'], 2000)


class SimpleClosedStore:
  def close(self):
    pass


if __name__ == '__main__':
  unittest.main()
