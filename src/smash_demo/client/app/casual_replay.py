"""ローカル固定スキル戦のリプレイを戦績と分けて保存する。"""
import logging
import json
import sqlite3
import uuid

from .game_version import game_version
from .mastery import RULE_VERSION
from .replay import ROOT, ReplayRecorder

logger = logging.getLogger(__name__)


def start(app):
  app.casual_replay_result_id = None
  if (not app.fixed_mode or app.doubles_mode or app.online_mode or
      app.mastery_store is None or getattr(app, 'tutorial', None) is not None):
    return
  match_id = str(uuid.uuid4())
  header = {'version': 1, 'match_id': match_id,
            'team': list(app.p1.fixed_team), 'opponent': list(app.p2.fixed_team),
            'cpu_level': max(1, min(5, app.levels[1] if app.custom_match and app.p2.is_cpu else app.cpu_level)), 'tick_rate': 60,
            'game_version': game_version(), 'rule_version': RULE_VERSION,
            'mode': 'local_fixed', 'opponent_cpu': bool(app.p2.is_cpu)}
  try:
    app.replay_edges = [[], []]
    app.replay_recorder = ReplayRecorder(match_id, header, root=getattr(app, 'replay_root', ROOT))
    app.casual_replay_header = header
    app.replay_cleanup_done = False
  except (OSError, ValueError, TypeError) as exc:
    logger.exception('Replay recording could not start')
    app.rating_error = f'リプレイ記録を開始できません: {exc}'


def finish(app, winner=None):
  header = getattr(app, 'casual_replay_header', None)
  recorder = getattr(app, 'replay_recorder', None)
  if header is None or recorder is None:
    return
  app.casual_replay_header = None
  try:
    if recorder.failed:
      app.rating_error = f'リプレイを保存できません: {recorder.failed}'
      return
    if recorder.tick_count and not recorder.failed:
      from .replay_exchange import _register
      from .highlights import candidates
      _register(app.mastery_store, header, winner is not None)
      row = app.mastery_store.db.execute('SELECT result FROM matches WHERE id=?', (header['match_id'],)).fetchone()
      result = json.loads(row['result'])
      result.update(seconds=str(app.match_elapsed), winner=winner, opponent_cpu=header['opponent_cpu'])
      app.mastery_store.db.execute("UPDATE matches SET outcome=?, result=? WHERE id=?",
                                  ('casual' if winner is not None else 'casual_abandoned',
                                   json.dumps(result), header['match_id']))
      app.mastery_store.add_highlights(header['match_id'], candidates(recorder.highlight_events, recorder.tick_count),
                                      auto_clip=app.mastery_store.get_setting('auto_clip', False))
      app.mastery_store._backup()
      if winner is not None:
        app.thumbnail_pending = header['match_id']
        app.casual_replay_result_id = header['match_id']
  except (sqlite3.Error, OSError, ValueError, OverflowError) as exc:
    logger.exception('Replay history could not be saved')
    app.rating_error = f'リプレイ履歴を保存できません: {exc}'
  finally:
    recorder.finish(winner is not None)
