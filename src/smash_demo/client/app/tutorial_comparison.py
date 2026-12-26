"""Hands-on, two-pass character-skill comparisons using real match state."""
from dataclasses import dataclass, field
import math

from smash_demo.shared.rules import MAX_SP


@dataclass
class Comparison:
  kind: str
  character: str
  profile: str
  round: int = 0
  used: bool = False
  returned: bool = False
  elapsed: float = 0.0
  motion_elapsed: float = 0.0
  moving: bool = False
  phase: int = 0
  initial_hp: float = 0.0
  initial_enemy_hp: float = 0.0
  initial_shield: float = 0.0
  shield_peak: float = 0.0
  impact_delay: float = 0.0
  anchor: tuple = (0.0, 0.0)
  baseline: list = field(default_factory=list)
  enhanced: list = field(default_factory=list)
  last_hit_count: int = 0
  castle_metrics: list = field(default_factory=list)
  smash_bonus: float = 0.0
  smash_armed: bool = False
  turn_position: tuple = (0.0, 0.0)
  reach_time: float = 0.0


def comparison_profile(kind, character):
  if character == "Poisoner":
    return "castle"
  if character == "Grim Reaper":
    return "grim"
  if character == "Power" or (character == "Haste" and kind == "sub") or (character == "Booom" and kind == "main"):
    return "castle"
  if character == "Giant" and kind == "main":
    return "aura"
  if character == "Speed":
    return "movement"
  if character == "Haste":
    return "warp"
  if character == "Rainbless" and kind == "sub":
    return "shield"
  if character == "Booom":
    return "enemy_stamina"
  return "recovery"


def begin_comparison(app, assets, pygame_mod):
  from smash_demo.client.app.tutorial import LESSONS
  kind, character = LESSONS[app.tutorial.index]
  app.tutorial.comparison = Comparison(kind, character, comparison_profile(kind, character))
  setup_comparison_round(app, assets, pygame_mod, 0)


def setup_comparison_round(app, assets, pygame_mod, round_index):
  from smash_demo.client.app.tutorial import setup_attempt
  c = app.tutorial.comparison
  guided = app.tutorial.course
  app.tutorial.course = False
  try:
    setup_attempt(app, assets, pygame_mod, intro=False)
  finally:
    app.tutorial.course = guided
  t, p, opponent, ball = app.tutorial, app.p1, app.p2, app.ball
  c.round, c.used, c.returned = round_index, False, False
  c.elapsed = c.motion_elapsed = 0.0
  c.moving, c.phase, c.impact_delay, c.shield_peak = False, 0, 0.0, 0.0
  c.last_hit_count = 0
  c.reach_time = 0.0
  c.castle_metrics = []
  c.smash_bonus, c.smash_armed = 0.0, False
  c.anchor = (p.x, p.y)
  c.turn_position = c.anchor
  t.mode = "comparison_ready"
  t.solo = True
  t.show_opponent_hp = c.profile == "castle"
  t.comparison_no_ball = c.profile in ("movement", "warp", "recovery")
  opponent.is_cpu = False
  opponent.x = app.geometry.width + 200
  # Both passes use exactly the same serve, positions and initial resources.
  ball.x, ball.y = app.geometry.center_x - 100, p.y
  ball.vx, ball.vy = -ball.normal_speed, 0.0
  if c.profile == "shield":
    ball.x, ball.y = app.geometry.center_x, app.geometry.field_top + 60
  elif c.profile == "enemy_stamina":
    t.solo = False
    opponent.x, opponent.y = app.geometry.field_right - 140, app.geometry.center_y_int
    ball.x, ball.y, ball.vx = app.geometry.center_x, opponent.y, ball.normal_speed
  if c.profile == "recovery":
    p.hp, p.stamina = p.max_hp - 50, 25
  if c.profile == "shield":
    p.hp = p.max_hp - 50
  if c.character == "Haste" and c.kind == "sub":
    p.sp = MAX_SP
  c.initial_hp, c.initial_enemy_hp = p.hp, opponent.hp
  c.initial_shield = p.shield_amount


def comparison_use_skill(app, player, slot):
  """Use the real skill; mark only a successful activation in the second pass."""
  c = app.tutorial.comparison
  if player is not app.p1:
    return
  if c.round == 0:
    if c.character == "Haste" and c.kind == "sub" and slot == 3:
      player.use_skill(slot, app.ball)
    return
  target = 2 if c.kind == "main" else 0
  if slot != target and not (c.character == "Haste" and c.kind == "sub" and slot == 3):
    return
  if c.profile == "warp" and not c.used and math.hypot(player.x - c.anchor[0], player.y - c.anchor[1]) > 20:
    return
  before = (tuple(player.slot_cooldowns), tuple(player.basic_uses), player.drinker_bottles,
            player.haste_rift is not None, app.ball.booom_owner, player.sp, player.grim_active)
  player.use_skill(slot, app.ball)
  after = (tuple(player.slot_cooldowns), tuple(player.basic_uses), player.drinker_bottles,
           player.haste_rift is not None, app.ball.booom_owner, player.sp, player.grim_active)
  if slot == target and before != after:
    c.used = True
    if c.profile == "recovery" and c.kind == "sub":
      player.stamina_regen_delay = 0.0
  if c.profile == "warp" and before[3] and not after[3]:
    c.returned = True
  c.shield_peak = max(c.shield_peak, player.shield_amount)


def advance_comparison(app, dt):
  t = app.tutorial
  if t is None or t.mode != "comparison_active":
    return
  c, p, opponent, ball = t.comparison, app.p1, app.p2, app.ball
  enhanced_ready = c.round == 0 or c.used
  c.shield_peak = max(c.shield_peak, p.shield_amount)
  metrics = None
  if c.profile == "castle":
    if c.character == "Poisoner" and c.phase == 1:
      c.elapsed += dt
      # Leave time for lingering gas and all four poison ticks without a second
      # castle hit contaminating the comparison.
      ball.x = app.geometry.center_x
      ball.vx = 0.0
      if c.elapsed >= 8.0 or opponent.hp <= 0:
        damage = c.initial_enemy_hp - opponent.hp
        metrics = [*c.castle_metrics, ("総ダメージ", damage)]
    elif c.character == "Power" and c.kind == "main" and c.phase == 1:
      if ball.hit_count > c.last_hit_count and ball.last_touch_pid == opponent.pid:
        if enhanced_ready:
          metrics = [*c.castle_metrics, ("相手のST消費", opponent.max_stamina - opponent.stamina)]
        else:
          t.mode = "comparison_failed"
    elif ball.last_touch_pid == p.pid and opponent.hp < c.initial_enemy_hp:
      valid_smash = c.character != "Haste" or c.kind != "sub" or c.smash_armed
      valid_bomb = (c.character != "Booom" or c.round == 0 or
                    (ball.booom_blast is not None and abs(ball.x - ball.geometry.field_right) <= ball.booom_blast[2]))
      if enhanced_ready and valid_smash and valid_bomb:
        damage = c.initial_enemy_hp - opponent.hp
        if c.character == "Poisoner":
          c.castle_metrics = [("初回HP減少", damage)]
          c.phase, c.elapsed = 1, 0.0
          ball.x, ball.y = app.geometry.center_x, app.geometry.center_y_int
          ball.vx, ball.vy = 0.0, ball.normal_speed
          return
        if c.character == "Power" and c.kind == "main":
          from smash_demo.shared.simulation import Ball
          c.castle_metrics = [("城へのダメージ", damage), ("攻撃力", p.current_atk)]
          app.ball = Ball(ball.img, ball.smash_img, geometry=app.geometry)
          app.ball.x, app.ball.y = app.geometry.center_x, app.geometry.center_y_int
          app.ball.vx, app.ball.vy = app.ball.normal_speed, 0.0
          opponent.x, opponent.y = app.geometry.field_right - 140, app.geometry.center_y_int
          opponent.hp, opponent.stamina = opponent.max_hp, opponent.max_stamina
          opponent.stamina_regen_delay = 0.0
          p.power_timer, p.slot_cooldowns[2] = 0.0, 0.0
          t.solo, c.phase, c.used, c.last_hit_count = False, 1, False, 0
          t.mode = "comparison_transition"
          return
        extra = (("スマッシュ追加MAG", c.smash_bonus) if c.character == "Haste" else
                 ("爆発の発生", 1.0 if ball.booom_blast is not None else 0.0) if c.character == "Booom" else
                 ("攻撃力", p.current_atk))
        metrics = [("城へのダメージ", damage), extra]
      else:
        t.mode = "comparison_failed"
    elif c.character == "Haste" and c.kind == "sub":
      if ball.smash_owner == p.pid:
        c.smash_armed = True
        c.smash_bonus = ball.smash_mag_bonus
      elif ball.castle_damage_cooldowns[opponent.pid] <= 0:
        c.smash_armed = False
  elif c.profile == "aura":
    if ball.last_touch_pid == p.pid and ball.hit_count > 0 and enhanced_ready:
      metrics = [("オーラ半径", p.radius), ("残りST", p.stamina)]
  elif c.profile == "movement":
    distance = math.hypot(p.x - c.anchor[0], p.y - c.anchor[1])
    if distance > 2:
      c.moving = True
    if c.moving:
      c.motion_elapsed += dt
    reached_marker = abs(p.x - (c.anchor[0] + 110)) <= 15 and abs(p.y - c.anchor[1]) <= 25
    if c.phase == 0 and reached_marker and enhanced_ready:
      c.phase, c.reach_time = 1, c.motion_elapsed
    # Keep simulating a Speed dash through its full duration before opening
    # the result, while retaining the measured time to reach the marker.
    if c.phase == 1 and (c.round == 0 or c.kind != "sub" or p.dash_timer <= 0):
      metrics = [("移動時間（秒）", c.reach_time), ("残りST", p.stamina)]
  elif c.profile == "warp":
    distance = math.hypot(p.x - c.anchor[0], p.y - c.anchor[1])
    reached_marker = abs(p.x - (c.anchor[0] + 110)) <= 15 and abs(p.y - c.anchor[1]) <= 25
    if c.phase == 0 and reached_marker and enhanced_ready:
      c.phase, c.motion_elapsed = 1, 0.0
      c.turn_position = (p.x, p.y)
    elif c.phase == 1:
      c.motion_elapsed += dt
      if distance <= 25 and (c.round == 0 or c.returned):
        returned_distance = math.hypot(p.x - c.turn_position[0], p.y - c.turn_position[1])
        metrics = [("戻るまでの時間（秒）", c.motion_elapsed), ("戻った距離", returned_distance)]
  elif c.profile == "shield":
    if ball.castle_damage_cooldowns[p.pid] > 0:
      if enhanced_ready:
        metrics = [("着弾後のHP", p.hp), ("吸収した量", max(0.0, c.shield_peak - p.shield_amount))]
      else:
        t.mode = "comparison_failed"
  elif c.profile == "enemy_stamina":
    if c.phase == 0 and ball.hit_count > c.last_hit_count:
      c.last_hit_count = ball.hit_count
      if ball.last_touch_pid == opponent.pid:
        if not enhanced_ready:
          t.mode = "comparison_failed"
        else:
          c.phase, c.elapsed = 1, 0.0
          c.impact_delay = opponent.stamina_regen_delay
    elif c.phase == 1:
      c.elapsed += dt
      if c.elapsed >= 2.0:
        metrics = [("相手の回復待ち（秒）", c.impact_delay), ("2秒後の相手ST", opponent.stamina)]
  elif enhanced_ready:
    c.elapsed += dt
    if c.elapsed >= 2.0:
      if c.character == "Grim Reaper":
        from smash_demo.shared.simulation.abilities.grim_reaper import blood_level
        metrics = [("ブラッドレベル", blood_level(p)), ("攻撃力", p.current_atk)]
      elif c.character == "Shrine Maiden":
        metrics = [("攻撃力", p.current_atk), ("防御力", p.current_def), ("HP", p.hp)]
      elif c.character == "Giant":
        metrics = [("2秒後のST", p.stamina)]
      elif c.character == "Rainbless":
        metrics = [("2秒後のHP", p.hp)]
      elif c.kind == "main":
        metrics = [("シールド", p.shield_amount), ("攻撃力", p.current_atk), ("アルコール", p.alcohol)]
      else:
        metrics = [("HP", p.hp), ("ST", p.stamina)]
  if metrics is not None:
    if c.round == 0:
      c.baseline = metrics
      t.mode = "comparison_between"
    else:
      c.enhanced = metrics
      t.mode = "comparison_result"
