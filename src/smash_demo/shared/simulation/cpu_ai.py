"""CPU プレイヤーの移動先決定・ダブルス陣形評価・スキル発動判断。"""
from dataclasses import dataclass
import math
import random

from smash_demo.shared.rules.modes import (
    BASIC_HEAL_AMOUNT,
    DOUBLES_DAMAGE_MULTIPLIER,
)
from smash_demo.shared.rules.player import (
    BASE_ATK,
    BASE_MAG,
    MAX_SP,
    PLAYER_CASTLE_CORE_GAP,
)
from smash_demo.shared.rules.skills import (
    DRINKER_ALCOHOL_DECAY,
    DRINKER_ALCOHOL_MAX,
    DRINKER_ALCOHOL_PER_BOTTLE,
    DRINKER_DAMAGE_PER_SECOND,
    DRINKER_DAMAGE_THRESHOLD,
    DRINKER_SHIELD_AMOUNT,
    HEAL_AMOUNT,
)



def compute_cpu_move(player, ball) -> tuple[float, float]:
  if player.doubles:
    return compute_doubles_cpu_move(player, ball)
  geom = player.geometry
  # Evaluate singles in right-side coordinates without mutating match state.
  direction = -1 if player.side == 1 else 1
  player_x = 2 * geom.center_x - player.x if direction < 0 else player.x
  ball_x = 2 * geom.center_x - ball.x if direction < 0 else ball.x
  right_limit = geom.field_right - player.core_radius - PLAYER_CASTLE_CORE_GAP * player.scale
  home_x = geom.field_right - 90
  center_y = geom.center_y

  if ball_x >= player_x - 10:
    target_x = right_limit
    safe_dist = player.radius + ball.radius + 28
    if abs(ball.y - player.y) < safe_dist:
      target_y = ball.y + safe_dist if ball.y < center_y else ball.y - safe_dist
    else:
      target_y = player.y
  elif direction * ball.vx > 0 or ball_x > geom.center_x:
    target_y = ball.y
    if geom.center_x + 60 < ball_x < player_x - 15:
      target_x = max(geom.center_x + 80, ball_x + 15)
    else:
      target_x = home_x
  else:
    target_x = home_x
    target_y = center_y + (ball.y - center_y) * 0.4

  dx = target_x - player_x
  dy = target_y - player.y
  if abs(dx) < 8:
    dx = 0.0
  if abs(dy) < 8:
    dy = 0.0
  return direction * dx, dy


def formation_score(player, ball) -> float:
  geom = player.geometry
  stamina = player.stamina / player.max_stamina
  score = stamina * 1.5 - (3.0 if player.is_broken else 0.0)
  score += 0.25 if player.sp >= MAX_SP else 0.0
  score += (
      sum(
          cd <= 0 and (index == 2 or player.has_basic_uses(index))
          for index, cd in enumerate(player.slot_cooldowns)
      )
      / 3
      * 0.25
  )
  if player.fixed_team:
    preferences = {"Power": 0.2, "Speed": 0.16, "Giant": 0.2, "Rainbless": -0.15}
    for index, skill in enumerate(player.fixed_team):
      readiness = (
          0.0
          if index < 2 and not player.has_basic_uses(index)
          else 1.0
          if player.slot_cooldowns[index] <= 0
          else 0.3
      )
      score += preferences.get(skill, 0) * readiness * (1.0 if index == 2 else 0.4)
    if player.hp < player.max_hp * 0.5 and "Rainbless" in player.fixed_team:
      score -= 0.15
  own_front = player.x if player.side == 1 else geom.width - player.x
  score += (own_front - geom.field_left) / (geom.center_x - geom.field_left) * 0.3
  score -= abs(player.y - ball.y) / geom.field_height * 0.2
  if player.hp < player.max_hp * 0.3:
    score -= 0.1 * (1.0 - stamina)
  return score


def update_doubles_formation(player, dt: float, ball) -> None:
  geom = player.geometry
  player.formation_timer -= dt
  if player.formation_timer > 0 or player.teammate is None:
    return
  player.formation_timer = 0.8
  own_score = formation_score(player, ball)
  teammate_score = formation_score(player.teammate, ball)
  player.formation_front = (own_score, -player.pid) > (
      teammate_score,
      -player.teammate.pid,
  )
  if not player.teammate.is_cpu and not player.teammate.is_broken:
    teammate_depth = (
        player.teammate.x - geom.field_left
        if player.side == 1
        else geom.field_right - player.teammate.x
    )
    half_width = (
        geom.left_move_limit - geom.field_left
        if player.side == 1
        else geom.field_right - geom.right_move_limit
    )
    if teammate_depth > half_width * 0.6:
      player.formation_front = False
    elif teammate_depth < half_width * 0.3 and player.stamina > player.max_stamina * 0.3:
      player.formation_front = True


def compute_doubles_cpu_move(player, ball) -> tuple[float, float]:
  geom = player.geometry
  teammate = player.teammate
  toward_own_side = ball.vx < 0 if player.side == 1 else ball.vx > 0
  target_x = (
      (geom.left_move_limit - 65 if player.formation_front else geom.field_left + 95)
      if player.side == 1
      else (geom.right_move_limit + 65 if player.formation_front else geom.field_right - 95)
  )
  if teammate is not None:
    teammate_is_front = (
        teammate.x > player.x if player.side == 1 else teammate.x < player.x
    )
    if not player.formation_front and not teammate_is_front:
      target_x = geom.field_left + 85 if player.side == 1 else geom.field_right - 85
  own_depth = ball.x - geom.field_left if player.side == 1 else geom.field_right - ball.x
  own_width = (
      geom.left_move_limit - geom.field_left
      if player.side == 1
      else geom.field_right - geom.right_move_limit
  )
  if toward_own_side and own_depth < own_width * 0.55 and not player.is_broken:
    my_distance = math.hypot(ball.x - player.x, ball.y - player.y)
    teammate_distance = (
        math.hypot(ball.x - teammate.x, ball.y - teammate.y)
        if teammate
        else float("inf")
    )
    if my_distance <= teammate_distance or (teammate and teammate.is_broken):
      clearance = player.radius + ball.radius + 8
      target_x = ball.x - clearance if player.side == 1 else ball.x + clearance
      target_x = (
          max(geom.field_left + 60, min(geom.left_move_limit - player.core_radius, target_x))
          if player.side == 1
          else max(geom.right_move_limit + player.core_radius, min(geom.field_right - 60, target_x))
      )
  if toward_own_side and abs(ball.vx) > 1:
    travel = max(0.0, min(1.2, (target_x - ball.x) / ball.vx))
    height = geom.field_height
    projected = (ball.y - geom.field_top + ball.vy * travel) % (2 * height)
    target_y = geom.field_top + (projected if projected <= height else 2 * height - projected)
  else:
    target_y = geom.center_y + (ball.y - geom.center_y) * (
        0.65 if player.formation_front else 0.35
    )
  if teammate is not None and abs(target_y - teammate.y) < 55:
    target_y += 45 if teammate.y < geom.center_y else -45
  target_y = max(geom.field_top + 35, min(geom.field_bottom - 35, target_y))
  dx, dy = target_x - player.x, target_y - player.y
  return (0.0 if abs(dx) < 10 else dx, 0.0 if abs(dy) < 10 else dy)


def conserve_stamina(player, ball, dx, dy):
  """Bias CPU movement away from an incoming Ball at low stamina."""
  if player.cpu_level < 3 or player.stamina >= player.max_stamina * 0.5:
    return dx, dy
  moving_away = ball.vx > 0 if player.side == 1 else ball.vx < 0
  if not moving_away:
    return dx, dy
  away_x, away_y = player.x - ball.x, player.y - ball.y
  distance = math.hypot(away_x, away_y)
  buffer = (15.0 if player.cpu_level == 3 else 45.0) * player.scale
  if distance >= player.radius + ball.radius + buffer:
    return dx, dy
  if distance == 0:
    away_x, away_y, distance = (-1.0 if player.side == 1 else 1.0), 0.0, 1.0
  nx, ny = away_x / distance, away_y / distance
  length = math.hypot(dx, dy)
  if length > 1.0:
    dx, dy = dx / length, dy / length
  inward = dx * nx + dy * ny
  if inward < 0:
    dx -= inward * nx
    dy -= inward * ny
  if distance < player.radius + ball.radius:
    retreat = 0.2 if player.cpu_level == 3 else 0.35
    outward = dx * nx + dy * ny
    if outward < retreat:
      dx += (retreat - outward) * nx
      dy += (retreat - outward) * ny
  return dx, dy


def update_cpu_skills(player, dt: float, ball) -> None:
  if player.doubles:
    update_doubles_cpu_skills(player, dt, ball)
    return
  if (
      not player.is_broken
      and player.sp >= MAX_SP
      and player.sp_flash_timer <= 0
      and not ball.is_smashed
  ):
    player.use_skill(3, ball)
    return

  if player.fixed_team:
    update_doubles_cpu_skills(player, dt, ball)
    return

  if player.skill_cooldown > 0:
    return

  player.cpu_skill_think_timer -= dt
  if player.cpu_skill_think_timer > 0:
    return
  player.cpu_skill_think_timer = random.uniform(0.35, 0.75) * (
      1.9, 1.5, 1.2, 1.0
  )[player.cpu_level - 1]

  if player.is_broken:
    for i, sk in enumerate(player.slots):
      if sk == "speed":
        player.use_skill(i, ball)
        return
    return

  if player.hp <= player.max_hp - HEAL_AMOUNT:
    for i, sk in enumerate(player.slots):
      if sk == "heal":
        player.use_skill(i, ball)
        return

  distance = math.hypot(ball.x - player.x, ball.y - player.y)
  valid_indices = [
      i
      for i, sk in enumerate(player.slots[:3])
      if (sk == "heal" and player.hp <= player.max_hp - HEAL_AMOUNT)
      or (sk == "power" and distance < 190 and player.power_timer <= 0)
      or (sk == "speed" and player.stamina < player.max_stamina * 0.55)
  ]
  if valid_indices:
    player.use_skill(random.choice(valid_indices), ball)


@dataclass(frozen=True)
class CpuSkillContext:
  player: object
  ball: object
  index: int
  distance: float
  threat: bool
  danger: bool
  enemy_deep: bool
  hp_missing: float
  stamina_ratio: float


def _score_rainbless(ctx: CpuSkillContext) -> float | None:
  p = ctx.player
  if p.hp > p.max_hp - (BASIC_HEAL_AMOUNT if ctx.index < 2 else 25):
    return None
  if ctx.index == 2 and p.heal_timer > 0:
    return None
  return 5.0 + ctx.hp_missing / max(1, p.max_hp) * 5.0 + (0.5 if ctx.index == 2 else 0.0)


def _score_giant(ctx: CpuSkillContext) -> float | None:
  p = ctx.player
  if ctx.index < 2 and p.stamina < p.max_stamina * 0.55:
    return 6.0 + (1.0 - ctx.stamina_ratio) * 4.0
  if ctx.index == 2 and ctx.threat:
    return 7.5 if ctx.danger else 4.0
  return None


def _score_power(ctx: CpuSkillContext) -> float | None:
  p = ctx.player
  if not (ctx.threat or (ctx.index < 2 and ctx.enemy_deep)):
    return None
  if (p.doubles and not p.formation_front) or p.power_timer > 0 or p.basic_power_timer > 0:
    return None
  return 5.0 + (1.0 if ctx.index == 2 else 0.0)


def _score_speed(ctx: CpuSkillContext) -> float | None:
  p = ctx.player
  if ctx.index == 2 and ctx.threat:
    return (6.5 if ctx.danger else 4.0) + 0.5
  if ctx.index < 2 and ctx.threat and p.stamina > 25 and ctx.distance > 80 * p.scale:
    return 6.5 if ctx.danger else 4.0
  return None


def _score_booom(ctx: CpuSkillContext) -> float | None:
  p = ctx.player
  toward_enemy = ctx.ball.vx > 0 if p.side == 1 else ctx.ball.vx < 0
  if p.cpu_level >= 3 and not toward_enemy:
    return None
  if ctx.index == 2 and p.cpu_level >= 3:
    # Wait until the ball leaves our movement area and our own contact range.
    past_own_limit = (ctx.ball.x >= p.geometry.left_move_limit if p.side == 1
                      else ctx.ball.x <= p.geometry.right_move_limit)
    margin = (20.0 if p.cpu_level >= 4 else 0.0) * p.scale
    if not past_own_limit or ctx.distance <= p.radius + ctx.ball.radius + margin:
      return None
    if p.booom_stacks <= 0 or ctx.ball.booom_owner is not None:
      return None
    return 5.0
  deep_opportunity = ctx.enemy_deep and (ctx.index < 2 or p.cpu_level >= 4)
  if not (ctx.threat or deep_opportunity):
    return None
  if ctx.index == 2 and (p.booom_stacks <= 0 or ctx.ball.booom_owner is not None):
    return None
  return 5.0


def _score_haste(ctx: CpuSkillContext) -> float | None:
  p = ctx.player
  if ctx.index == 2 and (p.haste_rift is None or ctx.threat):
    return 4.5 if p.haste_rift is None else 6.0
  if ctx.index < 2 and p.sp >= MAX_SP * 0.75 and p.haste_mag_timer <= 0:
    return 6.0
  return None


def _drinker_emergency_defense(ctx: CpuSkillContext, alcohol_after: float) -> bool:
  """Consider an unsafe drink only for an imminent, hard-to-stop castle hit."""
  p, ball = ctx.player, ctx.ball
  geom = p.geometry
  toward_castle = ball.vx < 0 if p.side == 1 else ball.vx > 0
  own_half = ball.x < geom.center_x if p.side == 1 else ball.x > geom.center_x
  if not toward_castle or not own_half or alcohol_after >= DRINKER_ALCOHOL_MAX:
    return False
  castle_x = geom.field_left + ball.radius if p.side == 1 else geom.field_right - ball.radius
  time_to_castle = (castle_x - ball.x) / ball.vx
  if not 0 <= time_to_castle <= 1.5 or p.hp > p.max_hp * 0.3:
    return False

  # Estimate whether the ball passes the player before they can reach its path.
  time_to_player = (p.x - ball.x) / ball.vx
  behind = time_to_player <= 0
  intercept_time = max(0.0, time_to_player)
  top, bottom = geom.field_top + ball.radius, geom.field_bottom - ball.radius
  height = bottom - top
  projected = (ball.y - top + ball.vy * intercept_time) % (2 * height)
  ball_y = top + (projected if projected <= height else 2 * height - projected)
  needed = max(0.0, abs(ball_y - p.y) - p.radius - ball.radius)
  hard_to_block = behind or ctx.stamina_ratio <= 0.35 or needed > p.base_speed * intercept_time
  if not hard_to_block:
    return False

  estimated_hit = ball.base_damage + max(0, BASE_ATK - p.current_def)
  if ball.is_smashed:
    estimated_hit = estimated_hit * 1.5 + (BASE_MAG + ball.smash_mag_bonus) * 2
  if p.doubles:
    estimated_hit = math.ceil(estimated_hit * DOUBLES_DAMAGE_MULTIPLIER)
  shield_room = max(0.0, p.max_hp - p.hp - p.shield_amount)
  shield_gain = min(DRINKER_SHIELD_AMOUNT, shield_room)
  damage_after = (max(0.0, alcohol_after - DRINKER_DAMAGE_THRESHOLD)
                  / DRINKER_ALCOHOL_DECAY * DRINKER_DAMAGE_PER_SECOND)
  damage_now = (max(0.0, p.alcohol - DRINKER_DAMAGE_THRESHOLD)
                / DRINKER_ALCOHOL_DECAY * DRINKER_DAMAGE_PER_SECOND)
  hp_after_hit = p.hp - max(0.0, estimated_hit - p.shield_amount - shield_gain)
  return (p.hp + p.shield_amount <= estimated_hit
          and shield_gain > damage_after - damage_now and hp_after_hit > damage_after)


def _score_drinker(ctx: CpuSkillContext) -> float | None:
  player = ctx.player
  if ctx.index == 2:
    if player.drinker_bottles <= 0:
      return None
    alcohol_after = player.alcohol + DRINKER_ALCOHOL_PER_BOTTLE
    if player.cpu_level >= 3:
      if alcohol_after > DRINKER_DAMAGE_THRESHOLD:
        if player.cpu_level >= 4 and _drinker_emergency_defense(ctx, alcohol_after):
          return 10.0
        return None
    elif player.alcohol >= DRINKER_DAMAGE_THRESHOLD:
      return None
    if player.cpu_level >= 4:
      toward_enemy = ctx.ball.vx > 0 if player.side == 1 else ctx.ball.vx < 0
      attack = toward_enemy and (ctx.threat or ctx.enemy_deep)
      shield_room = player.max_hp - player.hp - player.shield_amount
      defense = ctx.danger and shield_room > 0
      if not (attack or defense):
        return None
      return 7.0 if defense else 5.0
    if ctx.threat or ctx.hp_missing >= 12:
      return 5.0 + (2.0 if ctx.danger else 0.0)
  elif ctx.hp_missing >= 6 or player.stamina < player.max_stamina * 0.5:
    return 5.5
  return None


def _score_miko(ctx: CpuSkillContext) -> float | None:
  if ctx.index == 2:
    return 7.0 if ctx.danger else 5.8
  if ctx.threat or ctx.hp_missing >= 12:
    return 6.0 if ctx.danger else 5.0
  return None


def _score_grim(ctx: CpuSkillContext) -> float | None:
  if ctx.index == 2:
    return 9.0 if ctx.ball.game_level >= 1 and not ctx.player.grim_active and ctx.player.grim_smashes_remaining == 0 else None
  if ctx.player.grim_sub_timer <= 0 and ctx.threat:
    return 7.0 if ctx.hp_missing >= 8 else 5.0
  return None


def _score_poison(ctx: CpuSkillContext) -> float | None:
  from smash_demo.shared.simulation.abilities.poisoner import pending_poison_ticks
  p=ctx.player
  attacking=ctx.ball.vx*(1 if p.side==1 else -1)>0
  if ctx.index==2:
    if pending_poison_ticks(ctx.ball,p)>=2:
      return 9.0
    if attacking and (ctx.enemy_deep or ctx.threat):
      return 7.5
  elif attacking and ctx.enemy_deep and p.poison_sub_timer<=0:
    return 7.0
  return None


_CPU_SKILL_SCORERS = {
    "Power": _score_power,
    "Rainbless": _score_rainbless,
    "Speed": _score_speed,
    "Giant": _score_giant,
    "Haste": _score_haste,
    "Booom": _score_booom,
    "Drinker": _score_drinker,
    "Shrine Maiden": _score_miko,
    "Grim Reaper": _score_grim,
    "Poisoner": _score_poison,
}


def update_doubles_cpu_skills(player, dt: float, ball) -> None:
  geom = player.geometry
  player.cpu_skill_think_timer -= dt
  if player.cpu_skill_think_timer > 0 or player.is_broken:
    return
  player.cpu_skill_think_timer = random.uniform(0.45, 0.85) * (
      2.0, 1.55, 1.2, 1.0
  )[player.cpu_level - 1]
  if random.random() < (0.30, 0.18, 0.08, 0.0)[player.cpu_level - 1]:
    return
  distance = math.hypot(ball.x - player.x, ball.y - player.y)
  threat = distance < 190 * player.scale
  choices = []
  hp_missing = player.max_hp - player.hp
  stamina_ratio = player.stamina / player.max_stamina
  enemy_deep = player.cpu_level >= 3 and (
      ball.x >= (geom.right_move_limit + geom.field_right) / 2
      if player.side == 1
      else ball.x <= (geom.field_left + geom.left_move_limit) / 2
  )
  own_half = ball.x < geom.center_x if player.side == 1 else ball.x > geom.center_x
  toward_castle = ball.vx < 0 if player.side == 1 else ball.vx > 0
  danger = threat and own_half and toward_castle
  if player.sp >= MAX_SP and not ball.is_smashed and threat:
    choices.append((8.0 if danger else 5.5, 3))
  for index, skill in enumerate(player.slots[:3]):
    if player.slot_cooldowns[index] > 0 or (
        index < 2 and not player.has_basic_uses(index)
    ):
      continue
    scorer = _CPU_SKILL_SCORERS.get(skill)
    if scorer is None:
      continue
    priority = scorer(
        CpuSkillContext(
            player=player,
            ball=ball,
            index=index,
            distance=distance,
            threat=threat,
            danger=danger,
            enemy_deep=enemy_deep,
            hp_missing=hp_missing,
            stamina_ratio=stamina_ratio,
        )
    )
    if priority is not None:
      choices.append((priority, index))
  if choices:
    _, best = max(
        (priority + random.uniform(-0.35, 0.35), index)
        for priority, index in choices
    )
    player.use_skill(best, ball)
