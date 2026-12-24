import tempfile
import unittest
from pathlib import Path

from smash_demo.client.app.mastery_statistics import summarize
from smash_demo.client.app.mastery_store import MasteryStore
from smash_demo.client.app.mypage import history_page


class StatisticsTests(unittest.TestCase):
  def test_statistics_separate_characters_and_cpu_difficulties(self):
    with tempfile.TemporaryDirectory() as folder:
      store = MasteryStore(Path(folder) / 'profile.sqlite3')
      try:
        store.create_profile('Player')
        one = store.begin_match('Power', 1, ['A', 'B', 'Power'], ['C', 'D', 'E'])
        store.finish_match(one, True, 30, 4, active_seconds=30, stats={'perfect': True, 'breaks': 2})
        two = store.begin_match('Power', 2, ['A', 'C', 'Power'], ['C', 'D', 'E'])
        store.finish_match(two, False, 50, 5, active_seconds=50)
        three = store.begin_match('Speed', 5, ['A', 'B', 'Speed'], ['C', 'D', 'E'])
        store.finish_match(three, True, 60, 5, active_seconds=60)
        power = summarize(store, 'power')
        self.assertEqual((power['matches'], power['wins'], power['losses']), (2, 1, 1))
        self.assertEqual((power['perfects'], power['breaks'], power['fastest']), (1, 2, 30))
        self.assertEqual(power['cpu'][1]['wins'], 1)
        self.assertEqual(power['cpu'][2]['losses'], 1)
        self.assertEqual(len(power['teams']), 2)
        self.assertEqual(summarize(store)['matches'], 3)
      finally:
        store.close()

  def test_history_search_and_sort_cover_more_than_one_page(self):
    with tempfile.TemporaryDirectory() as folder:
      store = MasteryStore(Path(folder) / 'profile.sqlite3')
      try:
        store.create_profile('Player')
        result = '{"seconds":"10","delta":2}'
        for index in range(130):
          character = 'power' if index == 0 else 'speed'
          store.db.execute('INSERT INTO matches (id,started,finished,character,cpu_level,team,opponent,fee,points_before,rule_version,outcome,result) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                           (str(index), f'{index:04}', f'{index:04}', character, 1,
                            '[]', '[]', '0', '0', 1, 'win', result))
        rows, total = history_page(store, folder)
        self.assertEqual((len(rows), total), (100, 130))
        older, total = history_page(store, folder, 100)
        self.assertEqual(len(older), 30)
        filtered, total = history_page(store, folder, query='power')
        self.assertEqual(total, 1)
        self.assertEqual(filtered[0]['character'], 'power')
        _, total = history_page(store, folder, query='%')
        self.assertEqual(total, 0)
      finally:
        store.close()
