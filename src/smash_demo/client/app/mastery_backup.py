"""SQLiteの整合性確認、アトミックなバックアップおよび破損時復元。"""
import logging
import os
import shutil
import sqlite3
import uuid
from pathlib import Path

logger = logging.getLogger(__name__)


class DataCorruptionError(ValueError):
  """保存データを読み込めず、安全なバックアップも見つからない。"""


def backup_path(path):
  return Path(str(path) + '.bak')


def _check(db):
  result = db.execute('PRAGMA quick_check(1)').fetchone()
  if not result or result[0] != 'ok':
    raise DataCorruptionError('SQLite integrity check failed')


def _validate_backup(path):
  if not path.is_file() or path.stat().st_size == 0:
    raise DataCorruptionError('No usable profile backup')
  db = sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)
  try:
    _check(db)
    if db.execute('PRAGMA user_version').fetchone()[0] not in (1, 2, 3, 4, 5, 6):
      raise DataCorruptionError('Unsupported profile backup version')
    # Prevent treating an unrelated healthy SQLite database as a backup.
    for table in ('profile', 'characters', 'matches', 'titles'):
      if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone():
        raise DataCorruptionError('Backup is missing required tables')
  finally:
    db.close()


def open_checked(path):
  """破損時は元ファイルを残し、検証済みバックアップがある場合だけ復元する。"""
  path = Path(path)
  existed = path.exists()
  empty = existed and path.stat().st_size == 0
  db = sqlite3.connect(path, timeout=10, isolation_level=None)
  try:
    if empty:
      raise DataCorruptionError('Existing profile database is empty')
    _check(db)
    if existed and db.execute('PRAGMA user_version').fetchone()[0] == 0:
      raise DataCorruptionError('Existing profile database has no recognized schema')
    return db, None
  except (sqlite3.DatabaseError, DataCorruptionError) as exc:
    db.close()
    code = getattr(exc, 'sqlite_errorcode', None)
    if isinstance(exc, sqlite3.DatabaseError) and code not in (sqlite3.SQLITE_CORRUPT, sqlite3.SQLITE_NOTADB):
      raise
    backup = backup_path(path)
    try:
      _validate_backup(backup)
      temp = path.with_name(path.name + '.restore-' + uuid.uuid4().hex)
      try:
        if any(Path(str(path) + suffix).exists() for suffix in ('-journal', '-wal', '-shm')):
          raise DataCorruptionError('SQLite journal files require manual recovery')
        shutil.copyfile(backup, temp)
        with temp.open('rb+') as stream:
          os.fsync(stream.fileno())
        preserved = path.with_name(path.name + '.corrupt-' + uuid.uuid4().hex)
        shutil.copy2(path, preserved)
        os.replace(temp, path)
      finally:
        temp.unlink(missing_ok=True)
      restored = sqlite3.connect(path, timeout=10, isolation_level=None)
      try:
        _check(restored)
      except Exception:
        restored.close()
        raise
      return restored, preserved
    except (OSError, sqlite3.DatabaseError, DataCorruptionError) as restore_exc:
      raise DataCorruptionError(f'Profile is corrupt; backup could not be restored: {restore_exc}') from exc


def save_backup(db, path):
  """SQLite snapshotを一時ファイルに作成し、検証後に既存バックアップを置換する。"""
  target = backup_path(path)
  temp = target.with_name(target.name + '.tmp-' + uuid.uuid4().hex)
  try:
    dest = sqlite3.connect(temp)
    try:
      db.backup(dest)
      _check(dest)
    finally:
      dest.close()
    with temp.open('rb+') as stream:
      os.fsync(stream.fileno())
    os.replace(temp, target)
  finally:
    temp.unlink(missing_ok=True)
