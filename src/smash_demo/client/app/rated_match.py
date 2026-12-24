"""既存ローカル対戦と熟練度保存の接続。"""

import sqlite3
import time
import logging

logger = logging.getLogger(__name__)


def start(app):
  if app.mastery_store is None:
    app.rating_error = "プロフィール保存先を利用できません"
    return False
  try:
    from smash_demo.client.app.state import RANDOM_PICK
    team = list(getattr(app.p1, 'fixed_team', None) or app.teams[0])
    opponent = list(getattr(app.p2, 'fixed_team', None) or app.cpu_team)
    selections = getattr(app, 'rating_teams', None)
    player_selection = list(selections[0]) if selections else team
    cpu_selection = list(selections[1]) if selections else [RANDOM_PICK] * 3
    fixed_count = sum(choice != RANDOM_PICK for choice in cpu_selection)
    app.rating_match_id = app.mastery_store.begin_match(
        team[2], app.cpu_level, team, opponent, cpu_fixed_count=fixed_count,
        player_selection=player_selection, cpu_selection=cpu_selection)
    app.rating_result = None
    app.rating_won = None
    app.rating_error = ""
    app.rating_active_time = 0.0
    app.rating_idle_time = 0.0
    app.rating_input_edge = False
    app.rating_had_damage = False
    app.rating_last_hp = app.p1.hp
    app.rating_last_broken = app.p2.is_broken
    app.rating_breaks = 0
    app.replay_edges = [[], []]
    from smash_demo.client.app.replay import ROOT, ReplayRecorder
    from smash_demo.client.app.game_version import game_version
    from smash_demo.client.app.mastery import RULE_VERSION
    app.replay_recorder = None
    app.replay_cleanup_done = False
    try:
      if not app.mastery_store.get_setting('auto_save_rate', True):
        return True
      app.replay_recorder = ReplayRecorder(app.rating_match_id, {
          'version': 1, 'match_id': app.rating_match_id, 'team': team,
          'opponent': opponent, 'cpu_level': app.cpu_level, 'tick_rate': 60,
          'player_selection': player_selection, 'cpu_selection': cpu_selection,
          'cpu_fixed_count': fixed_count,
          'game_version': game_version(), 'rule_version': RULE_VERSION, 'mode': 'rate',
          'started': app.mastery_store.pending_match()['started'],
          'initial_stats': [{'hp': p.hp, 'max_hp': p.max_hp, 'stamina': p.stamina,
                             'atk': p.current_atk, 'def': p.current_def, 'mag': p.current_mag}
                            for p in (app.p1, app.p2)],
      }, root=getattr(app, 'replay_root', ROOT))
    except Exception as exc:
      logger.exception('Replay recording could not start')
      app.replay_recorder = None
      app.rating_error = f"リプレイ記録を開始できません: {exc}"
    return True
  except (sqlite3.Error, OSError, ValueError) as exc:
    app.rating_error = f"レーティング戦を開始できません: {exc}"
    return False


def finish(app, won, abandoned=False):
  if not app.rating_match_id:
    return True
  recorder = getattr(app, 'replay_recorder', None)
  match_id = app.rating_match_id
  try:
    app.rating_result = app.mastery_store.finish_match(
        app.rating_match_id, won, min(app.match_elapsed, app.rating_active_time), app.ball.game_level,
        active_seconds=min(app.match_elapsed, app.rating_active_time), abandoned=abandoned,
        stats={'perfect': bool(won and not app.rating_had_damage), 'breaks': app.rating_breaks,
               'player_hp': app.p1.hp, 'opponent_hp': app.p2.hp})
    speed = app.mastery_store.get_setting('result_speed', 'normal')
    app.rating_anim_seconds = 0 if speed == 'instant' else (2.5 if speed == 'fast' else 7.0) * (1 if won else 0.6)
    app.rating_result_at = time.monotonic()
  except (sqlite3.Error, OSError, ValueError, OverflowError) as exc:
    app.rating_error = f"結果を保存できません: {exc}"
    return False
  app.rating_match_id = None
  app.rating_error = ""
  if recorder and not abandoned:
    app.thumbnail_pending = match_id
  if recorder and not recorder.closed.is_set():
    try:
      if not recorder.failed:
        from smash_demo.client.app.highlights import candidates
        recorder.mark_result(app.rating_result, app.ball)
        found = candidates(recorder.highlight_events, recorder.tick_count)
        app.mastery_store.add_highlights(match_id, found,
            auto_clip=app.mastery_store.get_setting('auto_clip', False))
    except (sqlite3.Error, OSError, ValueError, OverflowError) as exc:
      app.rating_error = f'ハイライトを保存できません: {exc}'
    finally:
      recorder.finish(not abandoned)
  return True


def skip_animation(app):
  if (getattr(app, 'rating_result', None) is not None and
      time.monotonic() - app.rating_result_at < app.rating_anim_seconds):
    app.rating_anim_seconds = 0
    return True
  return False


def recover(app):
  """未精算試合は中断として扱う。クラッシュとの識別は行わない。"""
  if app.mastery_store is None:
    app.rating_error = "プロフィール保存先を利用できません"
    return False
  try:
    pending = app.mastery_store.pending_match()
    if pending:
      replay_notice = ''
      try:
        from smash_demo.client.app.replay import ROOT, recover_incomplete
        if recover_incomplete(pending['id'], getattr(app, 'replay_root', ROOT)):
          replay_notice = ' / 未完了リプレイを復旧しました'
      except (OSError, ValueError) as exc:
        replay_notice = f' / 未完了リプレイ復旧不可: {exc}'
      app.mastery_store.finish_match(pending["id"], False, 0, 0, active_seconds=0, abandoned=True)
      app.rating_error = "未精算試合を途中退出として精算しました" + replay_notice
    else:
      app.rating_error = ""
    return True
  except (sqlite3.Error, OSError, ValueError, OverflowError) as exc:
    app.rating_error = f"未精算試合を復旧できません: {exc}"
    return False


def tick_activity(app, dt, active):
  # 30 seconds without an operation is treated as idle. Active ticks only run
  # while the simulation is advancing; pauses and countdowns never call this.
  if active or app.rating_input_edge:
    app.rating_idle_time = 0.0
    app.rating_input_edge = False
  else:
    app.rating_idle_time += dt
  if app.rating_idle_time < 30.0:
    app.rating_active_time += dt
