"""Deterministic, isolated real-rule examples for the guided tutorial.

Each panel owns its own match. No tutorial input, player progress, RNG state,
or live match entity is changed by preparing these examples.
"""
from dataclasses import dataclass
import math
import random

from smash_demo.shared.rules import MAX_SP
from smash_demo.shared.rules.skills import (
    BOOOM_MAX_STACKS, DRINKER_ALCOHOL_MAX, GRIM_BLOOD_THRESHOLD,
)
from smash_demo.shared.simulation.abilities.grim_reaper import blood_level
from smash_demo.shared.simulation.ball_boundaries import resolve_horizontal_boundary
from smash_demo.shared.simulation.player_timers import advance_player_timers
from smash_demo.shared.simulation.player_stamina import advance_stamina
from smash_demo.shared.simulation.abilities.poisoner import advance_poison_ball, emit_poison_gas
from smash_demo.shared.rules.ball import GAME_LEVEL_PROGRESS_INTERVAL, BALL_SPEED_PER_HIT


@dataclass(frozen=True)
class Metric:
  name: tuple
  value: float
  cap: float = 0
  unit: str = ""


@dataclass
class Frame:
  scene: object
  metrics: tuple
  arrow: tuple | None = None
  before_impact: object | None = None


@dataclass
class Demo:
  labels: tuple
  frames: tuple
  caption: tuple


BEFORE_AFTER = (("前", "Before"), ("後", "After"))
NORMAL_SKILL = (("通常時", "Without skill"), ("スキル使用時", "With skill"))
HP = ("自分のHP", "Your HP")
ENEMY_HP = ("相手のHP", "Enemy HP")
ST = ("自分のST", "Your ST")
ENEMY_ST = ("相手のST", "Enemy ST")
SP = ("SP", "SP")
SHIELD = ("シールド", "Shield")
ATK = ("攻撃力", "ATK")
DEF = ("防御力", "DEF")
DAMAGE = ("着弾ダメージ", "Impact damage")
RADIUS = ("オーラの半径", "Aura radius")
DISTANCE = ("移動距離", "Travel distance")
SPEED = ("球の速さ", "Ball speed")
TICKS = ("残りの毒の回数", "Pending poison ticks")
BREAK = ("Break残り時間", "Break remaining")
WAIT = ("ST回復待ち", "ST recovery delay")
BLOOD = ("ブラッドレベル", "Blood level")


def _scene(app, assets, pg):
  from smash_demo.client.app.state import ClientAppState
  from smash_demo.client.app.match_factory import create_match_entities
  scene = ClientAppState()
  scene.fixed_mode = True
  scene.p2_is_cpu = scene.doubles_mode = scene.online_mode = False
  scene.teams = [list(app.p1.fixed_team), list(app.p2.fixed_team)]
  scene.key_config = app.key_config
  create_match_entities(pg, scene, assets)
  scene.state = "replay"
  scene.p1.is_cpu = scene.p2.is_cpu = False
  b, g = scene.ball, scene.geometry
  b.x, b.y = g.center_x, g.center_y
  b.vx, b.vy = b.normal_speed, 0.0
  return scene


def _hit(scene, target, offset=0, steps=90):
  """Use the same ordinary incoming shot, offset and time limit."""
  b, p, q = scene.ball, scene.p1, scene.p2
  b.x, b.y = target.x + (115 if target is p else -115), target.y + offset
  b.vx, b.vy = (-1 if target is p else 1) * b.normal_speed, 0
  b.last_touch_pid = q.pid if target is p else p.pid
  hits = b.hit_count
  for _ in range(steps):
    b.update(1/120, p, q)
    if b.hit_count > hits:
      break
  return b.hit_count > hits


def _incoming(scene, target, offset=0):
  b, p = scene.ball, scene.p1
  b.x, b.y = target.x + (115 if target is p else -115), target.y + offset
  b.vx, b.vy = (-1 if target is p else 1) * b.normal_speed, 0
  b.last_touch_pid = scene.p2.pid if target is p else p.pid


def _impact(scene, target):
  """Invoke the normal castle-contact damage rule at a visible boundary."""
  b, g, p, q = scene.ball, scene.geometry, scene.p1, scene.p2
  attacker = q if target is p else p
  b.x = (g.field_left + b.radius if target is p else g.field_right - b.radius)
  b.y = g.field_top + 95
  b.last_touch_pid = attacker.pid
  b.vx, b.vy = (-1 if target is p else 1) * abs(b.vx or b.normal_speed), 0.0
  old_popups = len(b.damage_popups)
  resolve_horizontal_boundary(b,(p,q),p,q)
  # The displayed damage can exceed the remaining HP on a finishing hit.
  # Report the actual damage popup, not a value clamped to the remaining HP.
  return sum(popup[2] for popup in b.damage_popups[old_popups:])


def _move(scene, seconds=.35, direction=(1,0)):
  p, b = scene.p1, scene.ball
  start = p.x, p.y
  for _ in range(round(seconds * 120)):
    p.update(1/120, None, b, move_override=direction)
  return start, (p.x, p.y)


def _time(scene, seconds):
  p, q, b = scene.p1, scene.p2, scene.ball
  for player in (p, q):
    forced, _ = advance_player_timers(player, seconds)
    advance_stamina(player, seconds, forced, b.progress)
  previous = b.elapsed
  b.elapsed += seconds
  advance_poison_ball(b, (p, q), previous)
  scene.match_elapsed = b.elapsed


def _example(scene, kind, character, variant, right):
  p, q, b, g = scene.p1, scene.p2, scene.ball, scene.geometry
  slot = 2 if kind == "main" else 0
  hp = lambda: Metric(HP, p.hp, p.max_hp)
  ehp = lambda: Metric(ENEMY_HP, q.hp, q.max_hp)
  st = lambda: Metric(ST, p.stamina, p.max_stamina)
  est = lambda: Metric(ENEMY_ST, q.stamina, q.max_stamina)
  sp = lambda: Metric(SP, p.sp, MAX_SP)
  shield = lambda: Metric(SHIELD, p.shield_amount, p.max_hp)
  atk = lambda: Metric(ATK, p.current_atk)
  speed = lambda: Metric(SPEED, math.hypot(b.vx, b.vy), unit="px/s")
  tick = lambda: Metric(TICKS, len(b.poison_pending[q.side]))
  broken = lambda: Metric(BREAK, max(0,p.break_timer), unit="s")
  arrow = None
  if character is None:
    if kind == "move":
      start = (p.x, p.y)
      if right:
        arrow = _move(scene)
      metrics = (Metric(DISTANCE, math.hypot(p.x-start[0],p.y-start[1]), unit="px"),)
    elif kind in ("hit", "stamina", "sp", "break"):
      if kind == "break":
        p.stamina = 2
      if kind == "sp":
        p.sp = MAX_SP - 3
      _incoming(scene,p)
      if right:
        _hit(scene,p)
      if kind == "hit":
        metrics = (Metric(("球を返した回数","Returns"), b.hit_count),st())
      elif kind == "break":
        metrics = (st(),broken())
      else:
        metrics = (st(),sp())
    elif kind in ("defend", "lose", "goal", "match"):
      target = p if kind in ("defend", "lose") else q
      if kind in ("lose", "goal", "match"):
        target.hp = 20
      if not right:
        b.x = g.field_left+70 if target is p else g.field_right-70
        b.y = g.field_top+95
        b.vx = (-1 if target is p else 1)*b.normal_speed
      damage = _impact(scene,target) if right else 0
      metrics = ((hp() if target is p else ehp()), Metric(DAMAGE,damage))
    elif kind == "smash":
      b.last_touch_pid = p.pid
      p.sp = MAX_SP
      if right:
        p.use_skill(3,b)
      damage = _impact(scene,q)
      metrics = (Metric(DAMAGE, damage),ehp(),sp())
    else:  # sub cooldown sharing
      p.hp = p.max_hp-50
      if right:
        p.use_skill(0,b)
      metrics = (hp(),shield(), Metric(("サブ2の待ち時間","Sub 2 cooldown"),p.slot_cooldowns[1],unit="s"))
  elif character == "Power":
    if right:
      p.use_skill(slot,b)
    if kind == "main" and not variant:
      _hit(scene,q)
      metrics = (est(),atk())
    else:
      damage = _impact(scene,q)
      metrics = (Metric(DAMAGE,damage),ehp(),atk())
  elif character == "Rainbless":
    p.hp = p.max_hp-50
    if right:
      p.use_skill(slot,b)
    if kind == "main":
      _time(scene,2)
      metrics = (hp(),)
    else:
      before = p.shield_amount
      _impact(scene,p)
      metrics = (hp(),shield(),Metric(("吸収したダメージ","Shield absorbed"),before-p.shield_amount))
  elif character == "Speed":
    p.move_input=(1,0)
    if right:
      p.use_skill(slot,b)
    arrow = _move(scene,.25)
    metrics = (Metric(DISTANCE,math.dist(*arrow),unit="px"),st())
  elif character == "Giant":
    if kind == "sub":
      p.stamina = 25
      if right:
        p.use_skill(slot,b)
      metrics = (st(),)
    else:
      if right:
        p.use_skill(slot,b)
      advance_player_timers(p,1/120)
      hit = _hit(scene,p,70 if variant else 0,steps=65)
      metrics = (Metric(RADIUS,p.radius,unit="px"),st(),Metric(("球を返した回数","Returns"),int(hit)))
  elif character == "Haste":
    if kind == "sub":
      b.last_touch_pid=p.pid
      p.sp=MAX_SP
      if right:
        p.use_skill(slot,b)
      p.use_skill(3,b)
      damage=_impact(scene,q)
      metrics=(Metric(DAMAGE,damage),ehp(),Metric(("魔力","MAG"),p.current_mag))
    else:
      p.use_skill(2,b)
      anchor=(p.x,p.y)
      _move(scene,.38,(0,-1))
      _time(scene, max(p.slot_cooldowns[2],0)+.01)
      origin=(p.x,p.y)
      b.x,b.y=(g.field_right-120 if variant else anchor[0]+165),anchor[1]
      b.vx,b.vy=-b.normal_speed,0
      if variant:
        q.x=g.width+200
        _approach_slash(scene,155)
      if right:
        p.use_skill(2,b)
        arrow=(origin,(p.x,p.y))
      if variant:
        arrow = None  # Show the actual contact; no ball-direction overlay.
        if right:
          _slash_contact(scene)
        else:
          for _ in range(12):
            b.update(1/120,p,q)
        metrics=(Metric(("斬撃が球に命中","Slash hit the ball"),int(b.haste_boost>0)),speed())
      else:
        metrics=(Metric(("裂け目からの距離","Distance from rift"),math.dist(anchor,(p.x,p.y)),unit="px"),)
  elif character == "Booom":
    if kind == "main":
      p.booom_stacks=BOOOM_MAX_STACKS if variant else 1
      b.x,b.y=(g.field_right-25,q.y) if variant else (q.x-40,q.y)
      if right:
        p.use_skill(slot,b)
        b.detonate_booom((p,q))
      metrics=(ehp(),) if variant else (est(),Metric(WAIT,q.booom_forced_delay,unit="s"))
    else:
      if right:
        p.use_skill(slot,b)
      _hit(scene,q)
      delay=max(q.booom_forced_delay,q.stamina_regen_delay)
      _time(scene,1.5)
      metrics=(est(),Metric(WAIT,delay,unit="s"))
  elif character == "Drinker":
    p.hp=p.max_hp-50
    p.stamina=25
    if kind == "main" and variant:
      p.alcohol=DRINKER_ALCOHOL_MAX
    if right:
      p.use_skill(slot,b)
      if kind == "main" and variant:
        _time(scene,.02)
    metrics=(st(),broken()) if kind == "main" and variant else ((shield(),atk(),Metric(("酔い","Alcohol"),p.alcohol,DRINKER_ALCOHOL_MAX)) if kind=="main" else (hp(),st()))
  elif character == "Shrine Maiden":
    p.hp=p.max_hp-50
    p.miko_next=variant
    if right:
      p.use_skill(slot,b)
    if kind=="sub":
      _time(scene,2)
      metrics=(atk(),Metric(DEF,p.current_def),hp())
    elif variant==0:
      metrics=(atk(),)
    elif variant==1:
      damage=_impact(scene,p)
      metrics=(Metric(DAMAGE,damage),hp(),Metric(DEF,p.current_def))
    else:
      _time(scene,2)
      metrics=(hp(),)
  elif character == "Grim Reaper":
    b.speed_hit_credit=GAME_LEVEL_PROGRESS_INTERVAL/BALL_SPEED_PER_HIT
    p.hp=p.max_hp-30
    if kind=="main":
      p.blood_points=GRIM_BLOOD_THRESHOLD-(1 if variant else 0)
      if right:
        if variant:
          _impact(scene,q)
        else:
          p.use_skill(slot,b)
      metrics=(Metric(BLOOD,blood_level(p)),atk(),ehp() if variant else hp())
    else:
      if right:
        p.use_skill(slot,b)
      damage=_impact(scene,q)
      metrics=(hp(),Metric(DAMAGE,damage),atk())
  elif character == "Poisoner":
    if right and not (kind=="main" and variant):
      p.use_skill(slot,b)
    damage=_impact(scene,q)
    if right and kind=="main" and not variant:
      emit_poison_gas(b,(p,),b.elapsed)
    if kind!="main" or not variant or right:
      # Both skill cases receive the same elapsed time. Passive example
      # compares the instant of impact with the first actual poison tick.
      _time(scene,1.01)
    metrics=(ehp(),tick(),Metric(("毒ガスの数","Gas clouds"),len(b.poison_clouds))) if kind=="main" and not variant else (ehp(),tick())
  else:
    raise ValueError((kind,character))
  return Frame(scene,tuple(metrics),arrow)


def _rainbless_before_impact(app, assets, pg, right):
  """Retain a real pre-hit scene so the shield is visible before absorption."""
  scene = _scene(app, assets, pg)
  scene.p1.hp = scene.p1.max_hp - 50
  if right:
    scene.p1.use_skill(0, scene.ball)
  return scene


def build_demo(app, assets, pg):
  from smash_demo.client.app.tutorial import LESSONS
  kind, character = LESSONS[app.tutorial.index]
  variant = app.tutorial.variant
  labels = NORMAL_SKILL if character or kind=="smash" else BEFORE_AFTER
  caption = ("同じ初期条件で比較したゲーム画面の一例", "Example game states, with matching starting conditions")
  if not character and kind=="smash":
    labels=(("通常の球","Normal ball"),("スマッシュ","Smash"))
  elif character=="Shrine Maiden" and kind=="sub":
    labels=(("使用前","Without skill"),("加護の抽選例","Example blessing"))
  elif character=="Booom" and kind=="main":
    caption=("同じ位置で爆発した時の効果を比較", "Compare the blast at the same position")
  elif character=="Haste" and kind=="main":
    labels=(("離れた状態","Away from rift"),("帰還・斬撃","Return and slash"))
  elif kind=="main" and character=="Grim Reaper" and variant or kind=="main" and character=="Poisoner" and variant:
    labels=BEFORE_AFTER
  if character in ("Rainbless","Shrine Maiden") and (kind=="main" and (character=="Rainbless" or variant==2)):
    caption=("同じ条件で2秒経過した例", "Same conditions after two seconds")
  elif character=="Speed":
    caption=("同じ時間・同じ方向に移動した例", "Same direction and movement time")
  elif character=="Poisoner":
    caption=("着弾と時間差の毒ダメージを比較", "Castle impact and delayed poison damage")
  state=random.getstate()
  try:
    frames=[]
    for right in (False,True):
      random.seed(1821)
      frame = _example(_scene(app,assets,pg),kind,character,variant,right)
      if character == "Rainbless" and kind == "sub":
        random.seed(1821)
        frame.before_impact = _rainbless_before_impact(app,assets,pg,right)
      frames.append(frame)
    return Demo(labels,tuple(frames),caption)
  finally:
    random.setstate(state)


@dataclass
class TeachingFrame:
  scene: object
  title: tuple
  instruction: tuple
  arrow: tuple | None = None


@dataclass
class TeachingPage:
  title: tuple
  note: tuple
  frames: tuple
  layout: str


def _approach_slash(scene, distance):
  """Advance a real distant serve to the desired approach photograph."""
  p, q, b = scene.p1, scene.p2, scene.ball
  for _ in range(600):
    if b.x - p.haste_rift[0] <= distance:
      return
    b.update(1/120,p,q)


def _slash_contact(scene):
  """Capture the actual contact tick, rather than the disappearing slash."""
  for _ in range(72):
    scene.ball.update(1/600, scene.p1, scene.p2)
    if scene.ball.haste_boost > 0:
      return True
  return False


def build_teaching_page(app, assets, pg, page):
  """Photograph real card/field states before the player has to read them live."""
  from smash_demo.client.app.tutorial import LESSONS
  kind, char = LESSONS[app.tutorial.index]
  variant = app.tutorial.variant
  rng = random.getstate()
  def scene():
    random.seed(1821)
    return _scene(app, assets, pg)
  def frame(s, jp_title, en_title, jp_note, en_note, arrow=None):
    return TeachingFrame(s, (jp_title,en_title), (jp_note,en_note), arrow)
  def result(jp_title,en_title,jp_note,en_note,layout,frames):
    return TeachingPage((jp_title,en_title),(jp_note,en_note),tuple(frames),layout)
  def rift(stage, show_ball=True):
    s=scene(); p,b=s.p1,s.ball
    anchor=(p.x,p.y)
    b.x,b.y=(s.geometry.field_right-120 if show_ball else s.geometry.center_x),anchor[1]
    if show_ball:
      s.p2.x=s.geometry.width+200
    b.vx,b.vy=-b.normal_speed,0
    if stage:
      p.use_skill(2,b)
      _move(s,.30,(0,-1))
    if stage>=2:
      _time(s,p.slot_cooldowns[2]+.01)
    return s
  try:
    if page=="haste_card":
      return result("カードの記号で次の操作を判断","Read the Haste card",
          "同じメインキーを2回使います。2回目は記号が斬撃に変わり、READYになってから。",
          "The same main key is used twice. Wait for the slash symbol and READY before recasting.",
          "rift_card",[
          frame(rift(0,False),"① 設置できる","1. Place","[{main}] で現在地に裂け目を置く。","Press [{main}] to place a rift here."),
          frame(rift(1,False),"② 準備中","2. Wait","裂け目から離れて、カードの待ち時間が終わるのを待つ。","Move away from the rift; wait for the card timer."),
          frame(rift(2,False),"③ 帰還できる","3. Recast ready","斬撃の記号に変化。もう一度 [{main}] で裂け目に戻る。","The slash motif changes. Press [{main}] again to return.")])
    if page=="haste_slash":
      frames=[]
      labels=[("① 遠くから接近","1. Incoming ball","右奥から飛んでくる球を見て、裂け目の前へ来るのを待つ。","Watch the serve approach the rift from far away."),
              ("② 帰還・斬撃","2. Return and slash","球が枠に入ったら [{main}]。帰還と同時に斬撃が返球する。","When the ball enters the zone, press [{main}] to return and slash."),
              ("③ 敵城に着弾","3. Castle impact","返球の行方を見届けよう。敵HPが減り、ダメージが表示される。","Watch the shot reach the castle, showing damage and reduced enemy HP.")]
      for stage in range(3):
        s=rift(2); p,b,q=s.p1,s.ball,s.p2
        _approach_slash(s,350 if stage==0 else 155)
        if stage:
          p.use_skill(2,b)
          _slash_contact(s)
        if stage==2:
          initial_hp=q.hp
          for _ in range(600):
            b.update(1/120,p,q)
            if q.hp<initial_hp:
              break
        frames.append(frame(s,*labels[stage]))
      return result("斬撃から敵城への着弾まで","Follow the slash through to castle impact",
                    "帰還準備が整うと遠くからサーブ。球の移動は止めず、敵城のダメージを確認してから次へ進みます。",
                    "Once recast is ready, the serve starts far away. The ball keeps moving until castle damage is shown.",
                    "slash_field",frames)
    if page=="smash_ready":
      frames=[]
      for stage in range(3):
        s=scene(); p,b=s.p1,s.ball
        p.sp=MAX_SP-3
        if stage:
          _hit(s,p)
        if stage==2:
          if char=="Haste":
            p.use_skill(0,b)
          p.use_skill(3,b)
        labels=[("① CHARGE","1. CHARGE","SPが足りない時はカードが暗い。球を返してためよう。","A dim card means insufficient SP. Return the ball to charge."),
                ("② READY","2. READY","菱形が点灯＝1回分。SP数値は次の蓄積分に戻る。","A lit diamond is one stock. SP resets to charge the next stock."),
                ("③ ACTIVE","3. ACTIVE","[{smash}] で球を強化。次の接触まで。" if char!="Haste" else "[{sub1}] の魔力強化中に [{smash}]。球に追加ダメージ。","Press [{smash}] to power the ball until contact." if char!="Haste" else "Press [{sub1}] then [{smash}] while magic is boosted.")]
        frames.append(frame(s,*labels[stage]))
      return result("スマッシュの準備表示","Read the smash charge",
                    "実践で返球した球は、スマッシュを押すまで一時停止します。" if kind=="smash" or char=="Haste" else "左上のSPと右の紫のカードを見比べよう。",
                    "In the drill, the returned ball waits until you press smash." if kind=="smash" or char=="Haste" else "Compare SP at the top left with the purple card.",
                    "smash_card",frames)
    if page=="shared_subs":
      frames=[]
      for stage in range(3):
        s=scene(); p,b=s.p1,s.ball
        p.hp=p.max_hp-50
        if stage:
          p.use_skill(0,b)
        if stage==2:
          _time(s,p.slot_cooldowns[1]+.01)
        labels=[("① 両方READY","1. Both ready","[{sub1}] は回復、[{sub2}] はダッシュ。","[{sub1}] heals; [{sub2}] dashes."),
                ("② 共通の待ち時間","2. Shared timer","[{sub1}] を使うと両方が待ち時間に入る。","Using [{sub1}] starts both cooldowns."),
                ("③ 再びREADY","3. Ready again","方向入力をしながら [{sub2}] でダッシュ。","Hold a direction and press [{sub2}] to dash.")]
        frames.append(frame(s,*labels[stage]))
      return result("サブ2枠の関係","How the two subs work",
                    "片方を使うと両方がしばらく使えません。READYを確認してから次の操作へ。",
                    "Using either sub temporarily locks both. Wait until READY before the next input.","sub_cards",frames)
    if page=="dash_direction":
      frames=[]
      for stage in range(2):
        s=scene(); p,b=s.p1,s.ball
        p.stamina=25
        b.x,b.y=p.x+100,p.y+120
        b.vx,b.vy=-b.normal_speed,0
        start=(p.x,p.y)
        if stage:
          p.move_input=(0,1)
          p.use_skill(0,b)
          _move(s,.12,(0,1))
        end=(p.x,p.y) if stage else (p.x,p.y+100)
        frames.append(frame(s,*[("① 行きたい方向を選ぶ","1. Choose direction","下へ移動入力を入れたまま [{sub1}]。","Hold down and press [{sub1}]."),("② その方向へダッシュ","2. Dash in that direction","STを消費し、離れた球に追いつける。","Spend ST and move quickly toward the ball.")][stage],(start,end)))
      return result("ブリンクは方向入力と同時","Dash with directional input","実践では球は最初から見えています。方向を決めてからサブを押そう。","The ball is visible from the start. Choose a direction, then use the sub.","dash_field",frames)
    if page=="bomb_card":
      from smash_demo.shared.rules.skills import BOOOM_REMOTE_DELAY
      frames=[]
      for stage in range(3):
        s=scene(); p,b=s.p1,s.ball
        p.booom_stacks=BOOOM_MAX_STACKS if variant else 1
        if stage:
          p.use_skill(2,b)
        if stage==2:
          _time(s,BOOOM_REMOTE_DELAY+.01)
        labels=[("① 火薬あり・READY","1. Charged / READY","火薬の記号を確認。[{main}] で装着。","Watch the charges; press [{main}] to attach."),
                ("② 装着済み","2. Bomb attached","球が爆弾を帯びる。すぐは再発動できない。","The ball carries a bomb. Recast is not ready yet."),
                ("③ DETONATE!","3. DETONATE!","起爆表示に変わったら [{main}] でもう一度。","When DETONATE! appears, press [{main}] again.")]
        frames.append(frame(s,*labels[stage]))
      return result("爆弾を付ける・起爆する","Attach, then detonate",
                    "実践では爆風が届く位置で球を一時停止させ、カードを確認してから起爆できます。",
                    "In practice the ball waits in blast range, so you can read the card before detonating.","bomb_card",frames)
    if page=="alcohol":
      frames=[]
      for stage in range(3):
        s=scene(); p,b=s.p1,s.ball
        p.hp=p.max_hp-50
        if stage==2:
          p.alcohol=DRINKER_ALCOHOL_MAX
        if stage:
          p.use_skill(2,b)
          _time(s,.02)
        labels=[("① 酒瓶がある","1. Bottles available","瓶の数と酔いゲージをチェック。","Check the bottles and alcohol gauge."),
                ("② 飲酒後","2. After drinking","[{main}] で瓶を消費。酔いとシールドが増える。","[{main}] spends a bottle; alcohol and shield increase."),
                ("③ 飲みすぎ","3. Overload","赤い領域は危険。上限ではBreakする。","Red indicates danger; overload causes Break.")]
        frames.append(frame(s,*labels[stage]))
      return result("酔いゲージと酒瓶の見方","Read bottles and alcohol","酒瓶は時間で補充。酔いの状態を見ながら使い分けよう。","Bottles replenish with time. Check alcohol before drinking.","alcohol_card",frames)
    if page=="blessing_cards":
      frames=[]
      for i,(jp,en,jn,enn) in enumerate([("A：力","A: Power","ATKを上げる。","Raises ATK."),("D：守","D: Guard","DEFを上げ、通常ダメージを軽減。","Raises DEF to reduce ordinary damage."),("H：癒","H: Heal","減ったHPを時間回復する。","Restores lost HP over time.")]):
        s=scene(); s.p1.miko_next=i
        frames.append(frame(s,jp,en,jn,enn))
      return result("次に出る加護を見分ける","Identify the next blessing","メインカードの記号で次の加護が分かります。順番は固定されません。",
                    "The card previews the next blessing. The order is not fixed.","main_card",frames)
    if page=="blood_ready":
      frames=[]
      for stage in range(3):
        s=scene(); p,b=s.p1,s.ball
        if stage:
          b.speed_hit_credit=GAME_LEVEL_PROGRESS_INTERVAL/BALL_SPEED_PER_HIT
          p.blood_points=GRIM_BLOOD_THRESHOLD
        if stage==2:
          p.use_skill(2,b)
        labels=[("① GLv条件前","1. Level requirement","LV 1 表示の間はまだ発動できない。","LV 1 means the game-level requirement is not met."),
                ("② READY","2. Ready","血Lvを見てメイン [{main}] を使う。","Check blood level and press [{main}]."),
                ("③ ACTIVE","3. Active","能力が上がる。再使用にはスマッシュが必要。","Stats rise. Smashes are required for reuse.")]
        frames.append(frame(s,*labels[stage]))
      return result("血Lvと発動可否の読み取り","Read blood level and readiness","練習では発動できる状態を用意。実戦はGLvが条件になります。","Practice starts ready; real matches require game-level progress.","status_card",frames)
    if page in ("poison_status","poison_sub"):
      frames=[]
      for stage in range(3):
        s=scene(); p,b=s.p1,s.ball
        if page=="poison_status":
          if stage:
            _impact(s,s.p2)
          if stage==2:
            p.use_skill(2,b)
          labels=[("① POISON READY","1. POISON READY","城に当てるとパッシブの毒を付けられる。","A castle hit can apply passive poison."),
                  ("② 待ち時間","2. Recharge","命中後はPOISONの残り秒数が表示される。","After a hit, the remaining POISON timer appears."),
                  ("③ POISON x2","3. POISON x2","メイン [{main}] 中は毒の増幅と再付与が可能。","[{main}] amplifies poison and bypasses passive recharge.")]
        else:
          if stage:
            p.use_skill(0,b)
          if stage==2:
            _impact(s,s.p2)
          labels=[("① READY","1. READY","[{sub1}] で次の城攻撃に毒を準備。","Press [{sub1}] to prime the next castle hit."),
                  ("② TOXIN","2. TOXIN","残り時間内に敵城へ着弾させよう。","Land a castle hit within the remaining time."),
                  ("③ 毒を付与","3. Poison applied","時間差で敵HPが減る。","Enemy HP drains after a delay.")]
        frames.append(frame(s,*labels[stage]))
      return result("毒の準備状態を見分ける","Read poison readiness","効果中の表示と待ち時間を区別しよう。","Distinguish active poison from its recharge timer.","status_card" if page=="poison_status" else "sub_status",frames)
    raise ValueError(page)
  finally:
    random.setstate(rng)
