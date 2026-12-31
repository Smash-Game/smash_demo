"""マイページの選択と保存済み情報の読み出し。"""
import json
import sqlite3
import zipfile
from pathlib import Path

from smash_demo.shared.rules import CHARACTERS
from smash_demo.client.app.character_ids import character_name


def characters(store):
  rows = [store.character(character) for character in CHARACTERS]
  return sorted(rows, key=lambda row: (-row["points"], -row["best_points"], CHARACTERS.index(character_name(row["id"]))))


def filtered_characters(app):
  rows = [row for row in app.mypage_cache['characters']
          if app.mypage_search.casefold() in character_name(row['id']).casefold()]
  usage = app.mypage_cache['usage']
  order = lambda row: CHARACTERS.index(character_name(row['id']))
  if app.mypage_sort == 1:
    rows.sort(key=lambda row: (row['points'], order(row)))
  elif app.mypage_sort == 2:
    rows.sort(key=lambda row: (-usage.get(row['id'], (0, 0))[0], order(row)))
  elif app.mypage_sort == 3:
    def winrate(row):
      matches, wins = usage.get(row['id'], (0, 0))
      return (-(wins / matches) if matches else 1, order(row))
    rows.sort(key=winrate)
  elif app.mypage_sort == 4:
    rows.sort(key=order)
  return rows


HISTORY_FILTERS = ('ALL', 'WIN', 'LOSS', 'CPU1', 'CPU2', 'CPU3', 'CPU4', 'CPU5', 'REPLAY', 'FAVORITE', 'CLIPS')
HISTORY_SORTS = ('NEWEST', 'OLDEST', 'DURATION', 'GAIN')


def filtered_history(app):
  return app.mypage_cache['history']


def history_page(store, root, offset=0, query='', filter_index=0, sort_index=0):
  clauses = ['finished IS NOT NULL']
  parameters = []
  if query:
    pattern = '%' + query.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
    clauses.append("(character LIKE ? ESCAPE '\\' OR team LIKE ? ESCAPE '\\' OR opponent LIKE ? ESCAPE '\\' OR finished LIKE ? ESCAPE '\\')")
    parameters.extend((pattern, pattern, pattern, pattern))
  filter_name = HISTORY_FILTERS[filter_index]
  if filter_name == 'WIN':
    clauses.append("outcome='win'")
  elif filter_name == 'LOSS':
    clauses.append("outcome IN ('loss', 'abandoned')")
  elif filter_name.startswith('CPU'):
    clauses.append('cpu_level=?')
    parameters.append(int(filter_name[-1]))
  elif filter_name == 'REPLAY':
    clauses.append('id IN (SELECT value FROM json_each(?))')
    parameters.append(json.dumps([path.stem for path in Path(root).glob('*.smr') if path.is_file()]))
  elif filter_name == 'FAVORITE':
    clauses.append('id IN (SELECT match_id FROM replay_metadata WHERE favorite=1)')
  elif filter_name == 'CLIPS':
    clauses.append('id IN (SELECT match_id FROM clips)')
  where = ' AND '.join(clauses)
  orders = ('finished DESC, rowid DESC', 'finished ASC, rowid ASC',
            "CAST(json_extract(result, '$.seconds') AS REAL) DESC, finished DESC",
            "CAST(json_extract(result, '$.delta') AS REAL) DESC, finished DESC")
  total = store.db.execute('SELECT COUNT(*) FROM matches WHERE ' + where, parameters).fetchone()[0]
  rows = [dict(row) for row in store.db.execute(
      'SELECT * FROM matches WHERE ' + where + ' ORDER BY ' + orders[sort_index] + ' LIMIT ? OFFSET ?',
      (*parameters, 100, offset))]
  for row in rows:
    row['result'] = json.loads(row['result'])
    row['metadata'] = store.replay_metadata(row['id'])
    row['has_replay'] = (Path(root) / (row['id'] + '.smr')).is_file()
  return rows, total


def refresh_history(app):
  from smash_demo.client.app.replay import ROOT
  root = getattr(app, 'replay_root', ROOT)
  rows, total = history_page(app.mastery_store, root, app.history_offset,
                             app.mypage_search, app.history_filter, app.history_sort)
  app.mypage_cache['history'] = rows
  app.mypage_cache['history_total'] = total


def refresh_snapshot(app, root=None):
  app.mypage_cache = snapshot(app.mastery_store, root or getattr(app, 'replay_root', None), app.history_offset)
  if app.mypage_tab == 2:
    refresh_history(app)


def handle_mypage(app, action, pg=None, assets=None):
  if app.clip_edit_field:
    if action == 'edit_cancel':
      app.clip_edit_field = app.clip_edit_text = app.clip_edit_id = ''
    elif action == 'edit_confirm':
      try:
        if app.mypage_tab == 2:
          app.mastery_store.update_replay_metadata(app.clip_edit_id, **{app.clip_edit_field: app.clip_edit_text})
          app.rating_error = 'リプレイ情報を更新しました'
        else:
          app.mastery_store.update_clip(app.clip_edit_id, **{app.clip_edit_field: app.clip_edit_text})
          app.rating_error = 'クリップを更新しました'
        app.clip_edit_field = app.clip_edit_text = app.clip_edit_id = ''
        refresh_snapshot(app)
      except (OSError, ValueError, sqlite3.Error) as exc:
        app.rating_error = f'クリップを更新できません: {exc}'
    return
  if action == 'search' and app.mypage_tab in (1, 2) and app.mypage_detail is None:
    app.mypage_searching = True
    return
  if action == 'sort' and app.mypage_tab == 1 and app.mypage_detail is None:
    app.mypage_sort = (app.mypage_sort + 1) % 5
    app.mypage_selection = 0
    return
  if action == 'sort' and app.mypage_tab == 2:
    app.history_sort = (app.history_sort + 1) % len(HISTORY_SORTS)
    app.history_offset = 0
    refresh_history(app)
    app.mypage_selection = 0
    return
  if action == 'sort' and app.mypage_tab == 7:
    app.statistics_graph = (app.statistics_graph + 1) % 3
    return
  if action == 'filter' and app.mypage_tab == 2:
    app.history_filter = (app.history_filter + 1) % len(HISTORY_FILTERS)
    app.history_offset = 0
    refresh_history(app)
    app.mypage_selection = 0
    return
  if action in ('previous_page', 'next_page') and app.mypage_tab == 2:
    maximum = max(0, (app.mypage_cache['history_total'] - 1) // 100 * 100)
    app.history_offset = max(0, min(maximum, app.history_offset + (-100 if action == 'previous_page' else 100)))
    refresh_history(app)
    app.mypage_selection = 0
    return
  if app.mypage_detail is not None:
    if action == 'back':
      app.mypage_detail = None
    elif action == 'confirm':
      app.mypage_search = character_name(app.mypage_detail['character']['id'])
      app.mypage_detail = None
      app.mypage_tab = 2
      app.mypage_selection = app.history_offset = 0
      app.history_filter = 0
      app.history_sort = 0
      refresh_history(app)
    return
  if action == "back":
    app.profile_import_pending = None
    app.state = "title"
    app.menu_stage, app.menu_cursor = "mode", 6
  elif action in ("left", "right"):
    app.profile_import_pending = None
    app.mypage_tab = (app.mypage_tab + (-1 if action == "left" else 1)) % 8
    app.mypage_selection = 0
    app.mypage_search = ''
    if app.mypage_tab == 2:
      app.history_offset = 0
      refresh_history(app)
    if app.mypage_tab == 7 and app.mypage_statistics is None:
      from smash_demo.client.app.mastery_statistics import summarize
      app.mypage_statistics = summarize(app.mastery_store)
    app.mypage_delete_pending = ''
  elif action in ("up", "down"):
    app.profile_import_pending = None
    maximum = (max(0, len(filtered_characters(app)) - 1) if app.mypage_tab == 1
               else max(0, len(filtered_history(app)) - 1) if app.mypage_tab == 2
               else max(0, len(app.mypage_cache['clips']) - 1) if app.mypage_tab == 3
               else 6 if app.mypage_tab == 4
               else len(app.mypage_cache['titles']) if app.mypage_tab == 5
               else max(0, len(app.mypage_cache['highlights']) - 1) if app.mypage_tab == 6 else 0)
    app.mypage_selection = min(maximum, max(0, app.mypage_selection + (-1 if action == "up" else 1)))
    app.mypage_delete_pending = ''
  elif action == "confirm" and app.mypage_tab == 4:
    store = app.mastery_store
    if app.mypage_selection == 0:
      app.state = "username"
    elif app.mypage_selection == 1:
      store.set_setting('auto_save_rate', not store.get_setting('auto_save_rate', True))
    elif app.mypage_selection == 2:
      store.set_setting('auto_cleanup', not store.get_setting('auto_cleanup', False))
    elif app.mypage_selection == 3:
      choices = (256, 512, 1024, 2048, 4096)
      current = store.get_setting('replay_limit', 1024 * 1024 * 1024) // (1024 * 1024)
      store.set_setting('replay_limit', choices[(choices.index(current) + 1) % len(choices)] * 1024 * 1024 if current in choices else choices[0] * 1024 * 1024)
    elif app.mypage_selection == 4:
      from smash_demo.client.app.replay import ROOT
      from smash_demo.client.app.replay_storage import cleanup
      try:
        result = cleanup(store, store.get_setting('replay_limit', 1024 * 1024 * 1024), getattr(app, 'replay_root', ROOT))
        app.rating_error = f"整理: {len(result['removed'])}件削除" + (' / 保護対象により上限超過' if result['over_limit'] else '')
      except (OSError, ValueError, sqlite3.Error) as exc:
        app.rating_error = f'整理に失敗しました: {exc}'
    elif app.mypage_selection == 5:
      speeds = ('normal', 'fast', 'instant')
      speed = store.get_setting('result_speed', 'normal')
      store.set_setting('result_speed', speeds[(speeds.index(speed) + 1) % len(speeds)] if speed in speeds else speeds[0])
    else:
      store.set_setting('auto_clip', not store.get_setting('auto_clip', False))
    if app.state == 'mypage':
      refresh_snapshot(app)
  elif action == 'confirm' and app.mypage_tab == 5:
    titles = app.mypage_cache['titles']
    title_id = '' if app.mypage_selection == 0 else titles[app.mypage_selection - 1]['id']
    app.mastery_store.equip_title(title_id)
    refresh_snapshot(app)
  elif action == 'confirm' and app.mypage_tab == 6:
    highlights = app.mypage_cache['highlights']
    if app.mypage_selection < len(highlights):
      item = highlights[app.mypage_selection]
      try:
        app.mastery_store.create_clip(item['match_id'], item['start_tick'], item['end_tick'], 'Highlight: ' + item['kind'])
        app.rating_error = 'ハイライトをクリップとして保存しました'
        refresh_snapshot(app)
      except (ValueError, sqlite3.Error, OSError) as exc:
        app.rating_error = f'クリップを保存できません: {exc}'
  elif action == "confirm" and app.mypage_tab == 2 and pg is not None:
    matches = filtered_history(app)
    if app.mypage_selection < len(matches):
      from smash_demo.client.app.replay import start_playback
      try:
        start_playback(app, matches[app.mypage_selection]['id'], pg, assets)
        app.rating_error = ''
      except (OSError, ValueError, KeyError, TypeError) as exc:
        app.rating_error = f"リプレイを再生できません: {exc}"
  elif action == "confirm" and app.mypage_tab == 3 and pg is not None:
    clips = app.mypage_cache['clips']
    if app.mypage_selection < len(clips):
      from smash_demo.client.app.replay import start_clip
      try:
        start_clip(app, clips[app.mypage_selection], pg, assets)
        app.rating_error = ''
      except (OSError, ValueError, KeyError, TypeError) as exc:
        app.rating_error = f"クリップを再生できません: {exc}"
  elif action in ("delete", "favorite") and app.mypage_tab == 2:
    rows = filtered_history(app)
    if app.mypage_selection < len(rows):
      row = rows[app.mypage_selection]
      match_id = row['id']
      try:
        if action == 'favorite':
          current = app.mastery_store.replay_metadata(match_id)
          app.mastery_store.update_replay_metadata(match_id, favorite=not current['favorite'])
        else:
          from smash_demo.client.app.replay import ROOT
          from smash_demo.client.app.replay_storage import delete_replay, is_clip_protected
          targets = sorted(app.selected_replays) if app.selected_replays else [match_id]
          token = '|'.join(targets)
          if any(is_clip_protected(app.mastery_store, target) for target in targets) and app.mypage_delete_pending != token:
            app.mypage_delete_pending = token
            app.rating_error = '関連クリップが再生不能になります。削除するには Delete をもう一度押してください'
            return
          for target in targets:
            delete_replay(app.mastery_store, target, confirm_clips=True, root=getattr(app, 'replay_root', ROOT))
            app.selected_replays.discard(target)
          app.mypage_delete_pending = ''
          app.rating_error = 'リプレイを削除しました。戦績と履歴は維持されます'
        refresh_snapshot(app)
      except (OSError, ValueError, sqlite3.Error) as exc:
        app.rating_error = f'リプレイを操作できません: {exc}'
  elif action == 'select' and app.mypage_tab == 2:
    rows = filtered_history(app)
    if app.mypage_selection < len(rows) and rows[app.mypage_selection]['has_replay']:
      match_id = rows[app.mypage_selection]['id']
      if match_id in app.selected_replays:
        app.selected_replays.remove(match_id)
      else:
        app.selected_replays.add(match_id)
      app.mypage_delete_pending = ''
  elif action in ('edit_title', 'edit_note') and app.mypage_tab == 2:
    rows = filtered_history(app)
    if app.mypage_selection < len(rows):
      row = rows[app.mypage_selection]
      app.clip_edit_field = 'title' if action == 'edit_title' else 'note'
      app.clip_edit_text = row['metadata'][app.clip_edit_field]
      app.clip_edit_id = row['id']
  elif action in ("delete", "favorite") and app.mypage_tab == 3:
    clips = app.mypage_cache['clips']
    if app.mypage_selection < len(clips):
      clip = clips[app.mypage_selection]
      if action == 'delete':
        app.mastery_store.delete_clip(clip['id'])
      else:
        app.mastery_store.favorite_clip(clip['id'])
      refresh_snapshot(app)
      app.mypage_selection = min(app.mypage_selection, max(0, len(app.mypage_cache['clips']) - 1))
  elif action in ('edit_title', 'edit_note', 'edit_range') and app.mypage_tab == 3:
    clips = app.mypage_cache['clips']
    if app.mypage_selection < len(clips):
      clip = clips[app.mypage_selection]
      if action == 'edit_range' and pg is not None:
        from smash_demo.client.app.replay import start_playback
        try:
          start_playback(app, clip['match_id'], pg, assets)
          app.replay_playback['editing_clip'] = clip['id']
          app.rating_error = 'C で新しい開始位置と終了位置を指定'
        except (OSError, ValueError, KeyError, TypeError) as exc:
          app.rating_error = f'クリップを編集できません: {exc}'
      elif action != 'edit_range':
        app.clip_edit_field = 'title' if action == 'edit_title' else 'note'
        app.clip_edit_text = clip[app.clip_edit_field]
        app.clip_edit_id = clip['id']
  elif action in ('export', 'import') and app.mypage_tab == 4:
    from smash_demo.client.app.replay_exchange import EXCHANGE
    from smash_demo.client.app.profile_exchange import export_profile, import_profile, inspect_profile
    exchange = Path(getattr(app, 'exchange_root', EXCHANGE))
    try:
      if action == 'export':
        profile = app.mastery_store.profile()
        path = export_profile(app.mastery_store, exchange / ('profile-' + profile['id'] + '.sqlite3'))
        app.rating_error = f'EXPORT: {path}'
        app.profile_import_pending = None
      else:
        path = exchange / 'profile-import.sqlite3'
        info = inspect_profile(path)
        if app.profile_import_pending != (str(path), info['sha256']):
          app.profile_import_pending = (str(path), info['sha256'])
          app.rating_error = f"{info['name']} / {info['matches']}戦 で上書き。リプレイ本体は別途必要。I でもう一度確定"
          return
        preserved = import_profile(app.mastery_store, path, info['sha256'])
        app.profile_import_pending = None
        app.player_name = app.mastery_store.profile()['name']
        app.history_offset = 0
        refresh_snapshot(app)
        app.rating_error = f'IMPORT 完了。旧データ: {preserved.name}'
    except (OSError, ValueError, sqlite3.Error) as exc:
      app.profile_import_pending = None
      app.rating_error = f'PROFILE EXCHANGE FAILED: {exc}'
  elif action in ('export', 'import') and app.mypage_tab in (2, 3):
    from smash_demo.client.app.replay import ROOT
    from smash_demo.client.app.replay_exchange import EXCHANGE, export_clip, export_replay, import_clip, import_replay
    root = getattr(app, 'replay_root', ROOT)
    exchange = Path(getattr(app, 'exchange_root', EXCHANGE))
    try:
      if action == 'export' and app.mypage_tab == 2:
        rows = filtered_history(app)
        if app.mypage_selection >= len(rows):
          return
        match_id = rows[app.mypage_selection]['id']
        path = export_replay(match_id, exchange / ('replay-' + match_id + '.smr'), root)
      elif action == 'export':
        rows = app.mypage_cache['clips']
        if app.mypage_selection >= len(rows):
          return
        clip_id = rows[app.mypage_selection]['id']
        path = export_clip(app.mastery_store, clip_id, exchange / ('clip-' + clip_id + '.smclip'), root)
      elif app.mypage_tab == 2:
        path = exchange / 'import.smr'
        import_replay(app.mastery_store, path, root)
      else:
        path = exchange / 'import.smclip'
        import_clip(app.mastery_store, path, root)
      app.history_offset = 0
      refresh_snapshot(app, root)
      app.rating_error = f"{'EXPORT' if action == 'export' else 'IMPORT'}: {path}"
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error, zipfile.BadZipFile) as exc:
      app.rating_error = f"{'EXPORT' if action == 'export' else 'IMPORT'} FAILED: {exc}"
  elif action == "confirm" and app.mypage_tab == 0:
    rows = app.mypage_cache['characters']
    if rows and rows[0]["points"]:
      app.mypage_tab, app.mypage_selection = 1, 0
      from smash_demo.client.app.mastery_statistics import summarize
      app.mypage_detail = {'character': rows[0], 'stats': summarize(app.mastery_store, rows[0]['id'])}
  elif action == "confirm" and app.mypage_tab == 1:
    rows = filtered_characters(app)
    if app.mypage_selection < len(rows):
      from smash_demo.client.app.mastery_statistics import summarize
      character = rows[app.mypage_selection]
      app.mypage_detail = {'character': character, 'stats': summarize(app.mastery_store, character['id'])}


def history(store, limit=100, offset=0):
  rows = store.history(limit, offset)
  for row in rows:
    row["result"] = json.loads(row["result"])
  return rows


def snapshot(store, root=None, history_offset=0):
  from smash_demo.client.app.replay import ROOT
  from smash_demo.client.app.replay_storage import size_report
  root = Path(root or ROOT)
  matches, history_total = history_page(store, root, history_offset)
  usage = {row['character']: (row['matches'], row['wins']) for row in store.db.execute(
      "SELECT character, COUNT(*) AS matches, SUM(CASE WHEN outcome='win' THEN 1 ELSE 0 END) AS wins FROM matches WHERE finished IS NOT NULL AND outcome IN ('win', 'loss', 'abandoned') GROUP BY character")}
  overall = store.db.execute("SELECT COUNT(*) AS matches, SUM(CASE WHEN outcome='win' THEN 1 ELSE 0 END) AS wins FROM matches WHERE finished IS NOT NULL AND outcome IN ('win', 'loss', 'abandoned')").fetchone()
  return {"profile": store.profile(), "characters": characters(store), "history": matches, 'usage': usage,
          'overall_matches': overall['matches'], 'overall_wins': overall['wins'] or 0,
          'history_total': history_total,
          'clip_match_ids': {row[0] for row in store.db.execute('SELECT DISTINCT match_id FROM clips')},
          "clips": store.clips(), 'storage': size_report(store, root),
          'auto_save_rate': store.get_setting('auto_save_rate', True),
          'auto_cleanup': store.get_setting('auto_cleanup', False),
          'replay_limit': store.get_setting('replay_limit', 1024 * 1024 * 1024),
          'result_speed': store.get_setting('result_speed', 'normal'), 'titles': store.titles(),
          'auto_clip': store.get_setting('auto_clip', False), 'highlights': store.highlights()}
