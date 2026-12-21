"""Compact on-field tutorial objectives and active input bindings."""
import math
from functools import lru_cache
from smash_demo.client.app.tutorial import LESSONS, category_indices, tutorial_locks_player_movement
from smash_demo.client.input.controller import KEYBOARD_DEVICE, KEY_MOUSE_DEVICE
from smash_demo.shared.rules.skills import BASIC_POWER_ATK_BONUS, GIANT_AURA_MULTIPLIER, GIANT_MAIN_COOLDOWN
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
    ("main", "Poisoner"): ("メインを発動して毒ガスを撒こう。", "全6ステ+1pt・既存の毒も2倍、7秒間毒ガスを撒く。"),
    ("sub", "Poisoner"): ("サブを発動し敵城に命中させよう。", "6秒以内の次の城攻撃で毒を付与。"),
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
    "sp": "SPが50たまるとスマッシュを発動できます。",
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


def draw_tutorial_spotlight(pg, screen, geom, tutorial):
  regions = tuple(tutorial_focus_bounds(geom, tutorial))
  if not regions:
    return
  if tutorial.mode in ("intro", "comparison_ready"):
    opacity = 175
  elif getattr(tutorial, "comparison_no_ball", False):
    opacity = 125
  else:
    opacity = 70
  screen.blit(_tutorial_film(pg, geom.width, geom.height, regions, opacity), (0, 0))

COMPARISON_NOTES = {
    ("main", "Power"): ("4秒間ATK×2。効果中は相手の球接触ST消費も+5。", "城に当たる前に効果が切れると、城ダメージは戻る。"),
    ("sub", "Power"): (f"4秒間ATK+{BASIC_POWER_ATK_BONUS}。城に届く時の効果にも注目。",),
    ("main", "Rainbless"): ("5秒でHPを合計30回復。ここでは最初の2秒を比べる。",),
    ("sub", "Rainbless"): ("HPを回復し、残りのHP枠に2秒間のシールドを得る。",),
    ("main", "Speed"): ("3秒間、移動速度が2倍（CT10秒）。計測には操作の違いも含まれる。",),
    ("sub", "Speed"): ("入力方向へダッシュしてSTを消費。時間には操作差も含まれる。",),
    ("main", "Giant"): (f"4秒間オーラ{GIANT_AURA_MULTIPLIER}倍・ST消費減少。STの回復待ちもなくなる。CT{GIANT_MAIN_COOLDOWN:g}秒。",),
    ("sub", "Giant"): ("STを即時回復。ここでは2秒間の自然回復と比べる。",),
    ("main", "Haste"): ("裂け目は3秒後に再発動でき、帰還時に斬撃が出る。", "斬撃中はスマッシュ不可。球が人か城に触れると封印が解除。", "自分のスマッシュ中は再発動できない。"),
    ("sub", "Haste"): ("スマッシュへの追加ダメージを実際の城で比べる。",),
    ("main", "Booom"): ("爆弾のストックは4秒ごとに増え、最大3。", "装着後1秒から再発動で起爆できる。"),
    ("sub", "Booom"): ("4秒間、相手のST回復待ちを2.5倍にする。",),
    ("main", "Drinker"): ("飲酒でシールドと攻撃力を得る。70超で継続ダメージ。", "100に達するとBreakする。"),
    ("sub", "Drinker"): ("水でHP+8・ST+10。自然回復との違いを比べる。",),
    ("main", "Shrine Maiden"): ("力はATK+10、守はDEF+10、癒は毎秒最大HPの2%回復。", "発動後に次の加護を抽選する。"),
    ("sub", "Shrine Maiden"): ("発動時に加護を抽選し、8秒間効果を得る。",),
    ("main", "Poisoner"): ("命中時MAG÷4切捨ての毒を4回、パッシブCT30秒。", "メイン7秒・CT21秒、全6ステ+1pt、毒ガス3秒残留。", "既に付与した毒も新しい毒もダメージ2倍で確定。"),
    ("sub", "Poisoner"): ("6秒以内の次の城命中でMAG÷5切捨ての毒を3回。",),
    ("main", "Grim Reaper"): ("常時、HP-5・ST-2・ATK/DEF/MAG-1・UPR-8pt。", "HP減少でポイントを獲得。Lv1から15秒間ステータスを強化する。"),
    ("sub", "Grim Reaper"): ("4秒間ATK+3、相手に与えたHPダメージの30%を回復する。",),
}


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
    notes = COMPARISON_NOTES[(c.kind, c.character)] if jp else ("Measured in play; movement results include your timing.",)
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
  indices = category_indices(t.category)
  for index, lesson_index in enumerate(indices):
    kind, character = LESSONS[lesson_index]
    row, column = divmod(index, 3)
    rect = pg.Rect(left + column * (width + gap), 112 + row * 63, width, 54)
    color = SKILL_COLORS.get(character, CYAN)
    selected = lesson_index == t.index
    pg.draw.rect(screen, (38, 54, 71) if selected else (20, 29, 42), rect, border_radius=8)
    pg.draw.rect(screen, color if selected else (61, 76, 91), rect, 2 if selected else 1, border_radius=8)
    pg.draw.rect(screen, color, (rect.x + 1, rect.y + 8, 3, rect.height - 16))
    label = assets.font_m.render(_lesson_name(kind, character, jp), True, WHITE if selected else (188, 200, 207))
    if label.get_width() > rect.width - 58:
      label = pg.transform.smoothscale(label, (rect.width - 58, label.get_height()))
    screen.blit(label, label.get_rect(midleft=(rect.left + 18, rect.centery)))
    number = assets.font_s.render(f"{index + 1:02}", True, color)
    screen.blit(number, number.get_rect(midright=(rect.right - 14, rect.centery)))
  kind, character = LESSONS[t.index]
  if jp:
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
    draw_tutorial_spotlight(pg, screen, geom, t)
  if t.mode.startswith("comparison_"):
    draw_comparison(pg, screen, geom, app, assets, controllers)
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
