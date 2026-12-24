"""保存済みプロフィール、マスタリーと履歴の表示。"""
from functools import lru_cache
from pathlib import Path
from smash_demo.client.app.mastery import rank, rank_progress
from smash_demo.client.app.character_ids import character_name
from smash_demo.client.app.mypage import filtered_characters, filtered_history, HISTORY_FILTERS, HISTORY_SORTS
from smash_demo.client.presentation.theme import CYAN, GREEN, RED, WHITE, YELLOW
from smash_demo.client.presentation.ui.menu_common import _make_overlay


@lru_cache(maxsize=32)
def _thumbnail(pg, path, _modified):
  return pg.image.load(path)


def draw_mypage(pg, screen, geom, app, assets, _controllers):
  screen.blit(_make_overlay(pg, geom, 235), (0, 0))
  cx = geom.center_x
  def line(value, y, color=WHITE, x=None, font=None):
    text = (font or assets.font_m).render(value, True, color)
    if text.get_width() > geom.width - 40:
      text = pg.transform.smoothscale(text, (geom.width - 40, text.get_height()))
    screen.blit(text, text.get_rect(center=(cx if x is None else x, y)))

  def gauge(y, numerator, denominator, color):
    width = min(500, geom.width - 80)
    rect = pg.Rect(cx - width // 2, y, width, 12)
    pg.draw.rect(screen, (43, 45, 55), rect, border_radius=5)
    amount = max(0, min(width, width * numerator // denominator))
    if amount:
      pg.draw.rect(screen, color, (rect.x, rect.y, amount, rect.height), border_radius=5)

  def thumbnail(match_id):
    path = Path(app.mastery_store.path).parent / 'thumbnails' / (match_id + '.png')
    if path.is_file():
      try:
        screen.blit(_thumbnail(pg, str(path), path.stat().st_mtime_ns), (geom.width - 180, 130))
      except (OSError, pg.error):
        pass

  line("MY PAGE", 52, CYAN, font=assets.font_l)
  names = ("PROFILE", "MASTERY", "HISTORY", "CLIPS", "SETTINGS", "TITLES", "HIGHLIGHTS", "STATS")
  line("    ".join(('[' + n + ']') if i == app.mypage_tab else n for i, n in enumerate(names)), 100, YELLOW, font=assets.font_s)
  profile = app.mypage_cache['profile']
  if not profile:
    line("No profile", 200, RED)
    return
  rows = app.mypage_cache['characters']
  if app.mypage_detail is not None:
    detail = app.mypage_detail
    character, stats = detail['character'], detail['stats']
    battles, wins = stats['matches'], stats['wins']
    rate = 100 * wins / battles if battles else 0
    contribution = 100 * character['points'] / profile['total'] if profile['total'] else 0
    line(f"{character_name(character['id'])}   MR {rank(character['points'])}   {character['points']:,} MP", 155, CYAN)
    line(f"BEST MR {character['best_mr']}   BEST MP {character['best_points']:,}   CONTRIBUTION {contribution:.1f}%", 195, WHITE, font=assets.font_s)
    line(f"MATCHES {battles}   WIN {wins}   LOSS {stats['losses']}   WIN RATE {rate:.1f}%", 230, WHITE, font=assets.font_s)
    avg = stats['win_seconds'] / wins if wins else 0
    fastest = f"{stats['fastest']:.1f}s" if stats['fastest'] is not None else '--'
    line(f"AVG WIN {avg:.1f}s   FASTEST {fastest}   MAX GLv {stats['highest_glv']}   MAX GAIN {stats['max_gain']:,}", 265, WHITE, font=assets.font_s)
    line(f"PERFECT {stats['perfects']}   BREAKS {stats['breaks']}   STREAK {character['streak']} / BEST {character['best_streak']}", 300, WHITE, font=assets.font_s)
    for i, (level, group) in enumerate(sorted(stats['cpu'].items())[:5]):
      winrate = 100 * group['wins'] / group['matches']
      line(f"CPU {level}: {group['wins']}/{group['matches']} ({winrate:.1f}%)", 340 + i * 27, WHITE, x=cx - 240, font=assets.font_s)
    teams = sorted(stats['teams'].items(), key=lambda item: -item[1]['matches'])[:3]
    for i, (team, group) in enumerate(teams):
      winrate = 100 * group['wins'] / group['matches']
      average = group['points'] / group['matches']
      label = f"{' / '.join(team[:2])}: {group['wins']}/{group['matches']} ({winrate:.0f}%) avg {average:.0f}"
      line(label, 340 + i * 27, WHITE, x=cx + 220, font=assets.font_s)
    opponents = sorted(stats['opponents'].items(), key=lambda item: -item[1]['matches'])[:2]
    for i, (team, group) in enumerate(opponents):
      line(f"VS {' / '.join(team)}: {group['wins']}/{group['matches']}", 425 + i * 25, WHITE, x=cx + 220, font=assets.font_s)
    points = stats['trend']
    if len(points) > 1:
      values = [point[1] for point in points]
      low, high = min(values), max(values)
      span = max(1, high - low)
      coords = [(int(100 + i * (geom.width - 200) / (len(values) - 1)),
                 int(540 - 80 * (value - low) / span)) for i, value in enumerate(values)]
      pg.draw.lines(screen, CYAN, False, coords, 2)
    line('ENTER / A: HISTORY    ESC / B: BACK', 635, YELLOW, font=assets.font_s)
    return
  if app.mypage_tab == 0:
    pr, progress, width = rank_progress(profile['total'])
    line(profile['name'], 158, WHITE, font=assets.font_l)
    line(f"TITLE: {profile['title'] or '---'}", 187, CYAN, font=assets.font_s)
    line(f"PR {pr}  /  BEST PR {profile['best_pr']}", 215, YELLOW)
    line(f"TOTAL MP {profile['total']:,}  /  NEXT {width-progress:,}", 255)
    gauge(273, progress, width, YELLOW)
    line(f"THANK YOU {profile['thanks']:,} pt   /   {profile['thanks']:,} s", 305, (255, 150, 190))
    battles, wins = app.mypage_cache['overall_matches'], app.mypage_cache['overall_wins']
    line(f"MATCHES {battles}  WINS {wins}  WIN RATE {100 * wins / battles if battles else 0:.1f}%", 335, WHITE, font=assets.font_s)
    top = rows[0]
    if top['points']:
      line(f"TOP MASTERY  {character_name(top['id'])}  MR {rank(top['points'])}  {top['points']:,} pt", 370, CYAN)
      from smash_demo.client.presentation.hud_renderer import _skill_motif
      icon = pg.transform.smoothscale(_skill_motif(pg, character_name(top['id'])), (36, 36))
      screen.blit(icon, (max(12, cx - 300), 350))
      line(f"BEST MR {top['best_mr']}    STREAK {top['streak']} / BEST {top['best_streak']}", 410)
      _, top_progress, top_width = rank_progress(top['points'])
      gauge(432, top_progress, top_width, (186, 126, 255))
      line(f"NEXT MR: {top_width - top_progress:,} pt", 462, CYAN, font=assets.font_s)
      line("ENTER / A: TOP MASTERY", 500, GREEN, font=assets.font_s)
    else:
      line("TOP MASTERY: ---", 370, CYAN)
  elif app.mypage_tab == 1:
    rows = filtered_characters(app)
    sort_names = ('MP DESC', 'MP ASC', 'USAGE', 'WIN RATE', 'CHARACTER ORDER')
    line(f"SORT {sort_names[app.mypage_sort]}  /  SEARCH {app.mypage_search or '---'}{'_' if app.mypage_searching else ''}",
         125, YELLOW, font=assets.font_s)
    selected = min(app.mypage_selection, len(rows) - 1)
    for i, row in enumerate(rows):
      marker = '> ' if i == selected else '   '
      line(f"{marker}{character_name(row['id'])}    MR {rank(row['points'])}    {row['points']:,} pt    BEST MR {row['best_mr']}    STREAK {row['streak']} / {row['best_streak']}",
           145 + i * 40, CYAN if i == selected else WHITE, font=assets.font_s)
    if not rows:
      line('NO CHARACTERS', 240, WHITE)
    line('R: SORT   /: SEARCH   ENTER: DETAILS', 565, GREEN, font=assets.font_s)
  elif app.mypage_tab == 2:
    matches = filtered_history(app)
    line(f"PAGE {app.history_offset // 100 + 1} / {max(1, (app.mypage_cache['history_total'] + 99) // 100)}    {HISTORY_SORTS[app.history_sort]} / {HISTORY_FILTERS[app.history_filter]} / {app.mypage_search or '---'}{'_' if app.mypage_searching else ''}",
         125, YELLOW, font=assets.font_s)
    start = max(0, min(app.mypage_selection, max(0, len(matches) - 1)) - 4)
    for index, match in enumerate(matches[start:start + 9]):
      result = match['result']
      marker = ('[x]' if match['id'] in app.selected_replays else '[ ]') + ('*' if match['metadata']['favorite'] else '') + ('▶' if match['has_replay'] else '-')
      title = match['metadata']['title'] or character_name(match['character'])
      line(f"{marker} {match['finished'][:10]}   {title}   CPU {match['cpu_level']}   {match['outcome'].upper()}   {result['delta']:+,} pt",
           150 + index * 42, CYAN if start + index == app.mypage_selection else WHITE, font=assets.font_s)
    if not matches:
      line("NO MATCHES", 240)
    else:
      selected_match = matches[min(app.mypage_selection, len(matches) - 1)]
      thumbnail(selected_match['id'])
      line('NOTE: ' + (selected_match['metadata']['note'] or '---'), 525, WHITE, font=assets.font_s)
      line("ENTER: PLAY  X: SELECT  PGUP/DN: PAGE  R: SORT  G: FILTER  /: SEARCH  N/M: EDIT  F: FAVORITE  DEL: DELETE  E/I: EXPORT/IMPORT", 565, GREEN, font=assets.font_s)
  elif app.mypage_tab == 3:
    clips = app.mypage_cache['clips']
    start = max(0, min(app.mypage_selection, max(0, len(clips) - 1)) - 4)
    for index, clip in enumerate(clips[start:start + 9]):
      duration = (clip['end_tick'] - clip['start_tick']) / 60
      line(f"{'* ' if clip['favorite'] else ''}{clip['created'][:10]}   {clip['title']}   {duration:.1f}s", 150 + index * 42,
           CYAN if start + index == app.mypage_selection else WHITE, font=assets.font_s)
    if not clips:
      line("NO CLIPS", 240)
    else:
      selected_clip = clips[min(app.mypage_selection, len(clips) - 1)]
      thumbnail(selected_clip['match_id'])
      line('NOTE: ' + (selected_clip['note'] or '---'), 525, WHITE, font=assets.font_s)
      line("ENTER: PLAY  R: TITLE  M: NOTE  V: RANGE  F: FAVORITE  DEL: DELETE  E/I: EXPORT/IMPORT", 565, GREEN, font=assets.font_s)
  elif app.mypage_tab == 5:
    titles = app.mypage_cache['titles']
    values = ['---'] + [item['id'] for item in titles]
    start = max(0, min(app.mypage_selection, len(values) - 1) - 4)
    for index, title in enumerate(values[start:start + 9]):
      selected = start + index == app.mypage_selection
      label = ('> ' if selected else '') + title + ('  [EQUIPPED]' if (title == profile['title'] or title == '---' and not profile['title']) else '')
      line(label, 150 + index * 42, CYAN if selected else WHITE, font=assets.font_s)
    line('ENTER / A: EQUIP', 565, GREEN, font=assets.font_s)
  elif app.mypage_tab == 6:
    highlights = app.mypage_cache['highlights']
    start = max(0, min(app.mypage_selection, max(0, len(highlights) - 1)) - 4)
    for index, item in enumerate(highlights[start:start + 9]):
      selected = start + index == app.mypage_selection
      line(f"{'> ' if selected else ''}{item['created'][:10]}  {item['kind']}  {item['tick'] / 60:.1f}s",
           150 + index * 42, CYAN if selected else WHITE, font=assets.font_s)
    line('ENTER / A: SAVE AS CLIP' if highlights else 'NO HIGHLIGHTS', 565, GREEN, font=assets.font_s)
  elif app.mypage_tab == 7:
    stats = app.mypage_statistics
    if stats is None:
      line('NO STATISTICS', 250)
    else:
      matches, wins = stats['matches'], stats['wins']
      rate = 100 * wins / matches if matches else 0
      average = stats['win_seconds'] / wins if wins else 0
      fastest = f"{stats['fastest']:.1f}s" if stats['fastest'] is not None else '--'
      line(f"MATCHES {matches}   WINS {wins}   LOSSES {stats['losses']}   WIN RATE {rate:.1f}%", 160, WHITE, font=assets.font_s)
      line(f"WIN AVG {average:.1f}s   FASTEST {fastest}   MAX GLv {stats['highest_glv']}   MAX GAIN {stats['max_gain']:,}", 195, WHITE, font=assets.font_s)
      line(f"PERFECT {stats['perfects']}   BREAKS {stats['breaks']}   ACTIVE TIME {stats['duration']:.1f}s", 230, WHITE, font=assets.font_s)
      for i, (level, group) in enumerate(sorted(stats['cpu'].items())[:5]):
        line(f"CPU {level}: {group['wins']}/{group['matches']}  FASTEST {group['fastest'] if group['fastest'] is not None else '--'}s",
             270 + i * 26, WHITE, font=assets.font_s)
      title = ('TOTAL MP', 'PR', 'THANK YOU')[app.statistics_graph]
      line(f"{title}  (R: CHANGE)", 420, CYAN, font=assets.font_s)
      values = [point[app.statistics_graph + 1] for point in stats['trend']]
      if len(values) > 1:
        low, high = min(values), max(values)
        span = max(1, high - low)
        coords = [(int(100 + i * (geom.width - 200) / (len(values) - 1)),
                   int(545 - 90 * (value - low) / span)) for i, value in enumerate(values)]
        pg.draw.lines(screen, CYAN, False, coords, 2)
  else:
    cache = app.mypage_cache
    storage = cache['storage']
    lines = (f"PLAYER NAME: {profile['name']}",
             f"AUTO SAVE RATE: {'ON' if cache['auto_save_rate'] else 'OFF'}",
             f"AUTO CLEANUP: {'ON' if cache['auto_cleanup'] else 'OFF'}",
             f"REPLAY LIMIT: {cache['replay_limit'] // (1024 * 1024):,} MiB",
             "CLEAN UP TO LIMIT", f"RESULT SPEED: {cache['result_speed'].upper()}",
             f"AUTO CLIP: {'ON' if cache['auto_clip'] else 'OFF'}")
    for index, value in enumerate(lines):
      line(('> ' if index == app.mypage_selection else '   ') + value, 160 + index * 37,
           CYAN if index == app.mypage_selection else WHITE)
    line(f"REPLAYS {storage['replay_count']} / CLIPS {storage['clip_count']}   REPLAY {storage['replay_bytes']:,} B",
         470, WHITE, font=assets.font_s)
    line(f"OTHER LOCAL DATA {storage['other_bytes']:,} B / TOTAL {storage['total_bytes']:,} B",
         500, WHITE, font=assets.font_s)
    line("ENTER: SELECT   E: EXPORT PROFILE   I: IMPORT PROFILE", 545, YELLOW, font=assets.font_s)
  line("LEFT / RIGHT: TAB     UP / DOWN: SELECT     ESC / B: BACK", 635, YELLOW, font=assets.font_s)
  if app.clip_edit_field:
    rect = pg.Rect(60, 235, geom.width - 120, 150)
    pg.draw.rect(screen, (22, 28, 42), rect, border_radius=8)
    pg.draw.rect(screen, CYAN, rect, 2, border_radius=8)
    line(f"EDIT {app.clip_edit_field.upper()}: {app.clip_edit_text[-100:]}_", 285, WHITE, font=assets.font_s)
    line('ENTER: SAVE    ESC: CANCEL', 335, YELLOW, font=assets.font_s)
  if app.rating_error:
    line(app.rating_error, 600, RED, font=assets.font_s)
  if app.mastery_store.backup_error:
    line("BACKUP FAILED: " + app.mastery_store.backup_error, 570, RED, font=assets.font_s)
