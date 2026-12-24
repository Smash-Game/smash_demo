"""保存済みのレート結果を時間に応じて表示する。精算は行わない。"""
import time
import math

from smash_demo.client.app.mastery import rank_progress
from smash_demo.client.presentation.theme import CYAN, GREEN, RED, WHITE, YELLOW


def draw_mastery_result(pg, screen, app, assets):
  result = app.rating_result
  if not result:
    return
  duration = app.rating_anim_seconds
  progress = 1.0 if duration <= 0 else max(0.0, min(1.0, (time.monotonic() - app.rating_result_at) / duration))
  won = result['won']
  x, y = 20, 150

  def text(value, row, color=WHITE):
    label = assets.font_s.render(value, True, color)
    screen.blit(label, (x, y + row * 29))

  def animated(before, after, begin, end):
    phase = max(0.0, min(1.0, (progress - begin) / (end - begin)))
    smooth = phase * phase * (3 - 2 * phase)
    return before + (after - before) * int(smooth * 10000) // 10000

  def gauge(points, row, color, previous=None):
    current, offset, width = rank_progress(max(0, points))
    rect = pg.Rect(x, y + row * 29, 270, 10)
    pg.draw.rect(screen, (55, 55, 65), rect, border_radius=4)
    if previous is not None and previous > points and progress < .8:
      old_rank, old_offset, old_width = rank_progress(previous)
      ghost = rect.width if old_rank != current else rect.width * old_offset // old_width
      pg.draw.rect(screen, (150, 48, 55), (rect.x, rect.y, ghost, rect.height), border_radius=4)
    fill = max(0, min(rect.width, rect.width * offset // width))
    if fill:
      pg.draw.rect(screen, color, (rect.x, rect.y, fill, rect.height), border_radius=4)
    return current

  text('VICTORY' if won else 'DEFEAT', 0, YELLOW if won else RED)
  if not won or progress >= .08:
    suffix = '  [100s]' if result.get('guaranteed_seconds') else ''
    text(f"BASE {result.get('base_reward', result['gross'])} pt{suffix}", 1)
  if not won or progress >= .18:
    text(f"GLv {result['glv']}  x{result.get('glv_numerator', 1)}/{result.get('glv_denominator', 1)}", 2)
  if not won or progress >= .28:
    streak = result['streak']
    streak_color = YELLOW if streak >= 5 else CYAN if streak >= 3 else WHITE
    if streak >= 10:
      phase = time.monotonic() * 4
      streak_color = tuple(int(170 + 85 * math.sin(phase + shift)) for shift in (0, 2.1, 4.2))
    text(f"STREAK {streak}  x{result['multiplier_numerator']}/{result['multiplier_denominator']}", 3, streak_color)
    if streak >= 20:
      pg.draw.circle(screen, streak_color, (x + 285, y + 3 * 29 + 8), 4 + int(2 * abs(math.sin(time.monotonic() * 4))))
  if not won or progress >= .38:
    text(f"FEE -{result['fee']:,} pt", 4)
  if not won or progress >= .46:
    text(f"CHANGE {result['delta']:+,} pt", 5, GREEN if result['delta'] >= 0 else RED)
  old, new = result['before'], result['after']
  mp = animated(old, new, .48, .73) if won else animated(old, new, .12, .65)
  text(f"MP {mp:,}", 6, (200, 155, 255))
  mr = gauge(mp, 7, (190, 120, 255), old)
  label = ' UP' if result['mr_after'] > result['mr_before'] and mr == result['mr_after'] else ' DOWN' if result['mr_after'] < result['mr_before'] and mr == result['mr_after'] else ''
  text(f"MR {mr}{label}", 8, (200, 155, 255))
  before_total = result.get('total_before', old)
  after_total = result.get('total_after', before_total + result['delta'])
  total = animated(before_total, after_total, .68, .90) if won else animated(before_total, after_total, .15, .70)
  text(f"TOTAL {total:,}", 9, YELLOW)
  pr = gauge(total, 10, YELLOW, before_total)
  label = ' UP' if result['pr_after'] > result['pr_before'] and pr == result['pr_after'] else ' DOWN' if result['pr_after'] < result['pr_before'] and pr == result['pr_after'] else ''
  text(f"PR {pr}{label}", 11, YELLOW)
  if progress >= .90 or (not won and progress >= .7):
    text(f"THANK YOU +{result['thanks']:,}", 12, (255, 150, 190))
    if result.get('first_mr100'):
      text('MR100 FIRST REACHED / TITLE UNLOCKED', 14, YELLOW)
    elif result.get('new_mr_record') or result.get('new_pr_record'):
      text('NEW RECORD', 14, YELLOW)
  if progress < 1:
    text('ENTER / SPACE: SKIP', 13, CYAN)
  recorder = getattr(app, 'replay_recorder', None)
  if recorder and progress >= .94:
    status = 'REPLAY FAILED' if recorder.failed else 'REPLAY SAVING' if recorder.thread.is_alive() else 'REPLAY SAVED'
    text(status, 13, RED if recorder.failed else CYAN)
