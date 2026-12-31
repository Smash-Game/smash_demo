"""保存済みレート戦を読み出して集計する。インポートした試合は除外する。"""
import json

from .mastery import rank


def _group():
  return {'matches': 0, 'wins': 0, 'losses': 0, 'win_seconds': 0.0,
          'fastest': None, 'points': 0}


def _add(group, won, seconds, points):
  group['matches'] += 1
  group['wins' if won else 'losses'] += 1
  group['points'] += points
  if won:
    group['win_seconds'] += seconds
    group['fastest'] = seconds if group['fastest'] is None else min(group['fastest'], seconds)


def summarize(store, character_id=None):
  """履歴全件を逐次集計し、グラフ表示点は最大400件に抑える。"""
  stats = _group()
  stats.update(cpu={}, teams={}, opponents={}, highest_glv=0, perfects=0,
               breaks=0, max_gain=0, duration=0.0, trend=[])
  stride = 1
  event_count = 0
  cumulative = 0
  thanks = 0
  query = "SELECT character,cpu_level,team,opponent,outcome,result FROM matches WHERE finished IS NOT NULL AND outcome IN ('win', 'loss', 'abandoned') ORDER BY finished, rowid"
  for row in store.db.execute(query):
    result = json.loads(row['result'])
    if character_id is not None and row['character'] != character_id:
      continue
    won = row['outcome'] == 'win'
    seconds = float(result['seconds'])
    delta = result['delta']
    _add(stats, won, seconds, delta)
    _add(stats['cpu'].setdefault(row['cpu_level'], _group()), won, seconds, delta)
    team = tuple(json.loads(row['team']))
    opponent = tuple(json.loads(row['opponent']))
    _add(stats['teams'].setdefault(team, _group()), won, seconds, delta)
    _add(stats['opponents'].setdefault(opponent, _group()), won, seconds, delta)
    stats['highest_glv'] = max(stats['highest_glv'], result['glv'])
    stats['perfects'] += int(result.get('perfect', False))
    stats['breaks'] += result.get('breaks', 0)
    stats['max_gain'] = max(stats['max_gain'], delta)
    stats['duration'] += seconds
    cumulative += delta
    thanks += result['thanks']
    event_count += 1
    if event_count % stride == 0:
      stats['trend'].append((event_count, cumulative, rank(max(0, cumulative)), thanks))
    if len(stats['trend']) > 400:
      stats['trend'] = stats['trend'][1::2]
      stride *= 2
  if event_count and (not stats['trend'] or stats['trend'][-1][0] != event_count):
    stats['trend'].append((event_count, cumulative, rank(max(0, cumulative)), thanks))
  return stats
