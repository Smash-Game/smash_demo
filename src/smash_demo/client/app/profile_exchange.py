"""明示的な確認の後にプロフィールDBをローカルで交換する。"""
import os
import hashlib
import json
import math
import shutil
import sqlite3
import uuid
from pathlib import Path

from .mastery_backup import _check
from .mastery_store import MasteryStore, SCHEMA_VERSION

MAX_PROFILE_BYTES = 512 * 1024 * 1024
TABLES = {'profile', 'characters', 'matches', 'titles', 'clips', 'replay_metadata', 'local_settings', 'highlights'}
TABLES_BY_VERSION = {
    1: {'profile', 'characters', 'matches', 'titles'},
    2: {'profile', 'characters', 'matches', 'titles', 'clips'},
    3: TABLES - {'highlights'},
    4: TABLES,
    5: TABLES,
    6: TABLES,
}


def inspect_profile(source):
  source = Path(source)
  if not source.is_file() or not 0 < source.stat().st_size <= MAX_PROFILE_BYTES:
    raise ValueError('invalid profile file size')
  db = sqlite3.connect(source.resolve().as_uri() + '?mode=ro', uri=True)
  db.row_factory = sqlite3.Row
  try:
    _check(db)
    version = db.execute('PRAGMA user_version').fetchone()[0]
    if version not in TABLES_BY_VERSION or version > SCHEMA_VERSION:
      raise ValueError('unsupported profile version')
    objects = list(db.execute("SELECT type, name FROM sqlite_master WHERE type IN ('table', 'view', 'trigger')"))
    if any(row['type'] != 'table' or row['name'] not in TABLES for row in objects):
      raise ValueError('profile contains unsupported database objects')
    if {row['name'] for row in objects} != TABLES_BY_VERSION[version]:
      raise ValueError('profile is missing required tables')
    if db.execute('PRAGMA foreign_key_check').fetchone():
      raise ValueError('profile has invalid references')
    required_columns = {
        'profile': {'id', 'name', 'created', 'last_played', 'thanks', 'best_total', 'best_pr', 'title'},
        'characters': {'id', 'points', 'best_points', 'best_mr', 'streak', 'best_streak'},
        'matches': {'id', 'started', 'finished', 'character', 'cpu_level', 'team', 'opponent', 'fee',
                    'points_before', 'rule_version', 'outcome', 'result'},
        'titles': {'id', 'unlocked'},
        'clips': {'id', 'match_id', 'start_tick', 'end_tick', 'title', 'note', 'created', 'favorite'},
        'replay_metadata': {'match_id', 'title', 'note', 'favorite'},
        'local_settings': {'key', 'value'},
        'highlights': {'id', 'match_id', 'tick', 'kind', 'start_tick', 'end_tick', 'created'},
    }
    if version >= 6:
      required_columns['matches'] |= {'cpu_fixed_count', 'player_selection', 'cpu_selection'}
    for table in TABLES_BY_VERSION[version]:
      columns = {column['name'] for column in db.execute('PRAGMA table_info(' + table + ')')}
      if columns != required_columns[table]:
        raise ValueError('unsupported profile table schema')
    rows = db.execute('SELECT id, name, thanks, best_total, best_pr FROM profile').fetchall()
    if len(rows) != 1 or not isinstance(rows[0]['name'], str) or not 1 <= len(rows[0]['name']) <= 24:
      raise ValueError('invalid profile identity')
    uuid.UUID(rows[0]['id'])
    if any(int(rows[0][key]) < 0 for key in ('thanks', 'best_total', 'best_pr')):
      raise ValueError('invalid profile counters')
    for row in db.execute('SELECT * FROM characters'):
      if (not isinstance(row['id'], str) or not 1 <= len(row['id']) <= 100 or
          any(int(row[key]) < 0 for key in ('points', 'best_points', 'best_mr', 'streak', 'best_streak'))):
        raise ValueError('invalid character data')
    for row in db.execute('SELECT id, character, cpu_level, team, opponent, fee, points_before, finished, outcome, result FROM matches'):
      uuid.UUID(row['id'])
      if (not isinstance(row['character'], str) or len(row['character']) > 100 or
          type(row['cpu_level']) is not int or not 1 <= row['cpu_level'] <= 5 or
          int(row['fee']) < 0 or int(row['points_before']) < 0):
        raise ValueError('invalid match metadata')
      for key in ('team', 'opponent'):
        team = json.loads(row[key])
        if not isinstance(team, list) or len(team) > 4 or any(not isinstance(name, str) or len(name) > 100 for name in team):
          raise ValueError('invalid team metadata')
      if row['finished'] is not None:
        result = json.loads(row['result'])
        if (row['outcome'] not in ('win', 'loss', 'abandoned', 'imported', 'casual', 'casual_abandoned') or not isinstance(result, dict)
            or not {'seconds', 'delta', 'thanks', 'glv'}.issubset(result)):
          raise ValueError('invalid match result')
        seconds = float(result['seconds'])
        if (not math.isfinite(seconds) or not 0 <= seconds <= 1e12
            or type(result['delta']) is not int or type(result['thanks']) is not int
            or result['thanks'] < 0 or type(result['glv']) is not int or result['glv'] < 0):
          raise ValueError('invalid match result values')
    if version >= 6:
      for row in db.execute('SELECT cpu_fixed_count, player_selection, cpu_selection FROM matches'):
        if type(row['cpu_fixed_count']) is not int or not 0 <= row['cpu_fixed_count'] <= 3:
          raise ValueError('invalid CPU selection count')
        for key in ('player_selection', 'cpu_selection'):
          selected = json.loads(row[key])
          if not isinstance(selected, list) or len(selected) > 3 or any(not isinstance(name, str) or len(name) > 100 for name in selected):
            raise ValueError('invalid saved selection')
    if version >= 2:
      for row in db.execute('SELECT start_tick, end_tick, title, note FROM clips'):
        if (type(row['start_tick']) is not int or type(row['end_tick']) is not int
            or row['start_tick'] < 0 or row['end_tick'] <= row['start_tick']
            or not isinstance(row['title'], str) or not row['title'] or len(row['title']) > 100
            or not isinstance(row['note'], str) or len(row['note']) > 2000):
          raise ValueError('invalid clip metadata')
    with source.open('rb') as stream:
      digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    return {'id': rows[0]['id'], 'name': rows[0]['name'], 'sha256': digest, 'version': version,
            'matches': db.execute('SELECT COUNT(*) FROM matches').fetchone()[0]}
  except (sqlite3.Error, TypeError, KeyError, OverflowError) as exc:
    raise ValueError('invalid profile file') from exc
  finally:
    db.close()


def export_profile(store, destination):
  destination = Path(destination)
  destination.parent.mkdir(parents=True, exist_ok=True)
  # Exclusive creation prevents accidentally overwriting an earlier export.
  with destination.open('xb'):
    pass
  try:
    target = sqlite3.connect(destination)
    try:
      store.db.backup(target)
      _check(target)
    finally:
      target.close()
    inspect_profile(destination)
  except Exception:
    destination.unlink(missing_ok=True)
    raise
  return destination


def import_profile(store, source, expected_digest=None):
  """呼び出し元で上書き確認を済ませ、元DBを別名で保存してから置き換える。"""
  source = Path(source)
  details = inspect_profile(source)
  if expected_digest and details['sha256'] != expected_digest:
    raise ValueError('profile changed after confirmation')
  if store.pending_match() is not None:
    raise ValueError('finish or recover the pending match before importing')
  path = store.path
  preserved = path.with_name(path.name + '.before-import-' + uuid.uuid4().hex)
  temp = path.with_name(path.name + '.import-' + uuid.uuid4().hex)
  export_profile(store, preserved)
  try:
    shutil.copyfile(source, temp)
    staged = inspect_profile(temp)
    if staged['sha256'] != details['sha256']:
      raise ValueError('profile changed while copying')
    migrated = MasteryStore(temp)
    migrated.close()
    inspect_profile(temp)
    with temp.open('rb+') as stream:
      os.fsync(stream.fileno())
    store.db.close()
    replaced = False
    try:
      os.replace(temp, path)
      replaced = True
      replacement = MasteryStore(path)
    except Exception:
      # Restore from the verified pre-import snapshot if replacement fails.
      if replaced:
        shutil.copyfile(preserved, temp)
        os.replace(temp, path)
      replacement = MasteryStore(path)
      store.db = replacement.db
      store.recovered_from = replacement.recovered_from
      store.backup_error = replacement.backup_error
      raise
    store.db = replacement.db
    store.recovered_from = replacement.recovered_from
    store.backup_error = replacement.backup_error
    store._backup()
    return preserved
  finally:
    temp.unlink(missing_ok=True)
