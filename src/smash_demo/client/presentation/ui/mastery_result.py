"""保存済みのレーティング結果を、精算と独立したカードとして描画する。"""
import math
import time
from fractions import Fraction

from smash_demo.client.app.mastery import rank_progress
from smash_demo.client.presentation.theme import CYAN, GREEN, RED, WHITE, YELLOW


def draw_mastery_result(pg, screen, app, assets):
  result = app.rating_result
  if not result:
    return
  duration = app.rating_anim_seconds
  progress = 1.0 if duration <= 0 else max(0.0, min(1.0, (time.monotonic() - app.rating_result_at) / duration))
  won = result['won']
  panel = pg.Rect(28, 78, 330, 548)
  pg.draw.rect(screen, (16, 23, 36), panel, border_radius=16)
  pg.draw.rect(screen, (83, 105, 130), panel, 1, border_radius=16)
  accent = (102, 219, 220) if won else (234, 112, 113)
  pg.draw.rect(screen, accent, (panel.x + 1, panel.y + 18, 4, 66), border_radius=2)

  def text(value, x, y, *, font=None, color=WHITE, width=None, right=False):
    rendered = (font or assets.font_s).render(str(value), True, color)
    if width and rendered.get_width() > width:
      rendered = pg.transform.smoothscale(rendered, (width, rendered.get_height()))
    screen.blit(rendered, rendered.get_rect(midright=(x, y)) if right else rendered.get_rect(midleft=(x, y)))

  def animated(before, after, begin, end):
    phase = max(0.0, min(1.0, (progress - begin) / (end - begin)))
    smooth = phase * phase * (3 - 2 * phase)
    return before + (after - before) * int(smooth * 10000) // 10000

  def line(label, value, y, visible=True, color=WHITE):
    text(label, panel.x + 20, y, color=(150, 166, 188), width=130)
    text(value if visible else '—', panel.right - 20, y, color=color, width=165, right=True)

  def gauge(points, previous, top, color, label):
    current, offset, width = rank_progress(max(0, points))
    old_rank = rank_progress(max(0, previous))[0]
    text(label, panel.x + 20, top, color=color)
    text(f"{current:,}", panel.x + 75, top, font=assets.font_m, color=WHITE, width=72)
    text(f"{points:,} pt", panel.right - 20, top, width=125, right=True)
    rect = pg.Rect(panel.x + 20, top + 15, panel.width - 40, 9)
    pg.draw.rect(screen, (44, 53, 70), rect, border_radius=4)
    if previous > points and progress < .8:
      _, old_offset, old_width = rank_progress(previous)
      ghost = rect.width if old_rank != current else rect.width * old_offset // old_width
      pg.draw.rect(screen, (158, 55, 63), (rect.x, rect.y, ghost, rect.height), border_radius=4)
    fill = max(0, min(rect.width, rect.width * offset // width))
    if fill:
      pg.draw.rect(screen, color, (rect.x, rect.y, fill, rect.height), border_radius=4)
      pg.draw.circle(screen, WHITE, (rect.x + fill, rect.centery), 2)
    change = ' UP' if current > old_rank else ' DOWN' if current < old_rank else ''
    text(f"NEXT {width - offset:,} pt{change}", panel.right - 20, top + 37,
         color=(148, 162, 180), width=220, right=True)

  text('RATING RESULT', panel.x + 20, 99, color=(146, 166, 185))
  text('VICTORY' if won else 'DEFEAT', panel.x + 20, 127, font=assets.font_m, color=accent)
  text(f"CPU Lv{app.cpu_level}", panel.right - 20, 127, color=(174, 188, 204), right=True)
  pg.draw.line(screen, (52, 66, 86), (panel.x + 20, 145), (panel.right - 20, 145))
  base = Fraction(str(result.get('base_reward', result['gross'])))
  base_display = f"{base.numerator // base.denominator:,}"
  line('基礎報酬' if assets.use_jp else 'BASE REWARD', base_display + ('  / 100s' if result.get('guaranteed_seconds') else ''), 161, not won or progress >= .08)
  line('GLvボーナス' if assets.use_jp else 'GLv BONUS', f"×{float(Fraction(result.get('glv_numerator', 1), result.get('glv_denominator', 1))):.1f}", 185, not won or progress >= .18)
  streak = result['streak']
  streak_color = YELLOW if streak >= 5 else CYAN if streak >= 3 else WHITE
  if streak >= 10:
    phase = time.monotonic() * 4
    streak_color = tuple(int(170 + 85 * math.sin(phase + shift)) for shift in (0, 2.1, 4.2))
  bonus = Fraction(result['multiplier_numerator'], result['multiplier_denominator'])
  scaled = (bonus.numerator * 2000 + bonus.denominator) // (2 * bonus.denominator)
  line('連勝ボーナス' if assets.use_jp else 'WIN STREAK', f"{streak}  /  ×{scaled // 1000}.{scaled % 1000:03d}", 209, not won or progress >= .28, streak_color)
  fixed = result.get('cpu_fixed_count', 0)
  line('CPU指定補正' if assets.use_jp else 'CPU SELECTION', f"{100 - 10 * fixed}%  /  {fixed} {'枠指定' if assets.use_jp else 'FIXED'}", 233, not won or progress >= .34)
  line('参加費' if assets.use_jp else 'ENTRY FEE', 'FREE' if not result['fee'] else f"-{result['fee']:,} pt", 257, not won or progress >= .38)

  pg.draw.rect(screen, (28, 42, 55), (panel.x + 16, 277, panel.width - 32, 54), border_radius=10)
  text('熟練度の増減' if assets.use_jp else 'MASTERY CHANGE', panel.x + 28, 290, color=(155, 176, 191))
  text(f"{result['delta']:+,} pt" if progress >= .46 or not won else '—', panel.right - 28, 309,
       font=assets.font_m, color=GREEN if result['delta'] >= 0 else RED, width=220, right=True)

  old, new = result['before'], result['after']
  mp = animated(old, new, .48, .73) if won else animated(old, new, .12, .65)
  gauge(mp, old, 354, (183, 137, 255), 'MR')
  before_total = result.get('total_before', old)
  after_total = result.get('total_after', before_total + result['delta'])
  total = animated(before_total, after_total, .68, .90) if won else animated(before_total, after_total, .15, .70)
  gauge(total, before_total, 423, (247, 207, 103), 'PR')
  pg.draw.line(screen, (52, 66, 86), (panel.x + 20, 480), (panel.right - 20, 480))
  line('ありがとうポイント' if assets.use_jp else 'THANK YOU', f"+{result['thanks']:,} pt", 499, progress >= .90 or (not won and progress >= .7), (255, 158, 192))
  if progress >= .90 and result.get('first_mr100'):
    text('MR100 FIRST / TITLE UNLOCKED', panel.x + 20, 526, color=YELLOW, width=280)
  elif progress >= .90 and (result.get('new_mr_record') or result.get('new_pr_record')):
    text('NEW RECORD', panel.x + 20, 526, color=YELLOW)
  recorder = getattr(app, 'replay_recorder', None)
  if recorder and progress >= .94:
    status = 'REPLAY FAILED' if recorder.failed else 'REPLAY SAVING' if recorder.thread.is_alive() else 'REPLAY SAVED'
    text(status, panel.x + 20, 553, color=RED if recorder.failed else CYAN)
  elif progress < 1:
    text('ENTER / SPACE: SKIP', panel.x + 20, 553, color=CYAN)
