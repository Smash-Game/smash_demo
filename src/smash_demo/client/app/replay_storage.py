"""リプレイ容量と保護対象を管理する。熟練度・履歴は削除しない。"""
from pathlib import Path
import os
import logging
import uuid

from .replay import ROOT
logger = logging.getLogger(__name__)


def _file(root, match_id):
  try:
    if str(uuid.UUID(match_id)) != match_id:
      raise ValueError
  except (ValueError, TypeError, AttributeError) as exc:
    raise ValueError('invalid replay ID') from exc
  return Path(root) / (match_id + '.smr')


def size_report(store, root=ROOT):
  root = Path(root)
  files = [path for path in root.glob('*.smr') if path.is_file()]
  replay_bytes = sum(path.stat().st_size for path in files)
  other = 0
  local_root = store.path.parent
  for folder, directories, names in os.walk(local_root, followlinks=False):
    directories[:] = [name for name in directories if not (Path(folder) / name).is_symlink()]
    for name in names:
      path = Path(folder) / name
      if path.is_symlink() or (path.parent == root and path.suffix == '.smr'):
        continue
      try:
        other += path.stat().st_size
      except FileNotFoundError:
        continue
  return {'replay_count': len(files), 'clip_count': store.db.execute('SELECT COUNT(*) FROM clips').fetchone()[0],
          'replay_bytes': replay_bytes, 'other_bytes': other, 'total_bytes': replay_bytes + other}


def is_clip_protected(store, match_id):
  return store.db.execute('SELECT 1 FROM clips WHERE match_id=? LIMIT 1', (match_id,)).fetchone() is not None


def delete_replay(store, match_id, *, confirm_clips=False, root=ROOT):
  if is_clip_protected(store, match_id) and not confirm_clips:
    raise ValueError('This replay has clips. Confirm deletion to make them unplayable.')
  path = _file(root, match_id)
  path.unlink()


def save_thumbnail(pg, surface, local_root, match_id):
  _file(ROOT, match_id)  # Validate the ID before constructing a path.
  directory = Path(local_root) / 'thumbnails'
  directory.mkdir(parents=True, exist_ok=True)
  temp = directory / (match_id + '.tmp.png')
  target = directory / (match_id + '.png')
  try:
    thumbnail = pg.transform.smoothscale(surface, (160, 90))
    pg.image.save(thumbnail, str(temp))
    os.replace(temp, target)
  finally:
    try:
      temp.unlink(missing_ok=True)
    except OSError as exc:
      logger.warning('Could not remove temporary thumbnail: %s', exc)
  return target


def cleanup(store, limit_bytes, root=ROOT):
  if type(limit_bytes) is not int or limit_bytes < 0:
    raise ValueError('invalid replay size limit')
  root = Path(root)
  files = [path for path in root.glob('*.smr') if path.is_file()]
  sizes = {path: path.stat().st_size for path in files}
  total = sum(sizes.values())
  known = {row[0] for row in store.db.execute('SELECT id FROM matches')}
  protected = {row[0] for row in store.db.execute('SELECT match_id FROM clips')}
  protected.update(row[0] for row in store.db.execute('SELECT match_id FROM replay_metadata WHERE favorite=1'))
  removed = []
  for path in sorted(files, key=lambda p: (p.stat().st_mtime_ns, p.name)):
    if total <= limit_bytes:
      break
    match_id = path.stem
    if match_id not in known or match_id in protected:
      continue
    _file(root, match_id).unlink()
    total -= sizes[path]
    removed.append(match_id)
  return {'removed': removed, 'remaining_bytes': total, 'over_limit': total > limit_bytes}
