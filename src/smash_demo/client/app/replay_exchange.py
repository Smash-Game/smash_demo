"""リプレイと自己完結クリップをローカルファイルとして交換する。"""
import json
import os
import uuid
import zipfile
from pathlib import Path

from .character_ids import character_id
from .mastery import RULE_VERSION
from .mastery_store import _now
from .replay import MAX_FILE, ROOT, load_replay, validate_replay

EXCHANGE = ROOT.parent / 'exchange'


def _match_id(value):
  try:
    result = str(uuid.UUID(value))
  except (TypeError, ValueError, AttributeError) as exc:
    raise ValueError('invalid replay ID') from exc
  if result != value:
    raise ValueError('invalid replay ID')
  return result


def export_replay(match_id, destination, root=ROOT):
  match_id = _match_id(match_id)
  source = Path(root) / (match_id + '.smr')
  header, frames, _ = load_replay(source)
  validate_replay(header, frames, match_id)
  destination = Path(destination)
  destination.parent.mkdir(parents=True, exist_ok=True)
  with source.open('rb') as inp, destination.open('xb') as out:
    while chunk := inp.read(1024 * 1024):
      out.write(chunk)
  return destination


def export_clip(store, clip_id, destination, root=ROOT):
  clip = next((c for c in store.clips(limit=100000) if c['id'] == clip_id), None)
  if clip is None:
    raise ValueError('unknown clip')
  match_id = _match_id(clip['match_id'])
  source = Path(root) / (match_id + '.smr')
  header, frames, _ = load_replay(source)
  validate_replay(header, frames, match_id)
  if not 0 <= clip['start_tick'] < clip['end_tick'] < len(frames):
    raise ValueError('clip range is outside replay')
  destination = Path(destination)
  destination.parent.mkdir(parents=True, exist_ok=True)
  with destination.open('xb') as out:
    with zipfile.ZipFile(out, 'w', compression=zipfile.ZIP_STORED) as archive:
      archive.writestr('manifest.json', json.dumps({'version': 1, 'clip': clip}, ensure_ascii=False))
      archive.write(source, 'replay.smr')
  return destination


def _register(store, header, complete):
  """インポートは閲覧専用の履歴行とし、熟練度や戦績を更新しない。"""
  match_id = _match_id(header['match_id'])
  if store.db.execute('SELECT 1 FROM matches WHERE id=?', (match_id,)).fetchone():
    return False
  now = _now()
  result = {'match_id': match_id, 'won': False, 'abandoned': not complete,
            'seconds': '0', 'glv': 0, 'gross': 0, 'fee': 0, 'delta': 0,
            'before': 0, 'after': 0, 'mr_before': 1, 'mr_after': 1,
            'pr_before': 1, 'pr_after': 1, 'thanks': 0, 'streak': 0,
            'multiplier_numerator': 1, 'multiplier_denominator': 1}
  store.db.execute("INSERT INTO matches(id,started,finished,character,cpu_level,team,opponent,fee,points_before,rule_version,outcome,result) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                   (match_id, now, now, character_id(header['team'][2]), header['cpu_level'],
                    json.dumps(header['team'], ensure_ascii=False), json.dumps(header['opponent'], ensure_ascii=False),
                    '0', '0', RULE_VERSION, 'imported', json.dumps(result)))
  return True


def import_replay(store, source, root=ROOT):
  source, root = Path(source), Path(root)
  header, frames, complete = load_replay(source)
  match_id = _match_id(header.get('match_id'))
  validate_replay(header, frames, match_id)
  root.mkdir(parents=True, exist_ok=True)
  target = root / (match_id + '.smr')
  if target.exists():
    if target.stat().st_size > MAX_FILE:
      raise ValueError('existing replay is too large')
    if target.read_bytes() != source.read_bytes():
      raise ValueError('replay ID conflicts with an existing replay')
    store.db.execute('BEGIN IMMEDIATE')
    try:
      created = _register(store, header, complete)
      store.db.execute('COMMIT')
    except Exception:
      store.db.execute('ROLLBACK')
      raise
    if created:
      store._backup()
    return match_id
  if store.db.execute('SELECT 1 FROM matches WHERE id=?', (match_id,)).fetchone():
    raise ValueError('replay ID conflicts with an existing match')
  created_file = False
  try:
    with target.open('xb') as out, source.open('rb') as inp:
      created_file = True
      while chunk := inp.read(1024 * 1024):
        out.write(chunk)
      out.flush()
      os.fsync(out.fileno())
    store.db.execute('BEGIN IMMEDIATE')
    try:
      _register(store, header, complete)
      store.db.execute('COMMIT')
    except Exception:
      store.db.execute('ROLLBACK')
      raise
  except Exception:
    if created_file:
      target.unlink(missing_ok=True)
    raise
  store._backup()
  return match_id


def import_clip(store, source, root=ROOT):
  source = Path(source)
  if source.stat().st_size > MAX_FILE + 16384:
    raise ValueError('clip archive is too large')
  root = Path(root)
  root.mkdir(parents=True, exist_ok=True)
  with zipfile.ZipFile(source) as archive:
    entries = archive.infolist()
    if (len(entries) != 2 or {x.filename for x in entries} != {'manifest.json', 'replay.smr'}
        or any(x.file_size > (MAX_FILE if x.filename == 'replay.smr' else 16384) for x in entries)):
      raise ValueError('invalid clip archive')
    manifest = json.loads(archive.read('manifest.json'))
    if not isinstance(manifest, dict) or manifest.get('version') != 1 or not isinstance(manifest.get('clip'), dict):
      raise ValueError('unsupported clip format')
    clip = manifest['clip']
    match_id = _match_id(clip['match_id'])
    temp = root / ('.import-' + uuid.uuid4().hex)
    try:
      with temp.open('xb') as out:
        out.write(archive.read('replay.smr'))
      header, frames, _ = load_replay(temp)
      validate_replay(header, frames, match_id)
      start, end = clip['start_tick'], clip['end_tick']
      if type(start) is not int or type(end) is not int or not 0 <= start < end < len(frames):
        raise ValueError('invalid clip range')
      title, note = clip['title'], clip.get('note', '')
      if not isinstance(title, str) or not title.strip() or len(title) > 100 or not isinstance(note, str) or len(note) > 2000:
        raise ValueError('invalid clip metadata')
      import_replay(store, temp, root)
      return store.create_clip(match_id, start, end, title, note)
    finally:
      temp.unlink(missing_ok=True)
