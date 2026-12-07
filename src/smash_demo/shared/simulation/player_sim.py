"""プレイヤーエンティティ（Player）のステータス管理・移動更新・スタミナ/Break 処理。"""
import math
import random

from smash_demo.shared.rules.modes import (
    DOUBLES_STAMINA_MULTIPLIER,
)
from smash_demo.shared.rules.player import (
    BASE_ATK,
    BREAK_DURATION,
    BREAK_SPEED_MULTIPLIER,
    CORROSION_FLASH_DURATION,
    HIT_COOLDOWN,
    MAX_HP,
    MAX_SMASH_STOCK,
    MAX_SP,
    MAX_STAMINA,
    MOUSE_MAX_SPEED_MULTIPLIER,
    PLAYER_BASE_SPEED,
    PLAYER_CASTLE_CORE_GAP,
    PLAYER_CORE_RADIUS,
    PLAYER_RADIUS,
    SP_READY_FLASH_DURATION,
    STAMINA_COST_ON_HIT,
    STAMINA_REGEN_PER_SEC,
)
from smash_demo.shared.rules.skills import (
    BASIC_POWER_ATK_BONUS,
    BASIC_SKILL_USES,
    BOOOM_MAX_STACKS,
    BOOOM_STACK_INTERVAL,
    DASH_DISTANCE,
    DASH_DURATION,
    DASH_SPEED_GROWTH_RATIO,
    HASTE_MAG_BONUS,
    HEAL_AMOUNT,
    POWER_ATK_BONUS,
    SPEED_MULTIPLIER,
)

from smash_demo.shared.rules.geometry import DEFAULT_GEOMETRY, MatchGeometry
from smash_demo.shared.simulation.cpu_ai import (
    compute_cpu_move,
    compute_doubles_cpu_move,
    formation_score,
    update_cpu_skills,
    update_doubles_cpu_skills,
    update_doubles_formation,
)
from smash_demo.shared.simulation.skills import draw_card, execute_skill


class Player:
  def __init__(
      self,
      pid,
      x,
      y,
      color,
      key_map,
      skill_keys,
      img,
      is_cpu=False,
      fixed_team=None,
      side=None,
      scale=1.0,
      health=None,
      control_id=None,
      shields=None,
      health_limit=None,
      geometry: MatchGeometry = DEFAULT_GEOMETRY,
  ):
    self.pid = pid
    self.side = side if side is not None else pid
    self.scale = scale
    self.geometry = geometry
    self.control_id = control_id
    self.teammate = None
    self.doubles = False
    self.formation_front = False
    self.formation_timer = 0.0
    self.health = health if health is not None else [MAX_HP]
    self.health_limit = health_limit if health_limit is not None else [MAX_HP]
    self.corrosion_flash = 0.0
    self.shields = shields if shields is not None else []
    self.x = float(x)
    self.y = float(y)
    self.vx = 0.0
    self.vy = 0.0
    self.radius = max(1, round(PLAYER_RADIUS * scale))
    self.core_radius = max(1, round(PLAYER_CORE_RADIUS * scale))
    self.base_speed = PLAYER_BASE_SPEED * scale
    self.attack_growth = 0
    self.color = color
    self.key_map = key_map
    self.skill_keys = skill_keys
    self.img = img
    self.is_cpu = is_cpu
    self.fixed_team = tuple(fixed_team) if fixed_team else None
    self.slot_cooldowns = [0.0, 0.0, 0.0]
    self.basic_uses = [BASIC_SKILL_USES, BASIC_SKILL_USES]
    self.move_input = (0.0, 0.0)
    self.dash_timer = 0.0
    self.dash_direction = (0.0, 0.0)
    self.basic_power_timer = 0.0
    self.haste_mag_timer = 0.0
    self.haste_rift = None
    self.haste_slash = None
    self.haste_warp_trail = None
    self.heal_timer = 0.0
    self.giant_timer = 0.0
    self.booom_stacks = 1 if self.fixed_team and self.fixed_team[2] == "Booom" else 0
    self.booom_charge = 0.0
    self.booom_debuff_timer = 0.0
    self.booom_forced_delay = 0.0
    self.booom_flinch_timer = 0.0
    self.booom_knockback_x = 0.0
    self.booom_knockback_y = 0.0

    self.hp = MAX_HP
    self.stamina = MAX_STAMINA
    self.stamina_regen_delay = 0.0
    self.break_timer = 0.0
    self.hit_cooldown_timer = 0.0

    self.power_timer = 0.0
    self.speed_timer = 0.0

    self.slots = (
        list(self.fixed_team) + ["Smash Ball"]
        if self.fixed_team
        else ["heal", "power", "speed", "Smash Ball"]
    )
    self.skill_cooldown = 0.0
    self.deck = []
    self.sp = 0.0
    self.sp_flash_timer = 0.0

    self.cpu_skill_think_timer = 0.8
    self.cpu_level = 4
    self.cpu_move_timer = 0.0
    self.cpu_move = (0.0, 0.0)

  @property
  def hp(self):
    return self.health[0]

  @hp.setter
  def hp(self, value):
    self.health[0] = value

  @property
  def max_hp(self):
    return self.health_limit[0]

  @max_hp.setter
  def max_hp(self, value):
    self.health_limit[0] = max(0.0, min(MAX_HP, value))

  def apply_corrosion(self, amount, flash=False):
    if amount <= 0 or self.max_hp <= 0:
      return
    self.max_hp = self.max_hp - amount
    self.hp = min(self.hp, self.max_hp)
    overflow = max(0.0, self.hp + self.shield_amount - self.max_hp)
    if overflow:
      self.absorb_damage(overflow)
    if flash:
      self.corrosion_flash = CORROSION_FLASH_DURATION

  @property
  def shield_amount(self):
    return sum(shield["amount"] for shield in self.shields)

  def update_shields(self, dt):
    for shield in self.shields:
      shield["remaining"] -= dt
    self.shields[:] = [
        shield for shield in self.shields
        if shield["remaining"] > 0 and shield["amount"] > 0
    ]

  def absorb_damage(self, damage):
    for shield in self.shields:
      absorbed = min(damage, shield["amount"])
      shield["amount"] -= absorbed
      damage -= absorbed
      if damage <= 0:
        break
    self.shields[:] = [shield for shield in self.shields if shield["amount"] > 0]
    return damage

  def restore_hp(self, amount):
    self.hp = min(self.max_hp, self.hp + max(0.0, amount))
    overflow = max(0.0, self.hp + self.shield_amount - self.max_hp)
    if overflow:
      self.absorb_damage(overflow)

  def add_shield(self, amount, duration):
    capacity = max(0.0, self.max_hp - self.hp - self.shield_amount)
    amount = min(max(0.0, amount), capacity)
    if amount > 0:
      self.shields.append({"amount": amount, "remaining": duration})

  @property
  def is_broken(self):
    return self.break_timer > 0

  @property
  def current_atk(self):
    atk = BASE_ATK + self.attack_growth
    if self.power_timer > 0:
      atk += POWER_ATK_BONUS
    if self.basic_power_timer > 0:
      atk += BASIC_POWER_ATK_BONUS
    return atk

  @property
  def current_mag(self):
    return HASTE_MAG_BONUS if self.haste_mag_timer > 0 else 0

  @property
  def current_speed(self):
    spd = self.base_speed
    if self.is_broken:
      spd *= BREAK_SPEED_MULTIPLIER
    elif self.speed_timer > 0:
      spd *= SPEED_MULTIPLIER
    return spd

  def has_basic_uses(self, slot_idx):
    return self.slots[slot_idx] == "Speed" or self.basic_uses[slot_idx] > 0

  def basic_uses_label(self, slot_idx):
    return "∞" if self.slots[slot_idx] == "Speed" else str(self.basic_uses[slot_idx])

  def update(self, dt, keys, ball, stick=(0.0, 0.0), move_override=None):
    geom = self.geometry
    old_x, old_y = self.x, self.y
    self.corrosion_flash = max(0.0, self.corrosion_flash - dt)
    if not self.doubles:
      self.update_shields(dt)
    if self.hit_cooldown_timer > 0:
      self.hit_cooldown_timer = max(0.0, self.hit_cooldown_timer - dt)
    if self.power_timer > 0:
      self.power_timer = max(0.0, self.power_timer - dt)
    if self.speed_timer > 0:
      self.speed_timer = max(0.0, self.speed_timer - dt)
    self.basic_power_timer = max(0.0, self.basic_power_timer - dt)
    self.haste_mag_timer = max(0.0, self.haste_mag_timer - dt)
    if self.haste_warp_trail is not None:
      self.haste_warp_trail[4] = max(0.0, self.haste_warp_trail[4] - dt)
      if self.haste_warp_trail[4] <= 0:
        self.haste_warp_trail = None
    self.giant_timer = max(0.0, self.giant_timer - dt)
    self.radius = max(
        1, round(PLAYER_RADIUS * self.scale * (3 if self.giant_timer > 0 else 1))
    )
    if self.heal_timer > 0:
      heal_dt = min(dt, self.heal_timer)
      self.restore_hp(HEAL_AMOUNT * heal_dt / 5.0)
      self.heal_timer = max(0.0, self.heal_timer - dt)
    old_special_cooldown = self.slot_cooldowns[2]
    self.slot_cooldowns = [max(0.0, cd - dt) for cd in self.slot_cooldowns]
    if self.fixed_team and self.fixed_team[2] == "Booom" and self.booom_stacks < BOOOM_MAX_STACKS:
      if old_special_cooldown > 0 and self.slot_cooldowns[2] == 0:
        self.booom_stacks = max(1, self.booom_stacks)
      self.booom_charge += max(0.0, dt - old_special_cooldown)
      while self.booom_charge >= BOOOM_STACK_INTERVAL and self.booom_stacks < BOOOM_MAX_STACKS:
        self.booom_charge -= BOOOM_STACK_INTERVAL
        self.booom_stacks += 1
      if self.booom_stacks == BOOOM_MAX_STACKS:
        self.booom_charge = 0.0
    self.booom_debuff_timer = max(0.0, self.booom_debuff_timer - dt)
    forced_delay = self.booom_forced_delay
    self.booom_forced_delay = max(0.0, forced_delay - dt)
    flinch = self.booom_flinch_timer
    self.booom_flinch_timer = max(0.0, flinch - dt)
    if self.skill_cooldown > 0:
      self.skill_cooldown = max(0.0, self.skill_cooldown - dt)
    if self.sp_flash_timer > 0:
      self.sp_flash_timer = max(0.0, self.sp_flash_timer - dt)

    if self.is_cpu:
      if self.doubles:
        self._update_doubles_formation(dt, ball)
      self._cpu_update_skills(dt, ball)

    regen_dt = max(
        0.0,
        dt - max(forced_delay, 0.0 if self.giant_timer > 0 else self.stamina_regen_delay),
    )
    self.stamina_regen_delay = max(0.0, self.stamina_regen_delay - dt)
    if self.is_broken:
      self.break_timer -= dt
      if self.break_timer <= 0:
        self.break_timer = 0.0
        self.stamina = MAX_STAMINA
    elif self.stamina < MAX_STAMINA:
      self.stamina = min(MAX_STAMINA, self.stamina + STAMINA_REGEN_PER_SEC * regen_dt)

    if self.is_cpu:
      self.cpu_move_timer -= dt
      if self.cpu_move_timer <= 0:
        self.cpu_move_timer = (0.30, 0.20, 0.10, 0.0)[self.cpu_level - 1]
        dx, dy = self._cpu_get_move(ball)
        if self.cpu_level < 4:
          dy += random.uniform(-1, 1) * (45, 28, 12)[self.cpu_level - 1]
        self.cpu_move = (dx, dy)
      dx, dy = self.cpu_move
      dx, dy = self._cpu_conserve_stamina(ball, dx, dy)
    elif move_override is not None:
      dx, dy = move_override
    else:
      dx, dy = 0.0, 0.0
      if keys[self.key_map["up"]]:
        dy -= 1.0
      if keys[self.key_map["down"]]:
        dy += 1.0
      if keys[self.key_map["left"]]:
        dx -= 1.0
      if keys[self.key_map["right"]]:
        dx += 1.0
      dx += stick[0]
      dy += stick[1]

    self.move_input = (dx, dy)

    self.x += self.booom_knockback_x
    self.y += self.booom_knockback_y
    self.booom_knockback_x = self.booom_knockback_y = 0.0

    if self.is_broken or flinch > 0:
      self.dash_timer = 0.0
    movement_dt = max(0.0, dt - flinch)
    dash_dt = min(movement_dt, self.dash_timer)
    if dash_dt > 0:
      speed_ratio = self.current_speed / (PLAYER_BASE_SPEED * self.scale)
      dash_distance = DASH_DISTANCE * self.scale * (
          1.0 + DASH_SPEED_GROWTH_RATIO * (speed_ratio - 1.0)
      )
      dash_speed = dash_distance / DASH_DURATION
      self.x += self.dash_direction[0] * dash_speed * dash_dt
      self.y += self.dash_direction[1] * dash_speed * dash_dt
      self.dash_timer = max(0.0, self.dash_timer - dash_dt)

    if dash_dt == 0 and (dx != 0 or dy != 0):
      length = math.hypot(dx, dy)
      max_length = MOUSE_MAX_SPEED_MULTIPLIER if move_override is not None else 1.0
      if length > max_length:
        dx *= max_length / length
        dy *= max_length / length
      self.x += dx * self.current_speed * movement_dt
      self.y += dy * self.current_speed * movement_dt

    base_radius = PLAYER_RADIUS * self.scale
    self.y = max(geom.field_top + base_radius, min(geom.field_bottom - base_radius, self.y))
    if self.side == 1:
      self.x = max(
          geom.field_left + self.core_radius + PLAYER_CASTLE_CORE_GAP * self.scale,
          min(geom.left_move_limit - self.core_radius, self.x),
      )
    else:
      self.x = max(
          geom.right_move_limit + self.core_radius,
          min(
              geom.field_right - self.core_radius - PLAYER_CASTLE_CORE_GAP * self.scale,
              self.x,
          ),
      )
    self.vx = (self.x - old_x) / dt if dt else 0.0
    self.vy = (self.y - old_y) / dt if dt else 0.0

  def _cpu_get_move(self, ball):
    return compute_cpu_move(self, ball)

  def _cpu_conserve_stamina(self, ball, dx, dy):
    if self.cpu_level < 3 or self.stamina >= MAX_STAMINA * 0.5:
      return dx, dy
    moving_away = ball.vx > 0 if self.side == 1 else ball.vx < 0
    if not moving_away:
      return dx, dy
    away_x, away_y = self.x - ball.x, self.y - ball.y
    distance = math.hypot(away_x, away_y)
    buffer = (15.0 if self.cpu_level == 3 else 45.0) * self.scale
    if distance >= self.radius + ball.radius + buffer:
      return dx, dy
    if distance == 0:
      away_x, away_y, distance = (-1.0 if self.side == 1 else 1.0), 0.0, 1.0
    nx, ny = away_x / distance, away_y / distance
    length = math.hypot(dx, dy)
    if length > 1.0:
      dx, dy = dx / length, dy / length
    inward = dx * nx + dy * ny
    if inward < 0:
      dx -= inward * nx
      dy -= inward * ny
    if distance < self.radius + ball.radius:
      retreat = 0.2 if self.cpu_level == 3 else 0.35
      outward = dx * nx + dy * ny
      if outward < retreat:
        dx += (retreat - outward) * nx
        dy += (retreat - outward) * ny
    return dx, dy

  def _formation_score(self, ball):
    return formation_score(self, ball)

  def _update_doubles_formation(self, dt, ball):
    update_doubles_formation(self, dt, ball)

  def _doubles_cpu_move(self, ball):
    return compute_doubles_cpu_move(self, ball)

  def _cpu_update_skills(self, dt, ball):
    update_cpu_skills(self, dt, ball)

  def _doubles_cpu_skills(self, dt, ball):
    update_doubles_cpu_skills(self, dt, ball)

  def on_ball_hit(self, extra_stamina_cost=0.0):
    if self.hit_cooldown_timer > 0 or self.is_broken:
      return False
    self.hit_cooldown_timer = HIT_COOLDOWN
    self.consume_stamina(STAMINA_COST_ON_HIT + extra_stamina_cost, ball_contact=True)
    return True

  def stamina_cost(self, amount):
    if self.doubles:
      amount *= DOUBLES_STAMINA_MULTIPLIER
    if self.giant_timer > 0:
      amount *= 0.75
    return max(0.0, amount)

  def consume_stamina(self, amount, ball_contact=False):
    spent = min(self.stamina, self.stamina_cost(amount))
    self.stamina -= spent
    if ball_contact:
      old_sp = self.sp
      self.sp = min(MAX_SP * MAX_SMASH_STOCK, self.sp + spent)
      if int(old_sp // MAX_SP) < int(self.sp // MAX_SP):
        self.sp_flash_timer = SP_READY_FLASH_DURATION
    if self.stamina <= 0:
      self.stamina = 0.0
      self.break_timer = BREAK_DURATION

  def draw_card(self):
    return draw_card(self)

  def use_skill(self, slot_idx, ball):
    execute_skill(self, slot_idx, ball)
