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
      b.x,b.y=anchor[0]+165,anchor[1]
      b.vx,b.vy=-b.normal_speed,0
      if right:
        p.use_skill(2,b)
        arrow=(origin,(p.x,p.y))
      if variant:
        arrow = None  # show ball direction; return distance has its own example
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
  if arrow is None and abs(b.vx)+abs(b.vy)>0 and (kind in ("hit","stamina","sp","break","smash") or character=="Haste" and variant or character=="Giant" and kind=="main"):
    magnitude=math.hypot(b.vx,b.vy)
    arrow=((b.x,b.y),(b.x+b.vx/magnitude*62,b.y+b.vy/magnitude*62))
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
