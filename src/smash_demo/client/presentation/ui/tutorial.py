"""Compact on-field tutorial objectives and active input bindings."""
import math
from smash_demo.shared.rules.skills import BOOOM_REMOTE_DELAY, FIXED_COOLDOWNS
from functools import lru_cache
from smash_demo.client.app.tutorial import LESSONS, category_indices, selection_indices, course_indices, tutorial_locks_player_movement, teaching_last_page, haste_result_review, manual_result_review, haste_practice_in_range, HASTE_PRACTICE_MIN, HASTE_PRACTICE_MAX
from smash_demo.client.app.tutorial_guides import DIFFICULTY, lesson_guide, exercise_count, preparation_pages
from smash_demo.client.input.controller import KEYBOARD_DEVICE, KEY_MOUSE_DEVICE
from smash_demo.client.presentation.theme import (
    CYAN, PANEL_BG, SKILL_COLORS, WHITE, YELLOW,
    single_hud_panel_bounds, single_skill_card_bounds, character_display_name,
)


DESCRIPTIONS = {
    "Power": ("攻撃力と相手へのST消費を強化", "攻撃力を一時的に強化"),
    "Rainbless": ("時間をかけてHPを回復", "HPを回復し、短いシールドを獲得"),
    "Speed": ("一定時間、移動速度を強化", "移動しながら使うとダッシュ"),
    "Giant": ("オーラ拡大・ST消費を軽減", "スタミナを回復"),
    "Haste": ("裂け目を設置し、再発動で帰還・斬撃", "スマッシュダメージを強化"),
    "Booom": ("ボールに爆弾を付け、再発動で起爆", "相手のST回復待ちを延長"),
    "Drinker": ("酒を飲み、シールドを獲得", "水を飲み、HPとSTを回復"),
    "Shrine Maiden": ("表示された加護を15秒発動", "ランダムな加護を8秒発動"),
    "Poisoner": ("毒ガスを撒き散らす7秒強化", "次の城への攻撃に毒を付与"),
    "Grim Reaper": ("HP減少で得た血の力を15秒間発揮", "攻撃力を高め、与えたダメージで回復"),
}
DESCRIPTIONS_EN = {
    "Power": ("Boost attack and enemy stamina drain", "Temporarily boost attack"),
    "Rainbless": ("Restore HP over time", "Restore HP and gain a short shield"),
    "Speed": ("Temporarily increase movement speed", "Dash while moving"),
    "Giant": ("Enlarge aura and reduce stamina cost", "Restore stamina"),
    "Haste": ("Place a rift; activate again to return and slash", "Boost smash damage"),
    "Booom": ("Attach a bomb; activate again to detonate", "Delay enemy stamina recovery"),
    "Drinker": ("Drink alcohol and gain a shield", "Drink water to restore HP and stamina"),
    "Shrine Maiden": ("Use the shown blessing for 15 seconds", "Gain a random blessing for 8 seconds"),
    "Poisoner": ("Emit lingering poison gas for 7s", "Poison the next castle hit"),
    "Grim Reaper": ("Use blood gained from HP loss", "Boost attack and heal from damage"),
}

INTRO_JP = {
    ("move", None): ("まずは自機だけを動かし、操作に慣れよう。", "光の目印を上・下・右の順に通過する。"),
    ("hit", None): ("中央から飛んでくるボールを、自機で弾いてみよう。", "相手は出てこないので、まずは当てる感覚をつかもう。"),
    ("defend", None): ("左側は自分の城。ボールが当たると自分のHPが減る。", "今回は球を弾かず、左上のHPが減る様子を見よう。"),
    ("lose", None): ("自分のHPが0になると敗北する。", "練習では残りHPが20。城に当たったときの変化を見よう。"),
    ("goal", None): ("右側は相手の城。HPを0にすると勝利する。", "練習では相手のHPを少なくしている。球を返して城を狙おう。"),
    ("stamina", None): ("球に触れるとSTを消費し、その分SPがたまる。", "ボールを返して、左上のSTとSPの変化を見よう。"),
    ("break", None): ("STが0になるとBreak。しばらく動きづらくなる。", "球を受けた後も移動し、遅さと復帰を体験しよう。"),
    ("sp", None): ("ボール接触でSPがたまり、50でスマッシュを使える。", "練習では満タン手前。球を返してSPを満たそう。"),
    ("smash", None): ("SPが満タンなら、飛んでいるボールを強化できる。", "打ち返してからスマッシュを使い、城へ当てよう。"),
    ("subs", None): ("減ったHPを回復し、青いシールドが付く様子を見よう。", "サブ2枠は待ち時間を共有。準備ができたらダッシュ。"),
    ("match", None): ("最後はCPUとの打ち合いで、覚えた操作を組み合わせよう。", "スキルを自由に使い、相手の城に2回当てる。"),
    ("main", "Power"): ("炎の力は攻撃力と相手へのスタミナ削りを高める。", "発動中にボールを打ち、強化された一撃を体験しよう。"),
    ("sub", "Power"): ("サブは短時間、攻撃力を高める。", "効果中にボールを打ってみよう。"),
    ("main", "Rainbless"): ("水の力で、減ったHPが少しずつ回復する。", "メインを使い、HPが回復する様子を見届けよう。"),
    ("sub", "Rainbless"): ("サブはHPを回復し、青いシールドで城へのダメージを防ぐ。", "使ったら球を弾かず城に当て、シールドの減りを見よう。"),
    ("main", "Speed"): ("風をまとい、一定時間すばやく動ける。", "発動して移動し、動くボールに追いついて返そう。"),
    ("sub", "Speed"): ("サブは移動方向へダッシュ。STを消費する。", "ボールに向かってダッシュし、間に合うように返そう。"),
    ("main", "Giant"): ("大きなオーラはボールを広い範囲で捉えられる。", "巨大化した状態でボールに触れよう。"),
    ("sub", "Giant"): ("サブは減ったスタミナを回復する。", "減少したSTを回復してみよう。"),
    ("main", "Haste"): ("裂け目を残し、離れた場所から再発動すると帰還して斬る。", "戻るタイミングを合わせ、動くボールに斬撃を当てよう。"),
    ("sub", "Haste"): ("サブはスマッシュのダメージを高める。", "強化してスマッシュを使い、相手の城に当てよう。"),
    ("main", "Booom"): ("打ち返した球に爆弾を付け、タイミングを見て起爆する。", "相手や城の近くで爆発させてダメージを与えよう。"),
    ("sub", "Booom"): ("サブは相手のスタミナ回復までの待ち時間を延ばす。", "発動して相手への効果を確認しよう。"),
    ("main", "Drinker"): ("飲酒でシールドを得るが、酔いすぎには注意。", "酒を飲んでシールドをまとい、ボールを返そう。"),
    ("sub", "Drinker"): ("水を飲むとHPとスタミナを回復する。", "減ったスタミナを水で回復しよう。"),
    ("main", "Shrine Maiden"): ("表示された加護を使おう。", "力・守・癒のいずれかが15秒続く。"),
    ("sub", "Shrine Maiden"): ("ランダムな加護を使おう。", "力・守・癒のいずれかが8秒続く。"),
    ("main", "Poisoner"): ("メインを発動して毒ガスを撒こう。", "全能力を強化し、既存の毒を増幅、毒ガスを残す。"),
    ("sub", "Poisoner"): ("サブを発動し敵城に命中させよう。", "効果中の次の城攻撃で毒を付与。"),
    ("main", "Grim Reaper"): ("Lv1でメインを発動しよう。", "HPが減るとブラッドポイントを獲得する。"),
    ("sub", "Grim Reaper"): ("ATKを高め、相手にダメージを与えよう。", "4秒間ATK+3、与えたHPダメージの30%回復。"),
}

BASIC_INSIGHTS = {
    "move": "自機は左側を守ります。移動して球を迎えに行こう。",
    "hit": "当たる位置で球の進む向きが変わります。",
    "defend": "自城への着弾で自分のHPが減ります。HPが0なら敗北です。",
    "lose": "自分のHPが0になると敗北。球を返して城を守ろう。",
    "goal": "相手のHPを0にすると勝利。自分のHPが0なら敗北です。",
    "stamina": "球から離れると約1秒後にST回復。接触で消費した分はSPになります。",
    "break": "Breakは約3秒。復帰するとSTが全回復します。",
    "sp": "SPが50たまると菱形が点灯し、次のストック分へ。",
    "smash": "スマッシュは次の接触まで、球の速度と城へのダメージを強化します。",
    "subs": "サブ1とサブ2はクールダウンを共有します。",
    "match": "基本を組み合わせて、相手の城を狙おう。",
}


def tutorial_focus_bounds(geom, tutorial):
  """Return the field, gauges and cards relevant to the current explanation."""
  kind, character = LESSONS[tutorial.index]
  field = (geom.field_left - 4, geom.field_top - 4,
           geom.field_right - geom.field_left + 8, geom.field_height + 8)

  def gauge(player, part):
    x, y, width, _ = single_hud_panel_bounds(geom, player)
    offset, height = {"hp": (0, 34), "st": (32, 25), "sp": (57, 25)}[part]
    return (x - 2, y + offset, width + 4, height)

  def card(slot, extra_top=0):
    x, y, width, height = single_skill_card_bounds(geom, slot)
    return (x - 7, y - 7 - extra_top, width + 14, height + 14 + extra_top)

  mode = tutorial.mode
  comparison = getattr(tutorial, "comparison", None)
  regions = []
  if mode in ("comparison_ready", "comparison_active") and comparison is not None:
    profile = comparison.profile
    if profile != "recovery":
      regions.append(field)
    if profile in ("castle", "enemy_stamina"):
      regions.append(gauge(2, "st" if profile == "enemy_stamina" or
                           (comparison.character == "Power" and comparison.phase == 1) else "hp"))
    if profile == "shield" or (profile == "recovery" and comparison.character in ("Rainbless", "Drinker")):
      regions.append(gauge(1, "hp"))
    if profile in ("aura", "movement") or (profile == "recovery" and
         (comparison.character == "Giant" or (comparison.character == "Drinker" and comparison.kind == "sub"))):
      regions.append(gauge(1, "st"))
    if comparison.character == "Drinker" and comparison.kind == "main":
      regions.extend((gauge(1, "st"), gauge(1, "sp")))
    if comparison.round == 1:
      regions.append(card(2 if comparison.kind == "main" else 0,
                          35 if comparison.character == "Drinker" and comparison.kind == "main" else 0))
      if comparison.character == "Haste" and comparison.kind == "sub":
        regions.append(card(3))
    elif comparison.character == "Haste" and comparison.kind == "sub":
      regions.append(card(3))
    return regions

  if kind in ("move", "hit"):
    return [field]
  if kind in ("defend", "lose", "goal"):
    return [field, gauge(2 if kind == "goal" else 1, "hp")]
  if kind in ("stamina", "break", "sp"):
    return [field, gauge(1, "st"), gauge(1, "sp")]
  if kind == "smash":
    return [field, gauge(1, "sp"), card(3)]
  if kind == "subs":
    regions = [gauge(1, "hp"), gauge(1, "st"), card(0), card(1)]
    if mode != "intro":
      regions.append(field)
    return regions
  if kind == "match":
    return [field, single_hud_panel_bounds(geom, 1), single_hud_panel_bounds(geom, 2)]
  if character:
    regions.append(card(2 if kind == "main" else 0,
                        35 if character == "Drinker" and kind == "main" else 0))
    if character == "Rainbless" or (character == "Drinker" and kind == "sub"):
      regions.append(gauge(1, "hp"))
    if character == "Giant" or (character == "Drinker" and kind == "sub"):
      regions.append(gauge(1, "st"))
    if character == "Drinker" and kind == "main":
      regions.extend((gauge(1, "hp"), gauge(1, "st"), gauge(1, "sp")))
    if character == "Booom" and kind == "sub":
      regions.append(gauge(2, "st"))
    if character == "Haste" and kind == "sub":
      regions.extend((gauge(1, "sp"), card(3)))
    # During live play the ball and opponent must remain visible even when
    # the explanation also calls attention to a gauge or skill card.
    if mode != "intro" or character not in ("Rainbless", "Drinker"):
      regions.append(field)
    return regions
  return [field]


@lru_cache(maxsize=8)
def _tutorial_film(pg, width, height, regions, opacity):
  film = pg.Surface((width, height), pg.SRCALPHA)
  film.fill((0, 0, 0, opacity))
  for bounds in regions:
    pg.draw.rect(film, (0, 0, 0, 0), pg.Rect(bounds), border_radius=7)
  return film


def draw_tutorial_spotlight(pg, screen, geom, tutorial, extra=()):
  regions = tuple(tutorial_focus_bounds(geom, tutorial)) + tuple(tuple(r) for r in extra)
  if not regions:
    return
  if tutorial.mode in ("intro", "comparison_ready"):
    opacity = 175
  elif getattr(tutorial, "comparison_no_ball", False):
    opacity = 125
  else:
    opacity = 70
  screen.blit(_tutorial_film(pg, geom.width, geom.height, regions, opacity), (0, 0))



def _comparison_number(value):
  return f"{value:.1f}" if abs(value - round(value)) > 0.04 else str(round(value))


def _comparison_label(label, jp):
  if jp:
    return label
  return {"城へのダメージ": "Castle damage", "攻撃力": "ATK", "防御力": "DEF", "ブラッドレベル": "Blood level", "相手のST消費": "Enemy ST spent",
          "スマッシュ追加MAG": "Smash bonus MAG", "爆発の発生": "Blast occurred",
          "オーラ半径": "Aura radius", "残りST": "Remaining ST", "移動時間（秒）": "Travel time (s)",
          "戻るまでの時間（秒）": "Return time (s)", "戻った距離": "Return distance",
          "着弾後のHP": "HP after hit", "吸収した量": "Shield absorbed", "相手の回復待ち（秒）": "Enemy regen delay (s)",
          "2秒後の相手ST": "Enemy ST after 2s", "2秒後のST": "ST after 2s", "2秒後のHP": "HP after 2s",
          "シールド": "Shield", "アルコール": "Alcohol"}.get(label, label)


def draw_comparison(pg, screen, geom, app, assets, controllers):
  t, c = app.tutorial, app.tutorial.comparison
  jp = assets.use_jp
  device = controllers.assignments[0]
  keyboard = device is None or device in (KEYBOARD_DEVICE, KEY_MOUSE_DEVICE)
  bindings = app.key_config.online_display_bindings(device)
  keys = bindings["keyboard_keys" if keyboard else "controller_buttons"]
  skill = keys[2 if c.kind == "main" else 0]
  active = c.round == 1
  color = SKILL_COLORS.get(c.character, CYAN)
  if t.mode in ("comparison_ready", "comparison_active"):
    if t.mode == "comparison_active" and c.profile in ("movement", "warp"):
      to_target = c.profile == "movement" or (c.phase == 0 and (c.round == 0 or c.used))
      marker = (round(c.anchor[0] + 110), round(c.anchor[1])) if to_target else tuple(round(x) for x in c.anchor)
      pg.draw.circle(screen, color, marker, 18, 2)
      pg.draw.circle(screen, WHITE, marker, 3)
    if c.profile == "castle":
      if c.character == "Poisoner" and c.phase == 1:
        action = "残留する毒ガスと毒ダメージを観察しよう"
      elif c.character == "Power" and c.kind == "main" and c.phase == 1:
        action = (f"相手が球を打つ前に [{skill}] を使おう" if active else "スキルを使わず、相手が球を打つのを見よう")
      elif c.character == "Haste":
        action = (f"球を返し、[{skill}] → [{keys[3]}] の順に使って城へ" if active else f"球を返し、[{keys[3]}] でスマッシュして城へ")
      elif c.character == "Booom":
        action = (f"球を返し、[{skill}] で爆弾を付けて城へ" if active else "スキルを使わず球を返し、相手の城に当てよう")
      else:
        action = (f"[{skill}] で強化し、球を返して城へ当てよう" if active else "スキルを使わず球を返し、相手の城に当てよう")
    elif c.profile == "aura":
      action = f"[{skill}] で巨大化し、球を受けよう" if active else "スキルを使わず、飛んでくる球を受けよう"
    elif c.profile == "movement":
      action = ((f"移動しながら [{skill}] でダッシュし、目印へ" if c.kind == "sub" else f"[{skill}] を使い、右の目印へ移動") if active else "スキルを使わず、右の目印へ移動")
    elif c.profile == "warp":
      action = ((f"開始位置で [{skill}] を押して裂け目を置こう" if not c.used else "右の目印まで移動しよう" if c.phase == 0 else f"準備ができたら [{skill}] でもとの位置へ") if active else ("右の目印まで移動しよう" if c.phase == 0 else "歩いてもとの目印へ戻ろう"))
    elif c.profile == "shield":
      action = (f"[{skill}] で回復し、球を弾かず城で受けよう" if active else "スキルを使わず、球を弾かず城で受けよう")
    elif c.profile == "enemy_stamina":
      action = (f"相手が打つ前に [{skill}] を使い、相手STを見よう" if active else "スキルを使わず、相手の打球とSTを見よう")
    else:
      action = (f"[{skill}] を使い、2秒後の変化を見よう" if active else "スキルを使わず、2秒間の変化を見よう")
    if not jp:
      action = ((f"Use [{skill}] and complete the same exercise" if active else "Complete the exercise without using the skill"))
    heading = (("比較 2/2  スキルあり" if active else "比較 1/2  スキルなし") if jp else ("COMPARISON 2/2  WITH SKILL" if active else "COMPARISON 1/2  WITHOUT SKILL"))
    if t.mode == "comparison_ready":
      rect = pg.Rect(0, 0, min(880, geom.width - 80), 260)
      rect.center = (geom.center_x, geom.center_y_int)
      pg.draw.rect(screen, (19, 27, 42), rect, border_radius=10)
      pg.draw.rect(screen, color, rect, 2, border_radius=10)
      note = ("位置・球・HP・STを揃えて比べます。" if jp else "Both passes start with matching conditions.")
      prompt = (("Enter：開始" if keyboard else "下ボタン：開始") if jp else ("Enter: Start" if keyboard else "Bottom: Start"))
      for value, font, y, tint in ((heading, assets.font_m, 27, color), (action, assets.font_m, 91, WHITE), (note, assets.font_s, 143, WHITE), (prompt, assets.font_s, 207, YELLOW)):
        text = font.render(value, True, tint)
        if text.get_width() > rect.width - 40:
          text = pg.transform.smoothscale(text, (rect.width - 40, text.get_height()))
        screen.blit(text, text.get_rect(centerx=rect.centerx, top=rect.top + y))
      return
    rect = pg.Rect(0, 0, min(860, geom.width - 50), 118)
    rect.midtop = (geom.center_x, geom.field_top + 10)
    panel = pg.Surface(rect.size, pg.SRCALPHA)
    panel.fill((*PANEL_BG, 225))
    screen.blit(panel, rect.topleft)
    pg.draw.rect(screen, color, rect, 2, border_radius=8)
    baseline = " / ".join(f"{_comparison_label(label, jp)}: {_comparison_number(value)}" for label, value in c.baseline)
    line = (("通常時  " if jp else "BASELINE  ") + baseline) if active and baseline else ("同じ条件で、まず通常時を試します" if jp else "First try without the skill")
    if tutorial_locks_player_movement(t, app.ball, app.p1):
      line += "  /  観察中は移動不可" if jp else "  /  Movement locked while observing"
    for value, font, y, tint in ((heading, assets.font_m, 8, color), (action, assets.font_m, 41, YELLOW), (line, assets.font_s, 81, WHITE)):
      text = font.render(value, True, tint)
      if text.get_width() > rect.width - 28:
        text = pg.transform.smoothscale(text, (rect.width - 28, text.get_height()))
      screen.blit(text, text.get_rect(centerx=rect.centerx, top=rect.top + y))
    return
  shade = pg.Surface((geom.width, geom.height), pg.SRCALPHA)
  shade.fill((6, 12, 23, 190))
  screen.blit(shade, (0, 0))
  rect = pg.Rect(0, 0, min(880, geom.width - 80), 330)
  rect.center = (geom.center_x, geom.center_y_int)
  pg.draw.rect(screen, (19, 27, 42), rect, border_radius=10)
  pg.draw.rect(screen, color, rect, 2, border_radius=10)
  if t.mode == "comparison_transition":
    heading = "次は相手のSTへの影響" if jp else "NEXT: ENEMY STAMINA"
    lines = [("城へのダメージを記録しました。" if jp else "Castle damage recorded.", WHITE),
             ("比較用にスキルを使える状態へ戻し、相手のST消費も調べます。" if jp else "The skill is reset for a controlled enemy ST test.", WHITE)]
  elif t.mode == "comparison_failed":
    heading = "条件を揃えてもう一度" if jp else "TRY THE SAME SETUP AGAIN"
    lines = [("狙った効果が届く前に結果が出ました。" if jp else "The result occurred before the required effect.", WHITE),
             ("決定で同じ条件から再挑戦できます。" if jp else "Confirm to retry from the same setup.", WHITE)]
  elif t.mode == "comparison_between":
    heading = "スキルなしの結果" if jp else "WITHOUT SKILL"
    lines = [(f"{_comparison_label(label, jp)}   {_comparison_number(value)}", WHITE) for label, value in c.baseline]
    lines.append(("次は同じ条件でスキルを使います。" if jp else "Next: the same setup with the skill.", YELLOW))
  else:
    heading = "スキルなし  ↔  スキルあり" if jp else "WITHOUT SKILL  ↔  WITH SKILL"
    lines = [(f"{_comparison_label(name, jp)}    {_comparison_number(old)}  →  {_comparison_number(new)}", WHITE)
             for (name, old), (_, new) in zip(c.baseline, c.enhanced)]
    info = lesson_guide(c.kind, c.character)
    notes = (info.concept[0 if jp else 1], info.hint[0 if jp else 1])
    lines.extend((note, YELLOW) for note in notes)
  header = assets.font_m.render(heading, True, color)
  screen.blit(header, header.get_rect(center=(rect.centerx, rect.top + 34)))
  for index, (value, tint) in enumerate(lines):
    text = assets.font_s.render(value, True, tint)
    if text.get_width() > rect.width - 40:
      text = pg.transform.smoothscale(text, (rect.width - 40, text.get_height()))
    screen.blit(text, text.get_rect(center=(rect.centerx, rect.top + 95 + index * 37)))
  if t.mode == "comparison_result":
    prompt = (("Enter：実戦へ　Backspace：比較をやり直す" if keyboard else "下ボタン：実戦へ　右ボタン：比較をやり直す") if jp else ("Enter: Practice   Backspace: Compare again" if keyboard else "Bottom: Practice   Right: Compare again"))
  else:
    prompt = ("Enter：次へ" if keyboard else "下ボタン：次へ") if jp else ("Enter: Continue" if keyboard else "Bottom: Continue")
  text = assets.font_s.render(prompt, True, YELLOW)
  screen.blit(text, text.get_rect(center=(rect.centerx, rect.bottom - 32)))


def _lesson_name(kind, character, jp):
  if character:
    return f"{character_display_name(character)}  /  " + (("メイン" if kind == "main" else "サブ") if jp else kind.upper())
  return ({"move": "移動", "hit": "打球", "defend": "自城とHP", "lose": "HPが0になると", "goal": "相手の城と勝利", "stamina": "STとSP", "break": "Break", "sp": "SPをためる", "smash": "スマッシュ", "subs": "サブ1・2", "match": "総合 / CPU実戦"} if jp else
          {"move": "MOVE", "hit": "HIT", "defend": "YOUR CASTLE & HP", "lose": "ZERO HP & DEFEAT", "goal": "ENEMY CASTLE & WIN", "stamina": "ST & SP", "break": "BREAK", "sp": "CHARGE SP", "smash": "SMASH", "subs": "SUB SKILLS", "match": "FINAL / CPU MATCH"})[kind]


def draw_stage_select(pg, screen, geom, app, assets, controllers):
  t = app.tutorial
  jp = assets.use_jp
  shade = pg.Surface((geom.width, geom.height), pg.SRCALPHA)
  shade.fill((8, 14, 25, 240))
  screen.blit(shade, (0, 0))
  heading_text = (("チュートリアル" if t.category is None else "基本チュートリアル" if t.category == "basic" else "キャラチュートリアル") if jp else ("TUTORIAL" if t.category is None else "BASIC TUTORIAL" if t.category == "basic" else "CHARACTER TUTORIAL"))
  heading = assets.font_l.render(heading_text, True, WHITE)
  screen.blit(heading, heading.get_rect(center=(geom.center_x, 48)))
  sub = assets.font_s.render(("練習する内容を選ぼう" if t.category is None else "練習したいステージを選ぼう") if jp else ("Choose a category" if t.category is None else "Choose a lesson"), True, CYAN)
  screen.blit(sub, sub.get_rect(center=(geom.center_x, 86)))
  if t.category is None:
    for index, label in enumerate((("基本チュートリアル", "キャラチュートリアル") if jp else ("BASIC TUTORIAL", "CHARACTER TUTORIAL"))):
      rect = pg.Rect(geom.center_x - 420 + index * 430, 205, 410, 160)
      selected = index == t.category_cursor
      pg.draw.rect(screen, (38, 54, 71) if selected else (20, 29, 42), rect, border_radius=10)
      pg.draw.rect(screen, CYAN if selected else (61, 76, 91), rect, 3 if selected else 1, border_radius=10)
      label_text = assets.font_m.render(label, True, WHITE)
      screen.blit(label_text, label_text.get_rect(center=(rect.centerx, rect.top + 55)))
      caption = (("操作・城・HP・ST・SP・勝敗" if index == 0 else "キャラごとのメイン・サブ") if jp else ("Controls, castles, HP, ST, SP and victory" if index == 0 else "Each character's main and sub skills"))
      detail_text = assets.font_s.render(caption, True, (170, 191, 200))
      if detail_text.get_width() > rect.width - 24:
        detail_text = pg.transform.smoothscale(detail_text, (rect.width - 24, detail_text.get_height()))
      screen.blit(detail_text, detail_text.get_rect(center=(rect.centerx, rect.top + 105)))
    hint = ("左右：選択　Enter / 下ボタン：決定　Esc / 右ボタン：戻る" if jp else "Left/right: Select   Enter / Bottom: Confirm   Esc / Right: Back")
    text = assets.font_s.render(hint, True, YELLOW)
    screen.blit(text, text.get_rect(center=(geom.center_x, geom.height - 42)))
    return
  width, gap = 348, 16
  left = geom.center_x - (width * 3 + gap * 2) // 2
  indices = selection_indices(t.category)
  for index, lesson_index in enumerate(indices):
    kind, character = LESSONS[lesson_index]
    row, column = divmod(index, 3)
    rect = pg.Rect(left + column * (width + gap), 112 + row * 63, width, 54)
    color = SKILL_COLORS.get(character, CYAN)
    selected = lesson_index == t.index
    pg.draw.rect(screen, (38, 54, 71) if selected else (20, 29, 42), rect, border_radius=8)
    pg.draw.rect(screen, color if selected else (61, 76, 91), rect, 2 if selected else 1, border_radius=8)
    pg.draw.rect(screen, color, (rect.x + 1, rect.y + 8, 3, rect.height - 16))
    label = assets.font_m.render(character_display_name(character) if character else _lesson_name(kind, character, jp), True, WHITE if selected else (188, 200, 207))
    max_label = rect.width - (108 if character else 58)
    if label.get_width() > max_label:
      label = pg.transform.smoothscale(label, (max_label, label.get_height()))
    screen.blit(label, label.get_rect(midleft=(rect.left + 18, rect.centery)))
    if character:
      # Draw actual star shapes: works in both Japanese and fallback fonts.
      for star in range(5):
        draw_difficulty_star(pg, screen, (rect.right - 80 + star * 15, rect.centery), 6,
                             (250, 210, 90) if star < DIFFICULTY[character] else (78, 88, 105),
                             star < DIFFICULTY[character])
    else:
      number = assets.font_s.render(f"{index + 1:02}", True, color)
      screen.blit(number, number.get_rect(midright=(rect.right - 14, rect.centery)))
  kind, character = LESSONS[t.index]
  if character:
    difficulty = DIFFICULTY[character]
    lang = 0 if jp else 1
    preview = pg.Rect(left, 378, width*3+gap*2, 220)
    pg.draw.rect(screen, (20,29,42), preview, border_radius=10)
    pg.draw.rect(screen, SKILL_COLORS[character], preview, 1, border_radius=10)
    x, y, w = preview.x+22, preview.y+16, preview.width-44
    label = (f"{character}  |  習得難易度 {difficulty}/5（強さとは無関係）" if jp else f"{character}  |  Learning difficulty {difficulty}/5 (not power)")
    y = _text_block(screen, assets.font_m, label, x, y, w, SKILL_COLORS[character], jp)
    for slot in ("main", "sub"):
      info = lesson_guide(slot, character)
      prefix = ("メイン" if slot == "main" else "サブ") if jp else slot.title()
      y = _text_block(screen, assets.font_m, f"{prefix}：{info.title[lang]}", x, y+10, w, WHITE, jp)
      y = _text_block(screen, assets.font_s, info.concept[lang], x, y+1, w, (171,193,207), jp)
    lines = ()
  elif jp:
    lines = INTRO_JP[(kind, character)]
  elif character:
    lines = (DESCRIPTIONS_EN[character][0 if kind == "main" else 1], "Practice this skill in the arena.")
  else:
    lines = ({"move": "Learn how to move your player.", "hit": "Return the incoming ball.", "defend": "See what happens when your castle is hit.", "lose": "See what happens when your HP reaches zero.", "goal": "Reduce the enemy castle HP to zero.", "stamina": "Watch stamina and SP change on a hit.", "break": "Experience Break and recovery.", "sp": "Charge SP by returning the ball.", "smash": "Power up a ball in flight.", "subs": "Try both sub skills and their shared cooldown.", "match": "Combine your skills against the CPU."}[kind], "Complete the objective in the arena.")
  for index, line in enumerate(lines):
    text = assets.font_s.render(line, True, WHITE if index == 0 else (170, 191, 200))
    if text.get_width() > geom.width - 120:
      text = pg.transform.smoothscale(text, (geom.width - 120, text.get_height()))
    screen.blit(text, text.get_rect(center=(geom.center_x, 575 + index * 25)))
  device = controllers.assignments[0]
  keyboard = device is None or device in (KEYBOARD_DEVICE, KEY_MOUSE_DEVICE)
  hint = (("方向キー / WASD：選択　Enter：決定　Esc：戻る" if keyboard else "スティック：選択　下ボタン：決定　右ボタン：戻る") if jp else
          ("Arrows / WASD: Select    Enter: Start    Esc: Back" if keyboard else "Stick: Select    Bottom: Start    Right: Back"))
  rendered = assets.font_s.render(hint, True, YELLOW)
  screen.blit(rendered, rendered.get_rect(center=(geom.center_x, geom.height - 42)))


def draw_tutorial(pg, screen, geom, app, assets, controllers):
  t = getattr(app, "tutorial", None)
  if t is None:
    return
  if app.state == "tutorial_select":
    draw_stage_select(pg, screen, geom, app, assets, controllers)
    return
  if app.state != "playing":
    return
  if t.mode in ("intro", "active", "success", "comparison_ready", "comparison_active"):
    extra = ()
    if t.course and not t.mode.startswith("comparison_"):
      extra = _course_targets(pg, geom, app, lesson_guide(*LESSONS[t.index], t.variant))
    draw_tutorial_spotlight(pg, screen, geom, t, extra)
  if t.mode.startswith("comparison_"):
    draw_comparison(pg, screen, geom, app, assets, controllers)
    return
  if t.course:
    draw_guided_course(pg, screen, geom, app, assets, controllers)
    return
  jp = assets.use_jp
  kind, character = LESSONS[t.index]
  device = controllers.assignments[0]
  keyboard = device is None or device in (KEYBOARD_DEVICE, KEY_MOUSE_DEVICE)
  bindings = app.key_config.online_display_bindings(device)
  def binding(index):
    return bindings["keyboard_keys" if keyboard else "controller_buttons"][index]
  if t.complete:
    title = "チュートリアル完了！" if jp else "TUTORIAL COMPLETE"
    instruction = "決定でタイトルへ" if jp else "Confirm to return to title"
    detail, color = "", CYAN
  elif kind == "move":
    title = "基本 1　移動" if jp else "BASICS 1  MOVEMENT"
    instruction = ("WASDで移動しよう" if keyboard else "左スティックで移動しよう") if jp else ("Move with WASD" if keyboard else "Move with the left stick")
    instruction = (("光の目印へ移動：上 → 下 → 右" if jp else "Reach the markers: up, down, then right"))
    move_key = ("WASD" if keyboard else ("左スティック" if jp else "Left stick"))
    detail, color = f"{move_key}   {t.phase + 1} / 3", CYAN
  elif kind == "hit":
    title = "基本 2　打球" if jp else "BASICS 2  HIT"
    instruction = "中央から飛んでくるボールを弾こう" if jp else "Return the ball coming from the center"
    detail, color = ("自機を動かしてボールに触れる" if jp else "Move into the incoming ball"), CYAN
  elif kind == "defend":
    title = "自城とHP" if jp else "YOUR CASTLE & HP"
    instruction = "動かずに、ボールが左の城に当たるのを見よう" if jp else "Watch the ball hit your left castle"
    detail, color = ("城に当たると左上の自分のHPが減る" if jp else "Your HP decreases when your castle is hit"), CYAN
  elif kind == "lose":
    title = "HPが0になると" if jp else "ZERO HP & DEFEAT"
    instruction = "球が左の城に当たるのを見よう" if jp else "Watch the ball hit your left castle"
    detail, color = ("練習ではHPを20に設定。0になると敗北" if jp else "Practice: HP is 20. At zero HP, you lose"), CYAN
  elif kind == "goal":
    title = "相手の城と勝利" if jp else "ENEMY CASTLE & WIN"
    instruction = "ボールを返して右の城に当てよう" if jp else "Return the ball into the right castle"
    detail, color = ("練習では相手HPを20に設定。0にすれば勝利" if jp else "Practice: enemy HP is 20. Reduce it to zero to win"), CYAN
  elif kind == "stamina":
    title = "STとSP" if jp else "STAMINA & SP"
    instruction = "球を返して、STとSPの変化を見よう" if jp else "Return the ball and watch ST and SP"
    detail, color = ("接触でSTを消費し、その分SPがたまる" if jp else "Ball contact consumes ST and charges SP"), CYAN
  elif kind == "break":
    title = "Break" if jp else "BREAK"
    instruction = (("残りわずかなSTで球を受けよう" if t.phase == 0 else "移動して遅さを確認し、復帰を待とう") if jp else ("Return the ball with low stamina" if t.phase == 0 else "Move to feel the slowdown, then recover"))
    detail, color = ("Break中は移動が遅くオーラ無効。約3秒で復帰" if jp else "Break slows movement and disables aura for about 3s"), CYAN
  elif kind == "sp":
    title = "SPをためる" if jp else "CHARGE SP"
    instruction = "球を返してSPを満タンにしよう" if jp else "Return the ball to fill SP"
    detail, color = ("練習ではSPを47から開始。50でスマッシュ可能" if jp else "Practice starts at 47 SP. Smash is ready at 50"), CYAN
  elif kind == "smash":
    title = "基本 3　スマッシュ" if jp else "BASICS 3  SMASH"
    if t.phase == 0:
      instruction = "まずボールを右の城へ弾こう" if jp else "First hit the ball toward the right castle"
    elif t.phase == 1:
      instruction = f"飛んでいる間に [{binding(3)}] でスマッシュ！" if jp else f"Press [{binding(3)}] while the ball is flying!"
    else:
      instruction = "強化したボールを城に当てよう" if jp else "Land the powered ball on the castle"
    detail, color = ("次の接触まで速度・ダメージが上がる" if jp else "Speed and damage rise until the next contact"), CYAN
  elif kind == "subs":
    title = "基本 4　サブ1・2" if jp else "BASICS 4  SUB SKILLS"
    if t.phase == 0:
      instruction = f"[{binding(0)}] で回復を使おう" if jp else f"Use recovery with [{binding(0)}]"
    else:
      instruction = f"再使用可能になったら、移動しながら [{binding(1)}] でダッシュ" if jp else f"When ready, move and dash with [{binding(1)}]"
    detail = ("HP回復＋青いシールド。サブの待ち時間は共通" if jp else "Restore HP and gain a blue shield; sub cooldown is shared")
    color = CYAN
  elif kind == "match":
    title = "総合　CPU実戦" if jp else "FINAL  CPU MATCH"
    instruction = "スキルを使って、相手の城に2回当てよう" if jp else "Use your skills and hit the enemy castle twice"
    detail = (f"城への命中 {min(t.phase, 2)} / 2" if jp else f"Castle hits {min(t.phase, 2)} / 2")
    color = CYAN
  else:
    title = f"{character_display_name(character)}  /  " + (("メイン" if kind == "main" else "サブ") if jp else kind.upper())
    index = 2 if kind == "main" else 0
    instruction = (f"[{binding(index)}] でスキルを使おう" if jp else f"Use skill [{binding(index)}]")
    if kind == "main" and character == "Haste" and t.phase == 1:
      instruction = "裂け目から離れよう" if jp else "Move away from the rift"
    elif kind == "main" and character == "Haste" and t.phase == 3:
      instruction = "斬撃をボールに当てよう" if jp else "Hit the ball with the slash"
    elif kind == "main" and character == "Booom" and t.phase:
      instruction = (f"相手や城の近くで [{binding(index)}] をもう一度" if jp else f"Press [{binding(index)}] near the opponent or castle")
    elif kind == "main" and character == "Haste" and t.phase:
      instruction = (f"球の位置を見て [{binding(index)}] をもう一度" if jp else f"Time the ball and press [{binding(index)}] again")
    elif t.phase and character in ("Power", "Giant"):
      instruction = "効果中にボールを打とう" if jp else "Hit the ball while the effect is active"
    elif kind == "main" and t.phase and character == "Speed":
      instruction = ("効果中に移動しよう" if t.phase == 1 else "風が続く間にボールを返そう") if jp else ("Move while the effect is active" if t.phase == 1 else "Return the ball while boosted")
    elif kind == "sub" and t.phase and character == "Speed":
      instruction = "ダッシュを生かしてボールを返そう" if jp else "Use your dash to return the ball"
    elif kind == "main" and t.phase and character == "Drinker":
      instruction = "シールドがある間にボールを返そう" if jp else "Return the ball while shielded"
    elif t.phase and character == "Haste" and kind == "sub":
      instruction = ((f"[{binding(3)}] でスマッシュ！" if t.phase == 1 else "強化球を相手の城へ当てよう") if jp else (f"Smash with [{binding(3)}]!" if t.phase == 1 else "Land the smash on the castle"))
    elif character == "Rainbless" and kind == "sub" and t.phase == 1:
      instruction = "球を弾かず、シールドで城のダメージを受けよう" if jp else "Let the ball hit your castle and watch the shield absorb damage"
    elif character == "Rainbless" and kind == "main" and app.p1.heal_timer > 0:
      instruction = "HPが回復していく様子を見よう" if jp else "Watch your HP recover"
    detail = (DESCRIPTIONS if jp else DESCRIPTIONS_EN)[character][0 if kind == "main" else 1]
    color = SKILL_COLORS.get(character, CYAN)
  if character is None and not t.complete:
    basic_position = category_indices("basic").index(t.index) + 1
    title = (f"基本 {basic_position}　{_lesson_name(kind, None, True)}" if jp else f"BASICS {basic_position}  {_lesson_name(kind, None, False)}")
  if kind == "move" and t.mode == "active":
    sx, sy = t.start_position
    mx, my = ((sx, sy - 80), (sx, sy + 80), (sx + 115, sy + 80))[t.phase]
    pulse = 1 + 2 * math.sin(app.match_elapsed * 5)
    pg.draw.circle(screen, CYAN, (round(mx), round(my)), round(17 + pulse), 2)
    pg.draw.circle(screen, YELLOW, (round(mx), round(my)), 3)
  if t.mode == "success":
    instruction = (f"シールドで {t.absorbed:.0f} ダメージを吸収！" if jp else f"Shield absorbed {t.absorbed:.0f} damage!") if t.absorbed else ("達成！" if jp else "OBJECTIVE COMPLETE")
    if t.success_ready:
      detail = (("Enter：OK" if keyboard else "下ボタン：OK") if jp else
                ("Enter: OK" if keyboard else "Bottom button: OK"))
    else:
      detail = ("ボールの行方を見届けよう" if t.success_waits_for_ball else "効果を確認しよう") if jp else ("Watch the ball" if t.success_waits_for_ball else "Watch the effect")
  elif t.mode == "active" and t.attempt_elapsed < 2.0 and t.feedback:
    detail = ("タイミングを見てもう一度！" if jp else "Try again when ready!")
  if t.mode in ("intro", "cleared", "complete"):
    if t.mode != "intro":
      shade = pg.Surface((geom.width, geom.height), pg.SRCALPHA)
      shade.fill((6, 12, 23, 175))
      screen.blit(shade, (0, 0))
    rect = pg.Rect(0, 0, min(820, geom.width - 80), 264)
    rect.center = (geom.center_x, geom.center_y_int)
    panel = pg.Surface(rect.size, pg.SRCALPHA)
    panel.fill((19, 27, 42, 240))
    screen.blit(panel, rect.topleft)
    pg.draw.rect(screen, color, rect, 2, border_radius=10)
    pg.draw.line(screen, color, (rect.left + 25, rect.top + 66), (rect.right - 25, rect.top + 66), 1)
    if t.mode == "intro":
      heading = title
      if jp:
        lines = INTRO_JP[(kind, character)]
      elif character:
        lines = (DESCRIPTIONS_EN[character][0 if kind == "main" else 1], "Complete the objective in the arena.")
      else:
        lines = (instruction, detail)
      prompt = (("Enter：練習開始" if keyboard else "下ボタン：練習開始") if jp else ("Enter: Start" if keyboard else "Bottom button: Start"))
    elif t.mode == "cleared":
      heading = "達成！" if jp else "OBJECTIVE COMPLETE"
      result = ((f"シールドが {t.absorbed:.0f} ダメージを吸収した！" if jp else f"The shield absorbed {t.absorbed:.0f} damage!") if t.absorbed else (BASIC_INSIGHTS[kind] if jp and character is None else ("もう一度練習することもできます。" if jp else "You can retry this lesson any time.")))
      lines = (title, result)
      prompt = ("左右：選択　Enter：決定" if keyboard else "左右：選択　下ボタン：決定") if jp else ("Left/right: Select    Enter: Confirm" if keyboard else "Left/right: Select    Bottom: Confirm")
    else:
      heading = "チュートリアル完了！" if jp else "TUTORIAL COMPLETE"
      lines = (("基本チュートリアルをクリア！" if t.category != "character" else "キャラチュートリアルをクリア！") if jp else ("Basic tutorial complete!" if t.category != "character" else "Character tutorial complete!"),
               "選択画面から別の練習もできます。" if jp else "Choose another lesson from the selection screen.")
      prompt = (("Enter：ステージ選択へ" if keyboard else "下ボタン：ステージ選択へ") if jp else ("Enter: Stage select" if keyboard else "Bottom: Stage select"))
    for value, font, ypos, tint in ((heading, assets.font_m, 24, color),
                                    (lines[0], assets.font_m, 91, WHITE),
                                    (lines[1], assets.font_s, 134, WHITE),
                                    (prompt, assets.font_s, 238 if t.mode == "cleared" else 208, YELLOW)):
      rendered = font.render(value, True, tint)
      if rendered.get_width() > rect.width - 40:
        rendered = pg.transform.smoothscale(rendered, (rect.width - 40, rendered.get_height()))
      screen.blit(rendered, rendered.get_rect(centerx=rect.centerx, top=rect.top + ypos))
    if t.mode == "cleared":
      for index, label in enumerate((("次へ", "もう一度", "戻る") if jp else ("NEXT", "RETRY", "BACK"))):
        button = pg.Rect(rect.centerx - 295 + index * 200, rect.top + 171, 190, 48)
        selected = index == t.clear_selection
        pg.draw.rect(screen, (42, 71, 81) if selected else (26, 35, 48), button, border_radius=6)
        pg.draw.rect(screen, color if selected else (91, 106, 120), button, 2 if selected else 1, border_radius=6)
        text = assets.font_m.render(label, True, WHITE if selected else (161, 177, 187))
        screen.blit(text, text.get_rect(center=button.center))
    return
  width, height = min(800, geom.width - 50), 118
  rect = pg.Rect(0, 0, width, height)
  rect.midtop = (geom.center_x, geom.field_top + 10)
  panel = pg.Surface(rect.size, pg.SRCALPHA)
  panel.fill((*PANEL_BG, 220))
  screen.blit(panel, rect.topleft)
  pg.draw.rect(screen, color, rect, 2, border_radius=8)
  indices = category_indices(t.category or ("basic" if character is None else "character"))
  if t.index not in indices:
    indices = category_indices("basic" if character is None else "character")
  progress = assets.font_s.render(f"{indices.index(t.index) + 1} / {len(indices)}", True, color)
  screen.blit(progress, progress.get_rect(topright=(rect.right - 14, rect.top + 10)))
  for text, font, y, text_color in ((title, assets.font_m, 9, color),
                                     (instruction, assets.font_m, 41, YELLOW),
                                     (detail, assets.font_s, 79, WHITE)):
    rendered = font.render(text, True, text_color)
    if rendered.get_width() > width - 36:
      rendered = pg.transform.smoothscale(rendered, (width - 36, rendered.get_height()))
    if t.mode == "success" and t.success_ready and text == detail:
      button = rendered.get_rect(centerx=rect.centerx, top=rect.top + y).inflate(28, 10)
      pg.draw.rect(screen, (40, 73, 83), button, border_radius=5)
      pg.draw.rect(screen, color, button, 1, border_radius=5)
    screen.blit(rendered, rendered.get_rect(centerx=rect.centerx, top=rect.top + y))
  if not t.complete and t.mode != "success":
    exit_hint = ("Esc：ステージ選択  /  Tab：中断" if keyboard else "START：中断・やり直し") if jp else ("Esc: Stage select  /  Tab: Pause" if keyboard else "START: Pause / Retry")
    if tutorial_locks_player_movement(t, app.ball, app.p1):
      exit_hint = ("観察中：移動不可  /  " if jp else "Movement locked  /  ") + exit_hint
    text = assets.font_s.render(exit_hint, True, (155, 171, 185))
    screen.blit(text, text.get_rect(bottomright=(rect.right - 10, rect.bottom - 4)))


def draw_difficulty_star(pg, screen, center, radius, color, filled=True):
  points = [(center[0] + math.cos(i * math.pi / 5 - math.pi / 2) * radius * (1 if i % 2 == 0 else .44),
             center[1] + math.sin(i * math.pi / 5 - math.pi / 2) * radius * (1 if i % 2 == 0 else .44))
            for i in range(10)]
  pg.draw.polygon(screen, color, points, 0 if filled else 1)


def _wrap_lines(font, value, width, jp):
  """Wrap by character in Japanese, by word otherwise; don't squish text."""
  tokens = list(value) if jp else value.split()
  sep = "" if jp else " "
  result, line = [], ""
  for token in tokens:
    candidate = line + (sep if line else "") + token
    if line and font.size(candidate)[0] > width:
      # Avoid a stray Japanese punctuation mark at the start of a line.
      if jp and token in "。、，．！？)]）］」』" and len(line)>1:
        result.append(line[:-1])
        line = line[-1]+token
      else:
        result.append(line)
        line = token
    else:
      line = candidate
  if line:
    result.append(line)
  return result


def _text_block(screen, font, value, x, y, width, color, jp, gap=3):
  for line in _wrap_lines(font, value, width, jp):
    screen.blit(font.render(line, True, color), (x, y))
    y += font.get_linesize() + gap
  return y


def _arrow(pg, screen, source, target, color):
  dx, dy = target[0]-source[0], target[1]-source[1]
  length = math.hypot(dx, dy)
  if length < 12:
    return
  ux, uy = dx/length, dy/length
  end = target
  pg.draw.line(screen, color, source, end, 2)
  pg.draw.polygon(screen, color, [end, (end[0]-ux*12-uy*5, end[1]-uy*12+ux*5),
                                  (end[0]-ux*12+uy*5, end[1]-uy*12-ux*5)])


def _outlined_target(pg, screen, pos, radius, color, elapsed):
  radius = round(radius + 2 * math.sin(elapsed * 6))
  pg.draw.circle(screen, color, pos, max(7, radius), 2)
  for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
    pg.draw.line(screen, color, (pos[0]+dx*(radius+6), pos[1]+dy*(radius+6)),
                 (pos[0]+dx*(radius+13), pos[1]+dy*(radius+13)), 2)


def draw_haste_timing_zone(pg, screen, assets, rift, ready=False):
  """Highlight the timing area without drawing the ball's direction."""
  rx,ry = rift
  zone = pg.Rect(round(rx+HASTE_PRACTICE_MIN), round(ry-34),
                 HASTE_PRACTICE_MAX-HASTE_PRACTICE_MIN, 68)
  pg.draw.rect(screen, YELLOW if ready else (148,168,190), zone, 3 if ready else 1, border_radius=8)
  label = assets.font_s.render("再発動の目安" if assets.use_jp else "Recast zone", True,
                               YELLOW if ready else (200,215,230))
  screen.blit(label, label.get_rect(midbottom=(zone.centerx,zone.y-5)))


def _course_instruction(app, jp, keys):
  """Only the immediate action is shown in the HUD. Context stays below it."""
  t, p, ball = app.tutorial, app.p1, app.ball
  kind, character = LESSONS[t.index]
  idx = 0 if jp else 1
  def lang(a, b): return (a, b)[idx]
  slot = keys[2 if kind == "main" else 0]
  if t.mode == "success":
    if haste_result_review(t):
      return (lang("敵城に着弾！ ダメージを確認", "Castle hit! Inspect the damage"),
              t.success_summary[idx] if t.success_summary else "")
    if manual_result_review(t):
      return (lang("成功！ 結果を見てから決定", "Success! Inspect, then confirm"),
              t.success_summary[idx] if t.success_summary else "")
    return lang("成功！ 次の練習へ", "Great! Next exercise"), (t.success_summary[idx] if t.success_summary else lang("効果を見届けよう", "Observe the result"))
  if not character:
    if kind == "move":
      direction = (lang("上", "up"), lang("下", "down"), lang("右", "right"))[min(t.phase, 2)]
      action = lang(f"光る目印へ移動：{direction}", f"Move to the marker: {direction}")
    elif kind == "hit":
      action = lang("球を弾こう", "Return the ball")
    elif kind == "smash":
      action = (lang("まず球を返そう", "First return the ball") if t.phase == 0 else
                lang(f"球が停止中：[{keys[3]}] でスマッシュ", f"Ball paused: press [{keys[3]}] to smash") if t.phase == 1 else
                lang("城への着弾を見よう", "Watch the castle impact"))
    elif kind == "subs":
      action = (lang(f"[{keys[0]}] で回復", f"Press [{keys[0]}] to heal") if t.phase == 0 else
                lang("両サブの待ち時間が終わるまで待とう", "Wait for the shared sub cooldown") if p.slot_cooldowns[1] > 0 else
                lang(f"方向入力しながら [{keys[1]}]", f"Hold a direction + [{keys[1]}]"))
    elif kind == "match":
      action = lang("CPUとの短い対戦：敵のHPを0に！", "Short CPU match: reduce enemy HP to zero!")
    elif kind == "break" and t.phase:
      action = lang("Break中の移動と復帰を確認", "Feel Break movement and wait for recovery")
    else:
      action = {"defend": lang("左の城への着弾を観察", "Watch your castle take a hit"),
                "lose": lang("HPが0になる様子を観察", "Watch HP reach zero"),
                "goal": lang("返球して右の城を攻撃", "Return the ball into the enemy castle"),
                "stamina": lang("球を返してST・SPを見る", "Return and watch ST/SP"),
                "break": lang("残り少ないSTで球を受ける", "Return with low ST"),
                "sp": lang("球を返してスマッシュを準備", "Return to charge smash")}.get(kind, lang("球を返そう","Return the ball"))
    note = BASIC_INSIGHTS.get(kind, "") if jp else {
      "move":"Move toward the incoming ball.", "hit":"Contact position changes its direction.",
      "defend":"Castle impact lowers HP.", "lose":"Zero HP means defeat.",
      "goal":"Zero enemy HP means victory.", "stamina":"Contact spends ST and charges SP; rest to regenerate.",
      "break":"Depleted ST causes Break; recovery restores ST.", "sp":"Charge from contact; spend a stock to smash.",
      "smash":"Smash boosts ball speed and damage.", "subs":"Both sub skills share a cooldown.",
      "match":"Apply everything you learned."}[kind]
    return action, note
  info = lesson_guide(kind, character, t.variant)
  if character == "Haste" and kind == "main":
    if t.phase == 0:
      action = lang(f"[{slot}] で裂け目を設置", f"[{slot}] Place a rift")
    elif t.phase == 1:
      action = lang("光る目印まで移動しよう", "Move to the highlighted marker")
    elif t.phase == 2:
      if p.slot_cooldowns[2] > 0:
        action = lang("帰還できるまで待とう", "Wait for return to become ready")
      elif t.variant and haste_practice_in_range(app):
        action = lang(f"今！ [{slot}] で帰還・斬撃", f"Now! [{slot}] Return & slash")
      elif t.variant:
        action = lang(f"球が光る枠に入ったら [{slot}]", f"When the ball enters the zone, press [{slot}]")
      else:
        action = lang(f"[{slot}] で帰還", f"[{slot}] Return to the rift")
    elif t.phase == 4:
      action = lang("返した球が敵城に着くまで見よう", "Watch the returned ball reach the castle")
    else:
      action = lang("斬撃と球を観察", "Watch the slash and ball")
  elif character == "Booom" and kind == "main":
    action = (lang(f"[{slot}] で爆弾を装着", f"[{slot}] Attach a bomb") if t.phase == 0 else
              lang("球が爆風の届く位置へ移動中", "Ball travelling into blast range") if t.serve_gate != "detonate" else
              lang("DETONATE! の表示まで待とう", "Wait for DETONATE!") if not ball.booom_remote_requested and p.slot_cooldowns[2] > FIXED_COOLDOWNS[2]-BOOOM_REMOTE_DELAY else
              lang(f"DETONATE! [{slot}] で起爆", f"DETONATE! Press [{slot}]"))
  elif character == "Haste" and kind == "sub":
    action = (lang(f"[{slot}] で魔力を強化", f"[{slot}] Boost magic") if t.phase == 0 else
              lang("強化中に球を返そう", "Return the ball while boosted") if t.phase == 1 and t.serve_gate != "smash" else
              lang(f"球が停止中：[{keys[3]}] でスマッシュ", f"Ball paused: press [{keys[3]}]") if t.phase == 1 else lang("城への着弾を見よう", "Watch the impact"))
  elif character == "Grim Reaper" and kind == "main" and t.variant:
    action = info.action[idx]
  elif character == "Poisoner" and kind == "main" and t.variant:
    action = info.action[idx] if not t.phase else lang("毒で敵のHPが徐々に減る", "Watch poison drain enemy HP")
  elif character == "Poisoner" and t.phase:
    action = lang("毒で敵のHPが徐々に減る", "Watch poison drain enemy HP")
  elif character == "Drinker" and kind == "main" and t.variant and t.phase:
    action = lang("Breakからの復帰を確認", "Observe recovery from Break")
  elif character == "Rainbless" and kind == "sub" and t.phase:
    action = lang("城に着弾するシールドを観察", "Watch the shield absorb the hit")
  elif character == "Speed" and kind == "sub":
    action = (lang(f"球へ方向入力 + [{slot}]", f"Toward ball + [{slot}] to dash") if t.phase==0
              else lang("ダッシュで球を返そう", "Return the ball with the dash"))
  else:
    action = f"[{slot}]  {info.action[idx]}"
  if character=="Haste" and kind=="main" and t.phase==2:
    note = lang("カードがREADYになると右奥から球が飛んでくるよ。", "The serve starts from the far right when the card is ready.") if t.variant and t.serve_gate else lang("球は止まらず近づいてくる。枠に入るタイミングを見よう。", "The ball keeps moving. Anticipate its arrival in the zone.") if t.variant else lang("カードが斬撃記号・READYに変わったら再入力。","Recast when the slash motif and READY appear.")
  elif t.serve_gate == "haste_ready":
    note = lang("裂け目から離れて帰還準備をすると、右奥からサーブされる。", "Move away and get ready; then the ball serves from far right.")
  elif haste_result_review(t) and t.phase == 4:
    note = lang("斬撃で加速した球の軌道と、着弾時のHP変化を確認。", "Observe the accelerated ball and the HP change at impact.")
  elif t.serve_gate:
    note = lang("球は練習用に停止中。準備してから発動。","Practice ball is paused. Activate when ready.")
  else:
    note = info.hint[idx] if t.retry_count else info.concept[idx]
  return action, note


def _course_targets(pg, geom, app, info):
  t, p, ball = app.tutorial, app.p1, app.ball
  kind, character = LESSONS[t.index]
  focus = info.focus if info else {
      "defend":"hp", "lose":"hp", "goal":"enemy_hp", "stamina":"st", "break":"st", "sp":"sp",
      "smash":"sp", "subs":"hp", "match":"enemy_hp"}.get(kind, "ball")
  targets = []
  def gauge(side, offset, height):
    x,y,w,_ = single_hud_panel_bounds(geom, side)
    targets.append(pg.Rect(x, y+offset, w, height))
  if focus in ("hp", "hp_st"):
    gauge(1, 0, 34)
  if focus in ("st", "hp_st"):
    gauge(1, 32, 25)
  if focus in ("sp", "blood", "poison", "blessing"):
    gauge(1, 57, 27)
  if focus in ("enemy_st",):
    gauge(2, 32, 25)
  if focus in ("enemy_hp", "poison") or haste_result_review(t) and t.phase >= 4:
    gauge(2, 0, 34)
  if character and not (character in ("Poisoner","Grim Reaper") and kind == "main" and t.variant):
    slot = 2 if kind == "main" else 0
    rect = pg.Rect(single_skill_card_bounds(geom, slot))
    if focus == "alcohol":
      rect = pg.Rect(rect.x, rect.y-35, rect.width, rect.height+35)
    targets.append(rect)
  elif kind in ("smash", "subs"):
    targets.append(pg.Rect(single_skill_card_bounds(geom, 3 if kind == "smash" else min(t.phase,1))))
  return targets


def draw_guided_course(pg, screen, geom, app, assets, controllers):
  t, p, ball = app.tutorial, app.p1, app.ball
  kind, character = LESSONS[t.index]
  jp = assets.use_jp
  lang = 0 if jp else 1
  device = controllers.assignments[0]
  keyboard = device is None or device in (KEYBOARD_DEVICE, KEY_MOUSE_DEVICE)
  bindings = app.key_config.online_display_bindings(device)
  keys = bindings["keyboard_keys" if keyboard else "controller_buttons"]
  info = lesson_guide(kind, character, t.variant)
  color = SKILL_COLORS.get(character, CYAN)
  sequence = course_indices(t)
  step = sequence.index(t.index) + 1
  if character:
    step = sum(exercise_count(*LESSONS[i]) for i in sequence if i < t.index) + t.variant + 1
    total = sum(exercise_count(*LESSONS[i]) for i in sequence)
    title = f"{character} / {info.title[lang]}"
  else:
    total = len(sequence)
    title = _lesson_name(kind, None, jp)
  action, note = _course_instruction(app, jp, keys)
  if kind == "move":
    if device == KEY_MOUSE_DEVICE:
      movement = "マウス" if jp else "Mouse"
    elif keyboard:
      movement = "/".join(pg.key.name(k).upper() for k in app.key_config.keyboard_move_keys)
    else:
      movement = "左スティック" if jp else "Left stick"
    action = f"{movement}：{action}" if jp else f"{movement}: {action}"
  targets = _course_targets(pg, geom, app, info)
  # Make the important HUD area visible even when the ordinary spotlight
  # dims the background; active play never hides the ball or opponent.
  if t.mode in ("intro","review"):
    from smash_demo.client.presentation.ui.tutorial_demo import draw_demo, draw_teaching_page
    pages=preparation_pages(kind,character,t.variant)
    last=teaching_last_page(t)
    page=min(t.teaching_page,last)
    if t.mode=="review":
      prompt = (("Enter：練習に戻る　← →：説明を切替　Esc：選択へ" if jp else "Enter: Resume / Left-right: Pages / Esc: Selection") if keyboard else
                 ("下ボタン：練習に戻る　左右：説明を切替　左ボタン：やり直し" if jp else "Bottom: Resume / Stick left-right: Pages / Left: Retry"))
    else:
      forward=("次の説明へ" if page<last else "実践へ") if jp else ("Next page" if page<last else "Practice")
      prompt = ((f"Enter：{forward}　← →：説明を切替　Esc：選択へ" if jp else f"Enter: {forward} / Left-right: Pages / Esc: Selection") if keyboard else
                (f"下ボタン：{forward}　左右：説明を切替　右ボタン：選択へ" if jp else f"Bottom: {forward} / Stick left-right: Pages / Right: Selection"))
    if page<last:
      draw_teaching_page(pg,screen,geom,app,assets,controllers,pages[page],title,step,total,
                         page+1,last+1,color,prompt,keys,text_block=_text_block)
      return
    concept = info.concept[lang] if info else (INTRO_JP[(kind,None)][0] if jp else note)
    hint = info.hint[lang] if info else note
    if last:
      title += f"  |  説明 {last+1}/{last+1}" if jp else f"  |  Guide {last+1}/{last+1}"
    # Always preview the first action, not the current live/review phase.
    if character=="Haste" and kind=="main":
      action=f"[{keys[2]}] で裂け目を設置し、離れてからカードを確認。" if jp else f"Place a rift with [{keys[2]}], move away, then read the card."
    draw_demo(pg,screen,geom,app,assets,controllers,title,action,concept,hint,prompt,
              step,total,color,text_block=_text_block)
    return
  if t.complete:
    rect = pg.Rect(0, 0, min(840, geom.width - 60), 300)
    rect.center = (geom.center_x, geom.center_y_int)
    pg.draw.rect(screen, (16, 26, 40), rect, border_radius=16)
    pg.draw.rect(screen, color, rect, 2, border_radius=16)
    x, w = rect.x+30, rect.width-60
    y = _text_block(screen, assets.font_l, "修了！" if jp else "Course complete!", x, rect.y+23, w, color, jp)
    summary = ("このキャラクターの基本性能を体験しました。別のキャラは選択画面から選んでください。" if jp else "You've practiced this character's core abilities. Choose another character from the menu.") if character else ("基本操作を学びました。次は対戦で遊んでみよう。" if jp else "You learned the basics. Try a match next.")
    _text_block(screen, assets.font_m, summary, x, y+16, w, WHITE, jp)
    _text_block(screen, assets.font_s, "決定：選択画面へ" if jp else "Confirm: return to selection", x, rect.bottom-32, w, YELLOW, jp)
    return

  # The central top gap is reserved for the lesson HUD; do not cover play.
  left = single_hud_panel_bounds(geom, 1)[0]+single_hud_panel_bounds(geom, 1)[2]+8
  right = single_hud_panel_bounds(geom, 2)[0]-8
  rect = pg.Rect(left, 4, right-left, geom.field_top-12)
  pg.draw.rect(screen, (15,24,39), rect, border_radius=10)
  pg.draw.rect(screen, color, rect, 1, border_radius=10)
  x, w = rect.x+12, rect.width-24
  y = _text_block(screen, assets.font_s, f"{step}/{total}  {title}", x, rect.y+5, w, color, jp, 0)
  action = action.rstrip("。")
  action_font = assets.font_m if assets.font_m.size(action)[0] <= w else assets.font_s
  y = _text_block(screen, action_font, action, x, y+2, w, YELLOW if t.mode != "success" else (95,235,158), jp, 0)
  # Long contextual explanations are shown in a lower unobstructed strip
  # only while the player is reading or retrying; the top stays actionable.
  note_lines = _wrap_lines(assets.font_s, note, w, jp)
  for line in note_lines:
    if y+assets.font_s.get_linesize() > rect.bottom-4:
      break
    y = _text_block(screen, assets.font_s, line, x, y+1, w, (190,208,225), jp, 0)
  pg.draw.rect(screen, color, (rect.x+4, rect.bottom-3, round((rect.width-8)*step/total), 2))
  for target in targets:
    pg.draw.rect(screen, color, target.inflate(6,6), 2, border_radius=5)
  # Small moving pointers, never a full-screen arrow across the rally.
  if kind == "move":
    sx, sy = t.start_position
    point = ((sx,sy-80),(sx,sy+80),(sx+115,sy+80))[min(t.phase,2)]
    _outlined_target(pg, screen, point, 17, YELLOW, t.attempt_elapsed)
    _arrow(pg, screen, (p.x,p.y), point, YELLOW)
  elif character == "Haste" and kind == "main" and p.haste_rift is not None:
    rx,ry = p.haste_rift
    _outlined_target(pg, screen, (rx,ry), 25, color, t.attempt_elapsed)
    if t.phase == 1:
      # Move vertically, keeping the incoming ball's line distinct from
      # the player's movement, just as in the preparatory photographs.
      target=(rx,ry-85 if ry-85>=geom.field_top+35 else ry+85)
      _outlined_target(pg, screen, target, 15, YELLOW, t.attempt_elapsed)
      _arrow(pg, screen, (p.x,p.y), target, YELLOW)
    elif t.phase == 2 and t.variant:
      draw_haste_timing_zone(pg,screen,assets,p.haste_rift,haste_practice_in_range(app))
  elif not t.comparison_no_ball and t.mode == "active":
    if t.serve_delay > 0 or t.serve_gate or t.retry_count:
      _outlined_target(pg, screen, (ball.x,ball.y), ball.radius+8, YELLOW, t.attempt_elapsed)
    if character == "Speed":
      target = (p.x, ball.y)
      if abs(p.y-ball.y) > 20:
        _outlined_target(pg, screen, target, 16, YELLOW, t.attempt_elapsed)
        _arrow(pg, screen, (p.x,p.y), target, YELLOW)
    if character == "Giant" and kind == "main":
      pg.draw.circle(screen, color, (round(p.x),round(p.y)), max(1, round(p.radius)), 2)
  if t.mode=="success" and manual_result_review(t):
    message=(("Enter" if keyboard else "下ボタン")+"：結果を確認して次へ") if jp else (("Enter" if keyboard else "Bottom")+": Continue when ready")
    label=assets.font_m.render(message, True,YELLOW)
    box=label.get_rect(midbottom=(geom.center_x,geom.field_bottom-12))
    pg.draw.rect(screen,(16,26,40),box.inflate(24,14),border_radius=6)
    screen.blit(label,box)
  if t.mode == "active" and (t.serve_delay > 0 and not t.comparison_no_ball or t.serve_gate and not t.comparison_no_ball or t.retry_count and t.attempt_elapsed < 2.5):
    reasons = {"expired": ("効果が切れたね。タイミングを変えて再挑戦", "Effect expired. Try a different timing"),
               "timeout": ("時間切れ。もう一度ゆっくり試そう", "Time ran out. Take another try"),
               "miss": ("着弾に間に合わなかったね。球の位置に注目", "Missed the shot. Watch the ball's position"),
               "haste_early": ("斬撃が届かなかったね。球が枠に入るまで待とう", "Slash missed. Wait until the ball is in the zone"),
               "haste_late": ("球が通り過ぎたね。枠に入ったら再発動しよう", "Ball passed the zone. Recast as it enters"),
               "manual": ("最初の状況に戻しました", "Reset to the starting position")}
    value = (reasons.get(t.retry_reason, ("同じ状況から再挑戦","Retrying the same setup"))[lang] if t.retry_count and t.attempt_elapsed < 2.5 else
             ("準備が整うと右奥からサーブ" if jp else "Serve starts from far right when ready") if t.serve_gate == "haste_ready" else
             ("練習用：球は操作を待っています" if jp else "Practice: ball waits for your input") if t.serve_gate else
             ("まもなく球が動きます" if jp else "Ball starts shortly"))
    text = assets.font_s.render(value, True, YELLOW)
    screen.blit(text, text.get_rect(midtop=(geom.center_x, geom.field_top+6)))
  if t.mode == "active":
    if keyboard:
      controls = "F1：比較を見る　Backspace：やり直し" if jp else "F1: View comparison  /  Backspace: Retry"
    else:
      controls = "Options：比較・やり直し" if jp else "Options: Comparison / Retry"
    rendered=assets.font_s.render(controls,True,(186,208,226))
    box=rendered.get_rect(midbottom=(geom.center_x,geom.field_bottom-4))
    pg.draw.rect(screen,(16,26,40),box.inflate(14,7),border_radius=5)
    screen.blit(rendered,box)
