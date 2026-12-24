"""ローカル熟練度のトランザクション保存。対戦と描画には依存しない。"""

import json
import logging
import sqlite3
import uuid
from datetime import datetime, timezone
from fractions import Fraction
from pathlib import Path

from .mastery import RULE_VERSION, base_points, entry_fee, glv_multiplier, rank, settle
from .character_ids import ID_BY_NAME, character_id as canonical_character_id
from .mastery_backup import open_checked, save_backup
from .game_version import game_version


DEFAULT_PATH = Path(__file__).resolve().parents[4] / ".local" / "mastery.sqlite3"
SCHEMA_VERSION = 6
logger = logging.getLogger(__name__)


def _now():
  return datetime.now(timezone.utc).isoformat()


class MasteryStore:
  """1試合の履歴・熟練度・プロフィールを単一SQLiteトランザクションで保存する。"""

  def __init__(self, path=DEFAULT_PATH):
    self.path = Path(path)
    self.path.parent.mkdir(parents=True, exist_ok=True)
    self.db, self.recovered_from = open_checked(self.path)
    self.backup_error = None
    try:
      self._initialize()
    except Exception:
      self.db.close()
      raise

  def _initialize(self):
    self.db.row_factory = sqlite3.Row
    self.db.execute("PRAGMA foreign_keys=ON")
    self.db.execute("PRAGMA synchronous=FULL")
    version = self.db.execute("PRAGMA user_version").fetchone()[0]
    if version not in (0, 1, 2, 3, 4, 5, SCHEMA_VERSION):
      self.db.close()
      raise ValueError(f"Unsupported mastery database version: {version}")
    if version == 0:
      self.db.executescript("""
        BEGIN IMMEDIATE;
        CREATE TABLE profile(id TEXT PRIMARY KEY, name TEXT NOT NULL, created TEXT NOT NULL,
          last_played TEXT, thanks TEXT NOT NULL, best_total TEXT NOT NULL,
          best_pr TEXT NOT NULL, title TEXT NOT NULL);
        CREATE UNIQUE INDEX one_profile ON profile((1));
        CREATE TABLE characters(id TEXT PRIMARY KEY, points TEXT NOT NULL,
          best_points TEXT NOT NULL, best_mr TEXT NOT NULL,
          streak TEXT NOT NULL, best_streak TEXT NOT NULL);
        CREATE TABLE matches(id TEXT PRIMARY KEY, started TEXT NOT NULL,
          finished TEXT, character TEXT NOT NULL, cpu_level INTEGER NOT NULL,
          team TEXT NOT NULL, opponent TEXT NOT NULL, fee TEXT NOT NULL,
          points_before TEXT NOT NULL, rule_version INTEGER NOT NULL,
          outcome TEXT, result TEXT);
        CREATE UNIQUE INDEX one_unsettled_match ON matches((1)) WHERE finished IS NULL;
        CREATE TABLE titles(id TEXT PRIMARY KEY, unlocked TEXT NOT NULL);
        CREATE TABLE clips(id TEXT PRIMARY KEY, match_id TEXT NOT NULL,
          start_tick INTEGER NOT NULL, end_tick INTEGER NOT NULL, title TEXT NOT NULL,
          note TEXT NOT NULL, created TEXT NOT NULL, favorite INTEGER NOT NULL DEFAULT 0,
          FOREIGN KEY(match_id) REFERENCES matches(id));
        PRAGMA user_version=2;
        COMMIT;
      """)
    elif version == 1:
      self.db.executescript("""
        BEGIN IMMEDIATE;
        CREATE TABLE clips(id TEXT PRIMARY KEY, match_id TEXT NOT NULL,
          start_tick INTEGER NOT NULL, end_tick INTEGER NOT NULL, title TEXT NOT NULL,
          note TEXT NOT NULL, created TEXT NOT NULL, favorite INTEGER NOT NULL DEFAULT 0,
          FOREIGN KEY(match_id) REFERENCES matches(id));
        PRAGMA user_version=2;
        COMMIT;
      """)
    if version in (0, 1, 2):
      self.db.executescript("""
        BEGIN IMMEDIATE;
        CREATE TABLE replay_metadata(match_id TEXT PRIMARY KEY, title TEXT NOT NULL DEFAULT '',
          note TEXT NOT NULL DEFAULT '', favorite INTEGER NOT NULL DEFAULT 0,
          FOREIGN KEY(match_id) REFERENCES matches(id));
        CREATE TABLE local_settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
        PRAGMA user_version=3;
        COMMIT;
      """)
    if version in (0, 1, 2, 3):
      self.db.executescript("""
        BEGIN IMMEDIATE;
        CREATE TABLE highlights(id TEXT PRIMARY KEY, match_id TEXT NOT NULL,
          tick INTEGER NOT NULL, kind TEXT NOT NULL, start_tick INTEGER NOT NULL,
          end_tick INTEGER NOT NULL, created TEXT NOT NULL,
          UNIQUE(match_id, tick, kind), FOREIGN KEY(match_id) REFERENCES matches(id));
        PRAGMA user_version=4;
        COMMIT;
      """)
    if version in (0, 1, 2, 3, 4):
      self.db.executescript("""
        BEGIN IMMEDIATE;
        CREATE INDEX IF NOT EXISTS match_finished_idx ON matches(finished);
        CREATE INDEX IF NOT EXISTS match_character_idx ON matches(character, finished);
        CREATE INDEX IF NOT EXISTS match_cpu_idx ON matches(cpu_level, finished);
        PRAGMA user_version=5;
        COMMIT;
      """)
    if version in (0, 1, 2, 3, 4, 5):
      self.db.executescript("""
        BEGIN IMMEDIATE;
        ALTER TABLE matches ADD COLUMN cpu_fixed_count INTEGER NOT NULL DEFAULT 0;
        ALTER TABLE matches ADD COLUMN player_selection TEXT NOT NULL DEFAULT '[]';
        ALTER TABLE matches ADD COLUMN cpu_selection TEXT NOT NULL DEFAULT '[]';
        PRAGMA user_version=6;
        COMMIT;
      """)
    self._migrate_character_ids()

  def _migrate_character_ids(self):
    self.db.execute('BEGIN IMMEDIATE')
    try:
      for old, new in ID_BY_NAME.items():
        old_exists = self.db.execute('SELECT 1 FROM characters WHERE id=?', (old,)).fetchone()
        new_exists = self.db.execute('SELECT 1 FROM characters WHERE id=?', (new,)).fetchone()
        if old_exists and new_exists:
          raise ValueError(f'Conflicting character records: {old} / {new}')
        self.db.execute('UPDATE characters SET id=? WHERE id=?', (new, old))
        self.db.execute('UPDATE matches SET character=? WHERE character=?', (new, old))
        self.db.execute('UPDATE titles SET id=? WHERE id=?', ('mr100:' + new, 'mr100:' + old))
      self.db.execute('COMMIT')
    except Exception:
      self.db.execute('ROLLBACK')
      raise

  def close(self):
    self.db.close()

  def _backup(self):
    try:
      save_backup(self.db, self.path)
      self.backup_error = None
    except (OSError, sqlite3.Error, ValueError) as exc:
      self.backup_error = str(exc)
      logger.error('Profile backup failed: %s', exc)

  def create_profile(self, name: str):
    name = name.strip()
    if not name or len(name) > 24:
      raise ValueError("name must contain 1–24 characters")
    with self.db:
      self.db.execute("INSERT INTO profile VALUES (?, ?, ?, NULL, '0', '0', '1', '')",
                      (str(uuid.uuid4()), name, _now()))
    self._backup()
    return self.profile()

  def profile(self):
    row = self.db.execute("SELECT * FROM profile").fetchone()
    if row is None:
      return None
    data = dict(row)
    for key in ("thanks", "best_total", "best_pr"):
      data[key] = int(data[key])
    data["total"] = sum(int(r[0]) for r in self.db.execute("SELECT points FROM characters"))
    data["pr"] = rank(data["total"])
    return data

  def rename(self, name: str):
    name = name.strip()
    if not name or len(name) > 24:
      raise ValueError("name must contain 1–24 characters")
    if self.db.execute("UPDATE profile SET name=?", (name,)).rowcount != 1:
      raise ValueError("profile does not exist")
    self._backup()

  def character(self, character_id: str):
    character_id = canonical_character_id(character_id)
    row = self.db.execute("SELECT * FROM characters WHERE id=?", (character_id,)).fetchone()
    if row is None:
      return {"id": character_id, "points": 0, "best_points": 0, "best_mr": 1,
              "streak": 0, "best_streak": 0}
    return {key: row[key] if key == "id" else int(row[key]) for key in row.keys()}

  def begin_match(self, character_id: str, cpu_level: int, team, opponent, *,
                  cpu_fixed_count=0, player_selection=None, cpu_selection=None):
    character_id = canonical_character_id(character_id)
    if type(cpu_fixed_count) is not int or not 0 <= cpu_fixed_count <= 3:
      raise ValueError('cpu_fixed_count must be between 0 and 3')
    if player_selection is not None or cpu_selection is not None:
      from .state import RANDOM_PICK, team_selection_valid
      for selection, actual in ((player_selection, team), (cpu_selection, opponent)):
        if selection is not None and (not team_selection_valid(selection) or len(actual) != 3 or
            any(choice != RANDOM_PICK and choice != actual[index] for index, choice in enumerate(selection))):
          raise ValueError('resolved team does not match its selection')
      if cpu_selection is not None and sum(choice != RANDOM_PICK for choice in cpu_selection) != cpu_fixed_count:
        raise ValueError('CPU selection count does not match its selection')
    if not character_id or not self.profile():
      raise ValueError("profile and character ID are required")
    match_id = str(uuid.uuid4())
    self.db.execute("BEGIN IMMEDIATE")
    try:
      points = self.character(character_id)["points"]
      fee = entry_fee(points, cpu_level)
      self.db.execute("INSERT INTO matches(id, started, character, cpu_level, team, opponent, fee, points_before, rule_version, cpu_fixed_count, player_selection, cpu_selection) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                      (match_id, _now(), character_id, cpu_level, json.dumps(team, ensure_ascii=False),
                       json.dumps(opponent, ensure_ascii=False), str(fee), str(points), RULE_VERSION,
                       cpu_fixed_count, json.dumps(player_selection if player_selection is not None else team, ensure_ascii=False),
                       json.dumps(cpu_selection if cpu_selection is not None else opponent, ensure_ascii=False)))
      self.db.execute("COMMIT")
    except Exception:
      self.db.execute("ROLLBACK")
      raise
    self._backup()
    return match_id

  def pending_match(self):
    row = self.db.execute("SELECT * FROM matches WHERE finished IS NULL").fetchone()
    return dict(row) if row else None

  def finish_match(self, match_id: str, won: bool, seconds, glv: int, *, active_seconds, abandoned=False, stats=None):
    """再呼び出し時は保存済み結果を返す。中断時はありがとうポイントなし。"""
    self.db.execute("BEGIN IMMEDIATE")
    try:
      match = self.db.execute("SELECT * FROM matches WHERE id=?", (match_id,)).fetchone()
      if match is None:
        raise ValueError("unknown match")
      if match["finished"] is not None:
        result = json.loads(match["result"])
      else:
        character = self.character(match["character"])
        if character["points"] != int(match["points_before"]):
          raise ValueError("match starting points do not match saved state")
        if abandoned:
          won = False
        award = settle(character["points"], match["cpu_level"], seconds, glv,
                       character["streak"], won, fee=int(match["fee"]),
                       cpu_fixed_count=match['cpu_fixed_count'] if match['rule_version'] >= 2 else 0)
        # Callers must supply actual active, non-idle time, never wall-clock time.
        active = Fraction(str(active_seconds))
        if active < 0 or active > Fraction(str(seconds)):
          raise ValueError("active time must be between zero and match time")
        thanks = 0 if abandoned else int(active)
        old_profile = self.profile()
        total = old_profile["total"] + award.delta
        best_points = max(character["best_points"], award.points_after)
        best_mr = max(character["best_mr"], rank(award.points_after))
        best_streak = max(character["best_streak"], award.streak_after)
        self.db.execute("INSERT OR REPLACE INTO characters VALUES (?, ?, ?, ?, ?, ?)",
                        (match["character"], str(award.points_after), str(best_points), str(best_mr),
                         str(award.streak_after), str(best_streak)))
        now = _now()
        self.db.execute("UPDATE profile SET last_played=?, thanks=?, best_total=?, best_pr=?",
                        (now, str(old_profile["thanks"] + thanks), str(max(old_profile["best_total"], total)),
                         str(max(old_profile["best_pr"], rank(total)))))
        if best_mr >= 100:
          self.db.execute("INSERT OR IGNORE INTO titles VALUES (?, ?)", ("mr100:" + match["character"], now))
        result = {"match_id": match_id, "won": won, "abandoned": abandoned,
                  "seconds": str(seconds), "glv": glv, "gross": award.gross, "fee": award.fee,
                  "delta": award.delta, "before": character["points"], "after": award.points_after,
                  "mr_before": rank(character["points"]), "mr_after": rank(award.points_after),
                  "pr_before": old_profile["pr"], "pr_after": rank(total), "thanks": thanks,
                  "streak": award.streak_after, "multiplier_numerator": award.multiplier.numerator,
                  "multiplier_denominator": award.multiplier.denominator}
        result['game_version'] = game_version()
        result['rule_version'] = match['rule_version']
        calculation_seconds = max(Fraction(str(seconds)), 100) if match['cpu_level'] >= 5 else Fraction(str(seconds))
        glv = glv_multiplier(glv)
        result.update({'base_points': base_points(match['cpu_level']),
                       'calculation_seconds': str(calculation_seconds),
                       'base_reward': str(base_points(match['cpu_level']) * calculation_seconds),
                       'guaranteed_seconds': award.guaranteed_seconds,
                       'glv_numerator': glv.numerator, 'glv_denominator': glv.denominator,
                       'total_before': old_profile['total'], 'total_after': total,
                       'cpu_fixed_count': match['cpu_fixed_count'] if match['rule_version'] >= 2 else 0,
                       'new_mr_record': rank(award.points_after) > character['best_mr'],
                       'new_pr_record': rank(total) > old_profile['best_pr'],
                       'first_mr100': character['best_mr'] < 100 <= rank(award.points_after)})
        if stats:
          result.update({key: stats[key] for key in ('perfect', 'breaks', 'player_hp', 'opponent_hp') if key in stats})
        self.db.execute("UPDATE matches SET finished=?, outcome=?, result=? WHERE id=?",
                        (now, "abandoned" if abandoned else "win" if won else "loss",
                         json.dumps(result, ensure_ascii=False), match_id))
      self.db.execute("COMMIT")
    except Exception:
      self.db.execute("ROLLBACK")
      raise
    self._backup()
    return result

  def history(self, limit=100, offset=0):
    return [dict(row) for row in self.db.execute(
        "SELECT * FROM matches WHERE finished IS NOT NULL ORDER BY finished DESC LIMIT ? OFFSET ?",
        (limit, offset))]

  def create_clip(self, match_id: str, start_tick: int, end_tick: int, title: str, note=''):
    if (type(start_tick) is not int or type(end_tick) is not int or start_tick < 0
        or end_tick <= start_tick or not title.strip() or len(title) > 100 or len(note) > 2000):
      raise ValueError('invalid clip')
    clip_id = str(uuid.uuid4())
    self.db.execute("INSERT INTO clips VALUES (?, ?, ?, ?, ?, ?, ?, 0)",
                    (clip_id, match_id, start_tick, end_tick, title.strip(), note, _now()))
    self._backup()
    return clip_id

  def clips(self, limit=100):
    return [dict(row) for row in self.db.execute(
        'SELECT * FROM clips ORDER BY created DESC LIMIT ?', (limit,))]

  def delete_clip(self, clip_id):
    self.db.execute('DELETE FROM clips WHERE id=?', (clip_id,))
    self._backup()

  def favorite_clip(self, clip_id):
    self.db.execute('UPDATE clips SET favorite = 1 - favorite WHERE id=?', (clip_id,))
    self._backup()

  def update_clip(self, clip_id, *, title=None, note=None, start_tick=None, end_tick=None):
    row = self.db.execute('SELECT * FROM clips WHERE id=?', (clip_id,)).fetchone()
    if row is None:
      raise ValueError('unknown clip')
    if title is not None and not isinstance(title, str):
      raise ValueError('invalid clip title')
    title = row['title'] if title is None else title.strip()
    note = row['note'] if note is None else note
    start_tick = row['start_tick'] if start_tick is None else start_tick
    end_tick = row['end_tick'] if end_tick is None else end_tick
    if (not isinstance(title, str) or not title or len(title) > 100 or not isinstance(note, str)
        or len(note) > 2000 or type(start_tick) is not int or type(end_tick) is not int
        or start_tick < 0 or end_tick <= start_tick):
      raise ValueError('invalid clip metadata')
    self.db.execute('UPDATE clips SET title=?, note=?, start_tick=?, end_tick=? WHERE id=?',
                    (title, note, start_tick, end_tick, clip_id))
    self._backup()

  def replay_metadata(self, match_id):
    row = self.db.execute('SELECT * FROM replay_metadata WHERE match_id=?', (match_id,)).fetchone()
    return dict(row) if row else {'match_id': match_id, 'title': '', 'note': '', 'favorite': 0}

  def update_replay_metadata(self, match_id, *, title=None, note=None, favorite=None):
    current = self.replay_metadata(match_id)
    title = current['title'] if title is None else title
    note = current['note'] if note is None else note
    favorite = current['favorite'] if favorite is None else int(bool(favorite))
    if not isinstance(title, str) or len(title) > 100 or not isinstance(note, str) or len(note) > 2000:
      raise ValueError('invalid replay metadata')
    self.db.execute('INSERT OR REPLACE INTO replay_metadata VALUES (?, ?, ?, ?)',
                    (match_id, title, note, favorite))
    self._backup()

  def get_setting(self, key, default=None):
    row = self.db.execute('SELECT value FROM local_settings WHERE key=?', (key,)).fetchone()
    return json.loads(row[0]) if row else default

  def set_setting(self, key, value):
    self.db.execute('INSERT OR REPLACE INTO local_settings VALUES (?, ?)', (key, json.dumps(value)))
    self._backup()

  def titles(self):
    return [dict(row) for row in self.db.execute('SELECT * FROM titles ORDER BY unlocked, id')]

  def equip_title(self, title_id):
    if title_id and not self.db.execute('SELECT 1 FROM titles WHERE id=?', (title_id,)).fetchone():
      raise ValueError('title has not been unlocked')
    self.db.execute('UPDATE profile SET title=?', (title_id,))
    self._backup()

  def highlights(self, limit=100):
    return [dict(row) for row in self.db.execute(
        'SELECT * FROM highlights ORDER BY created DESC, tick DESC LIMIT ?', (limit,))]

  def add_highlights(self, match_id, candidates, *, auto_clip=False):
    self.db.execute('BEGIN IMMEDIATE')
    try:
      for item in candidates:
        highlight_id = str(uuid.uuid4())
        inserted = self.db.execute('INSERT OR IGNORE INTO highlights VALUES (?, ?, ?, ?, ?, ?, ?)',
                                   (highlight_id, match_id, item['tick'], item['kind'],
                                    item['start_tick'], item['end_tick'], _now())).rowcount
        if inserted and auto_clip:
          self.db.execute('INSERT INTO clips VALUES (?, ?, ?, ?, ?, ?, ?, 0)',
                          (str(uuid.uuid4()), match_id, item['start_tick'], item['end_tick'],
                           'Highlight: ' + item['kind'], '', _now()))
      self.db.execute('COMMIT')
    except Exception:
      self.db.execute('ROLLBACK')
      raise
    if candidates:
      self._backup()
