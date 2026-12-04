"""pygame-independent rules and authoritative game simulation."""
import math
import random

# ==========================================
# ゲームバランス・パラメータ設定
# ==========================================
WIDTH, HEIGHT = 1200, 720

# フィールド設定
FIELD_TOP = 110
FIELD_BOTTOM = HEIGHT - 130
BASE_HEIGHT = HEIGHT
BASE_FIELD_BOTTOM = FIELD_BOTTOM
DOUBLES_FIELD_BOTTOM = FIELD_TOP + round((BASE_FIELD_BOTTOM - FIELD_TOP) * 1.5)
DOUBLES_HEIGHT = DOUBLES_FIELD_BOTTOM + (BASE_HEIGHT - BASE_FIELD_BOTTOM)
FIELD_LEFT = 60
FIELD_RIGHT = WIDTH - 60
CENTER_X = WIDTH // 2
LEFT_MOVE_LIMIT = FIELD_LEFT + (FIELD_RIGHT - FIELD_LEFT) * 2 // 5
RIGHT_MOVE_LIMIT = FIELD_RIGHT - (FIELD_RIGHT - FIELD_LEFT) * 2 // 5

# ステータス初期値
MAX_HP = 120
CORROSION_HOLD_SECONDS = 5.5
CORROSION_INITIAL = 20.0
CORROSION_PER_SECOND = CORROSION_INITIAL * 2 / 5
CORROSION_FLASH_DURATION = 0.45
BASE_ATK = 30
MAX_STAMINA = 50.0
MAX_SP = 50.0
MAX_SMASH_STOCK = 2
SP_READY_FLASH_DURATION = 0.5
STAMINA_REGEN_PER_SEC = 4.0
STAMINA_REGEN_DELAY = 1.0      # ボールから離れてから回復が始まるまでの秒数
STAMINA_COST_ON_HIT = 4.0      # ボール接触時の基本スタミナ減少量
SMASH_EXTRA_STAMINA_COST = 9.0  # 相手のスマッシュを受けたときの追加消費
AURA_STAMINA_COST_PER_SEC = 5.0  # オーラにボールが重なっている間の消費量
BREAK_DURATION = 3.0           # Breakの継続時間（秒）
BREAK_SPEED_MULTIPLIER = 0.1   # Break中の移動速度倍率

# 移動・ボール物理
PLAYER_RADIUS = 26
PLAYER_CORE_RADIUS = 15
PLAYER_CASTLE_CORE_GAP = 12.0
PLAYER_BASE_SPEED = 370.0
BALL_RADIUS = 32
CASTLE_DAMAGE_COOLDOWN = 0.2
DAMAGE_POPUP_DURATION = 1.0
BALL_BASE_SPEED = 290.0
BALL_SPEED_PER_SECOND = 0.4
BALL_SPEED_PER_HIT = 3.0
BALL_DEEP_HIT_BONUS = 0.5  # extra hit-growth credit at full aura penetration
MAX_BALL_SPEED = 560.0
PLAYER_SPEED_MARGIN = 80.0
PLAYER_SPEED_GROWTH_RATIO = 0.6
GIANT_OUTWARD_IMPULSE = 0.65
ATTACK_GROWTH_INTERVAL = 60.0
ATTACK_GROWTH_AMOUNT = 2
AURA_CONTACT_DELAY = 0.08
CURVE_FROM_RUBBING = 0.04
MIN_SPIN_RATE = 0.08  # weaker rubbing does not produce spin
SPIN_STAMINA_COST_PER_RATE = 2.0
SPIN_DELAY = 0.35  # straight travel after leaving the aura, before spin bends the ball
SPIN_RAMP_DURATION = 0.5  # seconds from spin onset to full strength
MIN_SPIN_TURN_RADIUS = (FIELD_BOTTOM - FIELD_TOP) * 0.6
HIT_COOLDOWN = 0.18
MOUSE_MAX_SPEED_MULTIPLIER = 1.0

# スキル設定
SKILL_COOLDOWN = 5.0
SMASH_COOLDOWN = 1.0
HEAL_AMOUNT = 40
POWER_ATK_BONUS = 19
BASIC_POWER_ATK_BONUS = 8
BOOOM_MAX_STACKS = 3
BOOOM_STACK_INTERVAL = 4.0
BOOOM_REMOTE_DELAY = 1.0
BOOOM_BASIC_DURATION = 4.0
BOOOM_BASIC_REGEN_DELAY_MULTIPLIER = 2.5
BOOOM_BLAST_RADIUS_PER_STACK = PLAYER_RADIUS * 1.5
BOOOM_CASTLE_ATK_RATIO_PER_STACK = 1 / 3
BOOOM_STAMINA_DAMAGE_PER_STACK = 5.0
BOOOM_MAX_KNOCKBACK = 60.0
BOOOM_STACK_EFFECT_RATIO = (0.0, 0.6, 0.8, 1.0)
BOOOM_MAX_STACK_BLAST_MULTIPLIER = 1.25
BOOOM_FLINCH_DURATION = 0.5
BOOOM_BLAST_DURATION = 0.4
POWER_DURATION = 4.0
HASTE_MAG_BONUS = 18
HASTE_BASIC_DURATION = 4.0
HASTE_RIFT_DELAY = 3.0
HASTE_WARP_TRAIL_DURATION = 0.22
HASTE_SPECIAL_COOLDOWN = 8.0
HASTE_SLASH_SPEED = 960.0
HASTE_SLASH_LIFETIME = 0.625 / 6.0
HASTE_SLASH_HALF_HEIGHT = 104.49313336576176
HASTE_SLASH_TIP_OFFSET = 37.5
HASTE_SLASH_CURVE = 41.25
HASTE_SLASH_CENTER_PEAK = 0.2
HASTE_SLASH_INITIAL_SIZE = 0.3
HASTE_SLASH_GROWTH_TIME = 0.4 / 6.0
HASTE_SLASH_END_STRENGTH = 2.0 / 3.0
HASTE_SLASH_ANGLE_RATIO = 30.0 / 180.0
HASTE_SLASH_MIN_STEER_STRENGTH = 0.8
HASTE_SPEED_BONUS = 6.8
HASTE_DAMAGE_BONUS = 2.24
HASTE_BOOST_DISTANCE = 650.0
POWER_EXTRA_STAMINA_DMG = 5.0  # power状態中の相手がボールに触れたときの追加スタミナ減少
SPEED_MULTIPLIER = 2.0         # speedスキル発動時の移動速度倍率
SPEED_DURATION = 4.0
DASH_DISTANCE = 135.0
DASH_DURATION = 0.18
DASH_SPEED_GROWTH_RATIO = 0.5
# Keep horizontal distances, object sizes and speeds at singles scale.
DOUBLES_SCALE = 1.0
DOUBLES_LEVEL_GROWTH = 1.2
DOUBLES_STAMINA_MULTIPLIER = 1.5
BASIC_SKILL_USES = 2
BASIC_HEAL_AMOUNT = round(HEAL_AMOUNT / 2 * 2 / 3)
DOUBLES_BASIC_STAMINA_RECOVERY = MAX_STAMINA / 4 * 2 / 3
BASIC_HEAL_SHIELD_DURATION = 2.0
DOUBLES_DAMAGE_MULTIPLIER = 1.25

def set_match_geometry(doubles):
  global HEIGHT, FIELD_BOTTOM
  HEIGHT = DOUBLES_HEIGHT if doubles else BASE_HEIGHT
  FIELD_BOTTOM = DOUBLES_FIELD_BOTTOM if doubles else BASE_FIELD_BOTTOM


CHARACTERS = ("Power", "Rainbless", "Speed", "Giant", "Haste", "Booom")
FIXED_COOLDOWNS = (8.0, 8.0, 14.0)


def haste_slash_size(remaining):
  progress = max(0.0, min(1.0, (HASTE_SLASH_LIFETIME - remaining) / HASTE_SLASH_GROWTH_TIME))
  return HASTE_SLASH_INITIAL_SIZE + (1.0 - HASTE_SLASH_INITIAL_SIZE) * progress


def haste_slash_effect_factor(remaining):
  remaining_fraction = max(0.0, min(1.0, remaining / HASTE_SLASH_LIFETIME))
  return HASTE_SLASH_END_STRENGTH + (1.0 - HASTE_SLASH_END_STRENGTH) * remaining_fraction


def haste_steer_velocity(vx, vy, direction, strength):
  speed = math.hypot(vx, vy)
  if speed == 0:
    return vx, vy
  amount = max(0.0, min(1.0, strength))
  if amount == 0:
    return vx, vy
  angle = math.atan2(vy, abs(vx))
  angle *= 1.0 - (1.0 - HASTE_SLASH_ANGLE_RATIO) * amount
  return direction * speed * math.cos(angle), speed * math.sin(angle)


def haste_slash_steer_strength(contact_strength):
  # Contact strength ranges from 1 at the center to 0.25 at the edge.
  edge_fraction = max(0.0, min(1.0, (1.0 - contact_strength) / 0.75))
  return 1.0 - (1.0 - HASTE_SLASH_MIN_STEER_STRENGTH) * edge_fraction


def haste_reflect_velocity(vx, vy, ball_y, slash_y, direction, scale=1.0):
  """Reflect the ball against the local normal of the slash's curved edge."""
  half_height = HASTE_SLASH_HALF_HEIGHT * scale
  fraction = max(-1.0, min(1.0, (ball_y - slash_y) / half_height))
  normal_x = HASTE_SLASH_HALF_HEIGHT
  normal_y = 2.0 * direction * HASTE_SLASH_CURVE * fraction
  normal_length = math.hypot(normal_x, normal_y)
  normal_x /= normal_length
  normal_y /= normal_length
  inward = vx * normal_x + vy * normal_y
  return vx - 2.0 * inward * normal_x, vy - 2.0 * inward * normal_y


def haste_slash_contact(ball_x, ball_y, ball_radius, start_x, end_x, slash_y, direction, scale=1.0):
  """Return the hit strength for a moving curved slash, or zero on a miss."""
  half_height = HASTE_SLASH_HALF_HEIGHT * scale
  offset = abs(ball_y - slash_y)
  if offset > half_height + ball_radius:
    return 0.0
  fraction = min(1.0, offset / half_height)
  curve = direction * scale * (HASTE_SLASH_TIP_OFFSET - HASTE_SLASH_CURVE * fraction * fraction)
  left, right = sorted((start_x + curve, end_x + curve))
  if left - ball_radius <= ball_x <= right + ball_radius:
    falloff = max(
        0.0, (fraction - HASTE_SLASH_CENTER_PEAK) /
        (1.0 - HASTE_SLASH_CENTER_PEAK))
    return 1.0 - 0.75 * falloff
  return 0.0



class Player:
  def __init__(self, pid, x, y, color, key_map, skill_keys, img, is_cpu=False, fixed_team=None,
               side=None, scale=1.0, health=None, control_id=None, shields=None,
               health_limit=None):
    self.pid = pid
    self.side = side if side is not None else pid
    self.scale = scale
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

    # ステータス
    self.hp = MAX_HP
    self.stamina = MAX_STAMINA
    self.stamina_regen_delay = 0.0
    self.break_timer = 0.0
    self.hit_cooldown_timer = 0.0

    # バフタイマー
    self.power_timer = 0.0
    self.speed_timer = 0.0

    # 4枚目は常にSPで発動するスマッシュ
    self.slots = list(self.fixed_team) + ["Smash Ball"] if self.fixed_team else [
        "heal", "power", "speed", "Smash Ball"]
    self.skill_cooldown = 0.0
    self.deck = []
    self.sp = 0.0
    self.sp_flash_timer = 0.0

    # CPU用思考タイマー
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
    self.shields[:] = [shield for shield in self.shields
                       if shield["remaining"] > 0 and shield["amount"] > 0]

  def absorb_damage(self, damage):
    for shield in self.shields:
      absorbed = min(damage, shield["amount"])
      shield["amount"] -= absorbed
      damage -= absorbed
      if damage <= 0:
        break
    self.shields[:] = [
        shield for shield in self.shields if shield["amount"] > 0]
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
    self.radius = max(1, round(PLAYER_RADIUS * self.scale *
                      (3 if self.giant_timer > 0 else 1)))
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

    regen_dt = max(0.0, dt - max(forced_delay, 0.0 if self.giant_timer > 0 else self.stamina_regen_delay))
    self.stamina_regen_delay = max(0.0, self.stamina_regen_delay - dt)
    if self.is_broken:
      self.break_timer -= dt
      if self.break_timer <= 0:
        self.break_timer = 0.0
        self.stamina = MAX_STAMINA
    else:
      if self.stamina < MAX_STAMINA:
        self.stamina = min(MAX_STAMINA, self.stamina +
                           STAMINA_REGEN_PER_SEC * regen_dt)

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
      dash_distance = DASH_DISTANCE * self.scale * (1.0 + DASH_SPEED_GROWTH_RATIO * (speed_ratio - 1.0))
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
    self.y = max(FIELD_TOP + base_radius,
                 min(FIELD_BOTTOM - base_radius, self.y))
    if self.side == 1:
      self.x = max(FIELD_LEFT + self.core_radius + PLAYER_CASTLE_CORE_GAP *
                   self.scale, min(LEFT_MOVE_LIMIT - self.core_radius, self.x))
    else:
      self.x = max(RIGHT_MOVE_LIMIT + self.core_radius, min(FIELD_RIGHT -
                   self.core_radius - PLAYER_CASTLE_CORE_GAP * self.scale, self.x))
    self.vx = (self.x - old_x) / dt if dt else 0.0
    self.vy = (self.y - old_y) / dt if dt else 0.0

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

  def _cpu_get_move(self, ball):
    if self.doubles:
      return self._doubles_cpu_move(ball)
    right_limit = FIELD_RIGHT - self.core_radius - PLAYER_CASTLE_CORE_GAP * self.scale
    home_x = FIELD_RIGHT - 90
    center_y = (FIELD_TOP + FIELD_BOTTOM) / 2

    if ball.x >= self.x - 10:
      target_x = right_limit
      safe_dist = self.radius + ball.radius + 28
      if abs(ball.y - self.y) < safe_dist:
        if ball.y < center_y:
          target_y = ball.y + safe_dist
        else:
          target_y = ball.y - safe_dist
      else:
        target_y = self.y
    elif ball.vx > 0 or ball.x > CENTER_X:
      target_y = ball.y
      if ball.x > CENTER_X + 60 and ball.x < self.x - 15:
        target_x = max(CENTER_X + 80, ball.x + 15)
      else:
        target_x = home_x
    else:
      target_x = home_x
      target_y = center_y + (ball.y - center_y) * 0.4

    dx = target_x - self.x
    dy = target_y - self.y
    if abs(dx) < 8:
      dx = 0.0
    if abs(dy) < 8:
      dy = 0.0
    return dx, dy

  def _formation_score(self, ball):
    stamina = self.stamina / MAX_STAMINA
    score = stamina * 1.5 - (3.0 if self.is_broken else 0.0)
    score += 0.25 if self.sp >= MAX_SP else 0.0
    score += sum(cd <= 0 and (index == 2 or self.has_basic_uses(index))
                 for index, cd in enumerate(self.slot_cooldowns)) / 3 * 0.25
    if self.fixed_team:
      preferences = {"Power": 0.2, "Speed": 0.16,
                     "Giant": 0.2, "Rainbless": -0.15}
      for index, skill in enumerate(self.fixed_team):
        readiness = (0.0 if index < 2 and not self.has_basic_uses(index) else
                     1.0 if self.slot_cooldowns[index] <= 0 else 0.3)
        score += preferences.get(skill, 0) * readiness * \
            (1.0 if index == 2 else 0.4)
      if self.hp < MAX_HP * 0.5 and "Rainbless" in self.fixed_team:
        score -= 0.15
    own_front = self.x if self.side == 1 else WIDTH - self.x
    score += (own_front - FIELD_LEFT) / (CENTER_X - FIELD_LEFT) * 0.3
    score -= abs(self.y - ball.y) / (FIELD_BOTTOM - FIELD_TOP) * 0.2
    if self.hp < MAX_HP * 0.3:
      score -= 0.1 * (1.0 - stamina)
    return score

  def _update_doubles_formation(self, dt, ball):
    self.formation_timer -= dt
    if self.formation_timer > 0 or self.teammate is None:
      return
    self.formation_timer = 0.8
    own_score = self._formation_score(ball)
    teammate_score = self.teammate._formation_score(ball)
    self.formation_front = (
        own_score, -self.pid) > (teammate_score, -self.teammate.pid)
    if not self.teammate.is_cpu and not self.teammate.is_broken:
      teammate_depth = self.teammate.x - \
          FIELD_LEFT if self.side == 1 else FIELD_RIGHT - self.teammate.x
      half_width = (
          LEFT_MOVE_LIMIT - FIELD_LEFT) if self.side == 1 else (FIELD_RIGHT - RIGHT_MOVE_LIMIT)
      if teammate_depth > half_width * 0.6:
        self.formation_front = False
      elif teammate_depth < half_width * 0.3 and self.stamina > MAX_STAMINA * 0.3:
        self.formation_front = True

  def _doubles_cpu_move(self, ball):
    teammate = self.teammate
    toward_own_side = ball.vx < 0 if self.side == 1 else ball.vx > 0
    target_x = (LEFT_MOVE_LIMIT - 65 if self.formation_front else FIELD_LEFT +
                95) if self.side == 1 else (RIGHT_MOVE_LIMIT + 65 if self.formation_front else FIELD_RIGHT - 95)
    if teammate is not None:
      teammate_is_front = teammate.x > self.x if self.side == 1 else teammate.x < self.x
      if not self.formation_front and not teammate_is_front:
        target_x = FIELD_LEFT + 85 if self.side == 1 else FIELD_RIGHT - 85
    own_depth = ball.x - FIELD_LEFT if self.side == 1 else FIELD_RIGHT - ball.x
    own_width = LEFT_MOVE_LIMIT - \
        FIELD_LEFT if self.side == 1 else FIELD_RIGHT - RIGHT_MOVE_LIMIT
    if toward_own_side and own_depth < own_width * 0.55 and not self.is_broken:
      my_distance = math.hypot(ball.x - self.x, ball.y - self.y)
      teammate_distance = math.hypot(
          ball.x - teammate.x, ball.y - teammate.y) if teammate else float("inf")
      if my_distance <= teammate_distance or (teammate and teammate.is_broken):
        clearance = self.radius + ball.radius + 8
        target_x = ball.x - clearance if self.side == 1 else ball.x + clearance
        target_x = max(FIELD_LEFT + 60, min(LEFT_MOVE_LIMIT - self.core_radius, target_x)
                       ) if self.side == 1 else max(RIGHT_MOVE_LIMIT + self.core_radius, min(FIELD_RIGHT - 60, target_x))
    if toward_own_side and abs(ball.vx) > 1:
      travel = max(0.0, min(1.2, (target_x - ball.x) / ball.vx))
      height = FIELD_BOTTOM - FIELD_TOP
      projected = (ball.y - FIELD_TOP + ball.vy * travel) % (2 * height)
      target_y = FIELD_TOP + (projected if projected <=
                              height else 2 * height - projected)
    else:
      target_y = (FIELD_TOP + FIELD_BOTTOM) / 2 + (ball.y - (FIELD_TOP +
                                                             FIELD_BOTTOM) / 2) * (0.65 if self.formation_front else 0.35)
    if teammate is not None and abs(target_y - teammate.y) < 55:
      target_y += 45 if teammate.y < (FIELD_TOP + FIELD_BOTTOM) / 2 else -45
    target_y = max(FIELD_TOP + 35, min(FIELD_BOTTOM - 35, target_y))
    dx, dy = target_x - self.x, target_y - self.y
    return (0.0 if abs(dx) < 10 else dx, 0.0 if abs(dy) < 10 else dy)

  def _cpu_update_skills(self, dt, ball):
    if self.doubles:
      self._doubles_cpu_skills(dt, ball)
      return
    if not self.is_broken and self.sp >= MAX_SP and self.sp_flash_timer <= 0 and not ball.is_smashed:
      self.use_skill(3, ball)
      return

    if self.fixed_team:
      self._doubles_cpu_skills(dt, ball)
      return

    if self.skill_cooldown > 0:
      return

    self.cpu_skill_think_timer -= dt
    if self.cpu_skill_think_timer > 0:
      return
    self.cpu_skill_think_timer = random.uniform(0.35, 0.75) * (1.9, 1.5, 1.2, 1.0)[self.cpu_level - 1]

    if self.is_broken:
      for i, sk in enumerate(self.slots):
        if sk == "speed":
          self.use_skill(i, ball)
          return
      return

    if self.hp <= MAX_HP - HEAL_AMOUNT:
      for i, sk in enumerate(self.slots):
        if sk == "heal":
          self.use_skill(i, ball)
          return

    distance = math.hypot(ball.x - self.x, ball.y - self.y)
    valid_indices = [i for i, sk in enumerate(self.slots[:3])
                     if (sk == "heal" and self.hp <= MAX_HP - HEAL_AMOUNT)
                     or (sk == "power" and distance < 190 and self.power_timer <= 0)
                     or (sk == "speed" and self.stamina < MAX_STAMINA * 0.55)]
    if valid_indices:
      self.use_skill(random.choice(valid_indices), ball)

  def _doubles_cpu_skills(self, dt, ball):
    self.cpu_skill_think_timer -= dt
    if self.cpu_skill_think_timer > 0 or self.is_broken:
      return
    self.cpu_skill_think_timer = random.uniform(0.45, 0.85) * (2.0, 1.55, 1.2, 1.0)[self.cpu_level - 1]
    if random.random() < (0.30, 0.18, 0.08, 0.0)[self.cpu_level - 1]:
      return
    distance = math.hypot(ball.x - self.x, ball.y - self.y)
    threat = distance < 190 * self.scale
    choices = []
    hp_missing = MAX_HP - self.hp
    stamina_ratio = self.stamina / MAX_STAMINA
    enemy_deep = (self.cpu_level >= 3 and
                  (ball.x >= (RIGHT_MOVE_LIMIT + FIELD_RIGHT) / 2 if self.side == 1
                   else ball.x <= (FIELD_LEFT + LEFT_MOVE_LIMIT) / 2))
    own_half = ball.x < CENTER_X if self.side == 1 else ball.x > CENTER_X
    toward_castle = ball.vx < 0 if self.side == 1 else ball.vx > 0
    danger = threat and own_half and toward_castle
    if self.sp >= MAX_SP and not ball.is_smashed and threat:
      choices.append((8.0 if danger else 5.5, 3))
    for index, skill in enumerate(self.slots[:3]):
      if self.slot_cooldowns[index] > 0 or (index < 2 and not self.has_basic_uses(index)):
        continue
      if skill == "Rainbless" and self.hp <= MAX_HP - (BASIC_HEAL_AMOUNT if index < 2 else 25):
        priority = 5.0 + hp_missing / MAX_HP * \
            5.0 + (0.5 if index == 2 else 0.0)
        if index == 2 and self.heal_timer > 0:
          continue
        choices.append((priority, index))
      elif skill == "Giant" and ((index < 2 and self.stamina < MAX_STAMINA * 0.55) or (index == 2 and threat)):
        priority = (6.0 + (1.0 - stamina_ratio) *
                    4.0) if index < 2 else (7.5 if danger else 4.0)
        choices.append((priority, index))
      elif skill == "Power" and (threat or (index < 2 and enemy_deep)) and (not self.doubles or self.formation_front) and self.power_timer <= 0 and self.basic_power_timer <= 0:
        choices.append((5.0 + (1.0 if index == 2 else 0.0), index))
      elif skill == "Speed" and ((index == 2 and threat) or (index < 2 and threat and self.stamina > 25 and distance > 80 * self.scale)):
        choices.append(((6.5 if danger else 4.0) +
                       (0.5 if index == 2 else 0.0), index))
      elif skill == "Haste":
        if index == 2 and (self.haste_rift is None or threat):
          choices.append((4.5 if self.haste_rift is None else 6.0, index))
        elif index < 2 and self.sp >= MAX_SP * 0.75 and self.haste_mag_timer <= 0:
          choices.append((6.0, index))
      elif skill == "Booom" and (threat or (index < 2 and enemy_deep)) and (index < 2 or (self.booom_stacks > 0 and ball.booom_owner is None)):
        choices.append((5.0, index))
    if choices:
      _, best = max((priority + random.uniform(-0.35, 0.35), index)
                    for priority, index in choices)
      self.use_skill(best, ball)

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
    if self.deck:
      idx = random.randrange(len(self.deck))
      return self.deck.pop(idx)
    return "heal"

  def use_skill(self, slot_idx, ball):
    if self.booom_flinch_timer > 0 or slot_idx < 0 or slot_idx >= 4:
      return

    skill = self.slots[slot_idx]
    if skill is None:
      return

    if self.fixed_team and slot_idx < 3:
      if slot_idx == 2 and skill == "Booom" and ball.booom_owner == self.pid:
        if not self.is_broken and self.slot_cooldowns[2] <= FIXED_COOLDOWNS[2] - BOOOM_REMOTE_DELAY:
          ball.booom_remote_requested = True
        return
      if self.is_broken or self.slot_cooldowns[slot_idx] > 0:
        return
      if slot_idx < 2 and not self.has_basic_uses(slot_idx):
        return
      special = slot_idx == 2
      if skill == "Power":
        if special:
          self.power_timer = POWER_DURATION
        else:
          self.basic_power_timer = 4.0
      elif skill == "Rainbless":
        if special:
          self.heal_timer = 5.0
        else:
          self.restore_hp(BASIC_HEAL_AMOUNT)
          self.add_shield(BASIC_HEAL_AMOUNT, BASIC_HEAL_SHIELD_DURATION)
      elif skill == "Speed":
        if special:
          self.speed_timer = SPEED_DURATION
        else:
          dx, dy = self.move_input
          length = math.hypot(dx, dy)
          if length < 0.1 or self.stamina <= self.stamina_cost(10):
            return
          self.dash_direction = (dx / length, dy / length)
          self.dash_timer = DASH_DURATION
          self.consume_stamina(10)
      elif skill == "Giant":
        if special:
          self.giant_timer = 4.0
        else:
          amount = DOUBLES_BASIC_STAMINA_RECOVERY if self.doubles else MAX_STAMINA / 4
          self.stamina = min(MAX_STAMINA, self.stamina + amount)
      elif skill == "Haste":
        if not special:
          self.haste_mag_timer = HASTE_BASIC_DURATION
        elif self.haste_rift is None:
          self.haste_rift = [self.x, self.y]
          self.slot_cooldowns[2] = HASTE_RIFT_DELAY
          return
        else:
          warp_x, warp_y = self.x, self.y
          self.x, self.y = self.haste_rift
          self.haste_rift = None
          self.haste_warp_trail = [warp_x, warp_y, self.x, self.y, HASTE_WARP_TRAIL_DURATION]
          self.vx = self.vy = 0.0
          self.dash_timer = 0.0
          self.haste_slash = [self.x, self.y, HASTE_SLASH_LIFETIME, False]
          self.slot_cooldowns[2] = HASTE_SPECIAL_COOLDOWN
          return
      elif skill == "Booom":
        if special:
          if self.booom_stacks == 0 or ball.booom_owner is not None:
            return
          ball.booom_owner = self.pid
          ball.booom_side = self.side
          ball.booom_stacks = self.booom_stacks
          self.booom_stacks = 0
          self.booom_charge = 0.0
        else:
          ball.booom_basic_events.append(self.side)
      if special:
        self.slot_cooldowns[2] = FIXED_COOLDOWNS[2]
      else:
        if skill != "Speed":
          self.basic_uses[slot_idx] -= 1
        self.slot_cooldowns[0] = self.slot_cooldowns[1] = FIXED_COOLDOWNS[slot_idx]
      return

    if skill != "Smash Ball" and self.skill_cooldown > 0:
      return

    if self.is_broken and skill != "speed":
      return

    if skill == "Smash Ball" and (self.sp < MAX_SP or ball.is_smashed):
      return

    if skill == "heal":
      self.restore_hp(HEAL_AMOUNT)
      self.deck.extend(["heal", "power"])
      cd = SKILL_COOLDOWN

    elif skill == "power":
      self.power_timer = POWER_DURATION
      self.deck.extend(["power", "speed"])
      cd = SKILL_COOLDOWN

    elif skill == "speed":
      self.break_timer = 0.0
      self.stamina = MAX_STAMINA
      self.speed_timer = SPEED_DURATION
      self.deck.extend(["heal", "speed"])
      cd = SKILL_COOLDOWN

    elif skill == "Smash Ball":
      ball.activate_smash(self.pid, self.current_mag)
      self.sp -= MAX_SP
      self.sp_flash_timer = 0.0
      cd = SMASH_COOLDOWN

    else:
      return

    if skill != "Smash Ball":
      self.slots[slot_idx] = self.draw_card()
    self.skill_cooldown = max(self.skill_cooldown, cd)


class Ball:
  def __init__(self, img, smash_img=None, scale=1.0, level_growth=1.0):
    self.img = img
    self.smash_img = smash_img
    self.scale = scale
    self.level_growth = level_growth
    self.radius = max(1, round(BALL_RADIUS * scale))
    self.elapsed = 0.0
    self.hit_count = 0
    self.speed_hit_credit = 0.0
    self.aura_timers = {1: 0.0, 2: 0.0}
    self.aura_locked = {1: False, 2: False}
    self.in_aura = {1: False, 2: False}
    self.rubbing = {1: 0.0, 2: 0.0}
    self.castle_damage_cooldowns = {1: 0.0, 2: 0.0}
    self.curve_rate = 0.0
    self.spin_elapsed = 0.0
    self.damage_popups = []
    self.zone_hold_time = [0.0, 0.0]
    self.reset()

  @property
  def normal_speed(self):
    growth = (self.elapsed * BALL_SPEED_PER_SECOND +
              self.speed_hit_credit * BALL_SPEED_PER_HIT) * self.level_growth
    return min(MAX_BALL_SPEED, BALL_BASE_SPEED + growth) * self.scale

  def reset(self):
    self.x = float(CENTER_X)
    self.y = float((FIELD_TOP + FIELD_BOTTOM) // 2)
    angle = random.choice(
        [random.uniform(-0.5, 0.5), random.uniform(math.pi - 0.5, math.pi + 0.5)])
    self.vx = math.cos(angle) * self.normal_speed
    self.vy = math.sin(angle) * self.normal_speed
    self.smash_owner = None
    self.smash_mag_bonus = 0
    self.last_touch_pid = None
    self.haste_boost = 0.0
    self.haste_distance = 0.0
    self.booom_owner = None
    self.booom_side = None
    self.booom_stacks = 0
    self.booom_basic_events = []
    self.booom_blast = None
    self.booom_remote_requested = False

  @property
  def is_smashed(self):
    return self.smash_owner is not None

  def activate_smash(self, owner_pid, mag=0):
    if not self.is_smashed:
      self.vx *= 2.0
      self.vy *= 2.0
    self.smash_owner = owner_pid
    self.smash_mag_bonus = mag
    self.last_touch_pid = owner_pid

  def clear_smash(self):
    if self.is_smashed:
      speed = math.hypot(self.vx, self.vy)
      if speed > 0:
        self.vx = (self.vx / speed) * self.normal_speed
        self.vy = (self.vy / speed) * self.normal_speed
      self.smash_owner = None
      self.smash_mag_bonus = 0

  def haste_strength(self):
    return self.haste_boost * max(0.0, 1.0 - self.haste_distance / (HASTE_BOOST_DISTANCE * self.scale))

  def apply_haste_slash(self, strength, owner_pid):
    self.haste_boost = strength
    self.haste_distance = 0.0
    self.last_touch_pid = owner_pid

  def clear_haste_boost(self):
    if self.haste_boost <= 0:
      return
    self.haste_boost = 0.0
    self.haste_distance = 0.0
    speed = math.hypot(self.vx, self.vy)
    if speed:
      target = self.normal_speed * (2.0 if self.is_smashed else 1.0)
      self.vx *= target / speed
      self.vy *= target / speed

  def advance_damage_popups(self, dt):
    for popup in self.damage_popups:
      popup[3] += dt
    self.damage_popups = [
        popup for popup in self.damage_popups
        if popup[3] < DAMAGE_POPUP_DURATION
    ]

  def advance_zone_corrosion(self, dt, p1, p2):
    in_zone = (
        FIELD_LEFT <= self.x <= LEFT_MOVE_LIMIT,
        RIGHT_MOVE_LIMIT <= self.x <= FIELD_RIGHT,
    )
    for index, player in enumerate((p1, p2)):
      if not in_zone[index]:
        self.zone_hold_time[index] = 0.0
        continue
      previous = self.zone_hold_time[index]
      current = previous + dt
      self.zone_hold_time[index] = current
      crossed = previous < CORROSION_HOLD_SECONDS <= current
      before = max(0.0, previous - CORROSION_HOLD_SECONDS)
      after = max(0.0, current - CORROSION_HOLD_SECONDS)
      amount = (
          (CORROSION_INITIAL if crossed else 0.0)
          + (after - before) * CORROSION_PER_SECOND
      )
      pulse = crossed or math.floor(after + 1e-9) > math.floor(before + 1e-9)
      if amount > 0:
        player.apply_corrosion(amount, flash=pulse)

  def update(self, dt, p1, p2, extra_players=()):
    self.advance_damage_popups(dt)
    self.elapsed += dt
    players = (p1, p2, *extra_players)
    if self.booom_blast is not None:
      self.booom_blast[3] -= dt
      if self.booom_blast[3] <= 0:
        self.booom_blast = None
    if self.booom_remote_requested:
      self.booom_remote_requested = False
      self.detonate_booom(players)
    for side in self.booom_basic_events:
      for player in players:
        if player.side != side:
          player.booom_debuff_timer = BOOOM_BASIC_DURATION
    self.booom_basic_events.clear()
    for player in players:
      self.aura_timers.setdefault(player.pid, 0.0)
      self.aura_locked.setdefault(player.pid, False)
      self.in_aura.setdefault(player.pid, False)
      self.rubbing.setdefault(player.pid, 0.0)
    normal_speed = self.normal_speed
    for player in players:
      growth = max(0.0, normal_speed / self.scale - BALL_BASE_SPEED)
      convergence_scale = PLAYER_SPEED_MARGIN / (1.0 - PLAYER_SPEED_GROWTH_RATIO)
      speed_margin = PLAYER_SPEED_MARGIN * math.exp(-growth / convergence_scale)
      player.base_speed = (normal_speed / self.scale + speed_margin) * player.scale
      player.attack_growth = int(
          self.elapsed * self.level_growth / ATTACK_GROWTH_INTERVAL) * ATTACK_GROWTH_AMOUNT

    speed = math.hypot(self.vx, self.vy)
    target_speed = normal_speed * (2.0 if self.is_smashed else 1.0) * (1.0 + HASTE_SPEED_BONUS * self.haste_strength())
    if speed:
      self.vx *= target_speed / speed
      self.vy *= target_speed / speed

    # Substep both motions so even a moving core cannot cross the ball.
    # A slash can accelerate the ball within this frame; account for its
    # maximum speed before choosing collision substeps.
    collision_speed = target_speed
    if any(p.haste_slash is not None and (len(p.haste_slash) < 4 or not p.haste_slash[3]) for p in players):
      collision_speed = max(collision_speed, normal_speed * (2.0 if self.is_smashed else 1.0) * (1.0 + HASTE_SPEED_BONUS))
    relative_speed = collision_speed + max(math.hypot(p.vx, p.vy) for p in players)
    steps = max(1, math.ceil(relative_speed * dt / (self.radius / 2)))
    step_dt = dt / steps
    for step in range(steps):
      for pid in self.castle_damage_cooldowns:
        self.castle_damage_cooldowns[pid] = max(
            0.0, self.castle_damage_cooldowns[pid] - step_dt)
      if self.curve_rate:
        start_time = self.spin_elapsed
        self.spin_elapsed += step_dt
        active_dt = max(0.0, self.spin_elapsed - max(start_time, SPIN_DELAY))
        start_strength = min(
            1.0, max(0.0, (start_time - SPIN_DELAY) / SPIN_RAMP_DURATION))
        end_strength = min(
            1.0, max(0.0, (self.spin_elapsed - SPIN_DELAY) / SPIN_RAMP_DURATION))
        max_turn_rate = math.hypot(self.vx, self.vy) / \
            (MIN_SPIN_TURN_RADIUS * self.scale)
        turn_rate = max(-max_turn_rate, min(max_turn_rate, self.curve_rate))
        angle = turn_rate * (start_strength + end_strength) * 0.5 * active_dt
        cosine, sine = math.cos(angle), math.sin(angle)
        self.vx, self.vy = (self.vx * cosine - self.vy * sine,
                            self.vx * sine + self.vy * cosine)
      self.x += self.vx * step_dt
      self.y += self.vy * step_dt
      adjust_haste_speed = bool(self.haste_boost)
      if self.haste_boost:
        self.haste_distance += math.hypot(self.vx, self.vy) * step_dt
        if self.haste_distance >= HASTE_BOOST_DISTANCE * self.scale:
          self.haste_boost = 0.0
      for player in players:
        if player.haste_slash is None:
          continue
        slash_x, slash_y, remaining = player.haste_slash[:3]
        already_hit = len(player.haste_slash) > 3 and player.haste_slash[3]
        active_dt = min(step_dt, remaining)
        direction = 1 if player.side == 1 else -1
        next_x = slash_x + direction * HASTE_SLASH_SPEED * player.scale * active_dt
        slash_scale = player.scale * haste_slash_size(remaining - active_dt)
        strength = (0.0 if already_hit else
                    haste_slash_contact(self.x, self.y, self.radius, slash_x, next_x,
                                        slash_y, direction, slash_scale))
        if strength:
          effect_strength = strength * haste_slash_effect_factor(remaining - active_dt)
          self.apply_haste_slash(effect_strength, player.pid)
          if self.vx * direction <= 0:
            self.vx, self.vy = haste_reflect_velocity(self.vx, self.vy, self.y, slash_y, direction, slash_scale)
          self.vx, self.vy = haste_steer_velocity(self.vx, self.vy, direction, haste_slash_steer_strength(strength))
          self.spin_elapsed = 0.0
          adjust_haste_speed = True
          already_hit = True
        remaining -= active_dt
        player.haste_slash = [next_x, slash_y, remaining, already_hit] if remaining > 0 else None
      speed = math.hypot(self.vx, self.vy)
      if speed and adjust_haste_speed:
        adjusted = self.normal_speed * (2.0 if self.is_smashed else 1.0) * (1.0 + HASTE_SPEED_BONUS * self.haste_strength())
        self.vx *= adjusted / speed
        self.vy *= adjusted / speed

      if self.y - self.radius <= FIELD_TOP:
        self.y = FIELD_TOP + self.radius
        self.vy = abs(self.vy)
      elif self.y + self.radius >= FIELD_BOTTOM:
        self.y = FIELD_BOTTOM - self.radius
        self.vy = -abs(self.vy)

      for p in players:
        opponents = [other for other in players if other.side != p.side]
        remaining = dt - (step + 1) * step_dt
        px, py = p.x - p.vx * remaining, p.y - p.vy * remaining
        dx, dy = self.x - px, self.y - py
        dist = math.hypot(dx, dy)
        if dist >= self.radius + p.radius:
          if self.in_aura[p.pid]:
            spin = self.rubbing[p.pid]
            self.curve_rate = spin if abs(spin) >= MIN_SPIN_RATE else 0.0
            if self.curve_rate and not p.is_broken:
              p.consume_stamina(abs(spin) * SPIN_STAMINA_COST_PER_RATE, ball_contact=True)
            self.spin_elapsed = 0.0
            self.in_aura[p.pid] = False
            self.rubbing[p.pid] = 0.0
          self.aura_timers[p.pid] = 0.0
          self.aura_locked[p.pid] = False
          continue

        if self.booom_owner is not None and p.side != self.booom_side:
          self.detonate_booom(players)

        p.stamina_regen_delay = STAMINA_REGEN_DELAY * \
            (DOUBLES_STAMINA_MULTIPLIER if p.doubles else 1.0) * (BOOOM_BASIC_REGEN_DELAY_MULTIPLIER if p.booom_debuff_timer > 0 else 1.0)
        self.clear_haste_boost()
        if not self.in_aura[p.pid]:
          self.in_aura[p.pid] = True
          self.rubbing[p.pid] = 0.0
          self.curve_rate = 0.0
          self.spin_elapsed = 0.0
        if not p.is_broken:
          p.consume_stamina(AURA_STAMINA_COST_PER_SEC * step_dt, ball_contact=True)

        core_dist = self.radius + p.core_radius
        core_contact = dist <= core_dist
        nx, ny = (dx / dist, dy / dist) if dist else (1.0 if p.side ==
                                                      1 else -1.0, 0.0)
        if not p.is_broken:
          depth = min(1.0, max(0.0, (self.radius + p.radius - dist)
                               / (p.radius - p.core_radius)))
          tangent_speed = -p.vx * ny + p.vy * nx
          self.rubbing[p.pid] += tangent_speed / \
              self.scale * depth * CURVE_FROM_RUBBING * step_dt
        # Only a player moving toward the ball faster than the ball's
        # speed can press into the aura before it responds.
        pressing = p.vx * nx + p.vy * ny > math.hypot(self.vx, self.vy)
        if not self.aura_locked[p.pid] and not p.is_broken:
          self.aura_timers[p.pid] += step_dt
        ready = (not p.is_broken and not self.aura_locked[p.pid]
                 and (not pressing or self.aura_timers[p.pid] >= AURA_CONTACT_DELAY))
        if not core_contact and not ready:
          continue

        extra_cost = POWER_EXTRA_STAMINA_DMG if any(
            opponent.power_timer > 0 for opponent in opponents) else 0.0
        smash_player = next(
            (other for other in players if other.pid == self.smash_owner), None)
        if self.is_smashed and smash_player is not None and smash_player.side != p.side:
          extra_cost += SMASH_EXTRA_STAMINA_COST
        hit = not self.aura_locked[p.pid] and p.on_ball_hit(extra_cost)
        if hit:
          self.clear_smash()
          self.last_touch_pid = p.pid
          self.hit_count += 1
          penetration = min(1.0, max(0.0, (self.radius + p.radius - dist)
                                     / (p.radius - p.core_radius)))
          self.speed_hit_credit += 1.0 + penetration * BALL_DEEP_HIT_BONUS
          self.aura_locked[p.pid] = True
          self.aura_timers[p.pid] = 0.0
          if not core_contact:
            self.vx = nx * self.normal_speed
            self.vy = ny * self.normal_speed
            if not pressing:
              self.x = px + nx * (self.radius + p.radius + 0.01)
              self.y = py + ny * (self.radius + p.radius + 0.01)
        if core_contact:
          # Reflect the inward relative velocity against the moving core.
          inward = (self.vx - p.vx) * nx + (self.vy - p.vy) * ny
          if inward < 0:
            self.vx -= 2 * inward * nx
            self.vy -= 2 * inward * ny
          if hit and p.giant_timer > 0:
            self.vx += nx * self.normal_speed * GIANT_OUTWARD_IMPULSE
            self.vy += ny * self.normal_speed * GIANT_OUTWARD_IMPULSE
          self.x = px + nx * (core_dist + 0.01)
          self.y = py + ny * (core_dist + 0.01)

      if self.x - self.radius <= FIELD_LEFT:
        self.detonate_booom(players)
        self.x = FIELD_LEFT + self.radius
        self.vx = abs(self.vx)
        attacker = next((p for p in players if p.pid ==
                        self.last_touch_pid and p.side == 2), p2)
        self._damage_castle(target_player=p1, attacker=attacker)
        self.clear_haste_boost()
        self.clear_smash()
        self.curve_rate = 0.0
        self.rubbing = {p.pid: 0.0 for p in players}
      elif self.x + self.radius >= FIELD_RIGHT:
        self.detonate_booom(players)
        self.x = FIELD_RIGHT - self.radius
        self.vx = -abs(self.vx)
        attacker = next((p for p in players if p.pid ==
                        self.last_touch_pid and p.side == 1), p1)
        self._damage_castle(target_player=p2, attacker=attacker)
        self.clear_haste_boost()
        self.clear_smash()
        self.curve_rate = 0.0
        self.rubbing = {p.pid: 0.0 for p in players}

      self.advance_zone_corrosion(step_dt, p1, p2)

  def detonate_booom(self, players):
    if self.booom_owner is None:
      return
    stacks, side, owner = self.booom_stacks, self.booom_side, self.booom_owner
    ratio = BOOOM_STACK_EFFECT_RATIO[stacks]
    radius = BOOOM_BLAST_RADIUS_PER_STACK * BOOOM_MAX_STACKS * ratio * self.scale
    if stacks == BOOOM_MAX_STACKS:
      radius *= BOOOM_MAX_STACK_BLAST_MULTIPLIER
    self.booom_owner = self.booom_side = None
    self.booom_stacks = 0
    self.booom_remote_requested = False
    self.booom_blast = [self.x, self.y, radius, BOOOM_BLAST_DURATION]
    for player in players:
      if player.side == side:
        continue
      dx, dy = player.x - self.x, player.y - self.y
      distance = math.hypot(dx, dy)
      if distance <= radius + player.radius:
        player.consume_stamina(BOOOM_STAMINA_DAMAGE_PER_STACK * BOOOM_MAX_STACKS * ratio)
        player.booom_forced_delay = max(player.booom_forced_delay, STAMINA_REGEN_DELAY * 2)
        player.booom_flinch_timer = max(player.booom_flinch_timer, BOOOM_FLINCH_DURATION)
        nx, ny = (dx / distance, dy / distance) if distance else ((1.0 if side == 1 else -1.0), 0.0)
        player.booom_knockback_x += nx * BOOOM_MAX_KNOCKBACK * ratio * self.scale
        player.booom_knockback_y += ny * BOOOM_MAX_KNOCKBACK * ratio * self.scale
    castle_x = FIELD_RIGHT if side == 1 else FIELD_LEFT
    target = next((p for p in players if p.side != side), None)
    attacker = next((p for p in players if p.pid == owner), None)
    if target is not None and attacker is not None and abs(castle_x - self.x) <= radius:
      damage = target.absorb_damage(math.ceil(attacker.current_atk * BOOOM_CASTLE_ATK_RATIO_PER_STACK * BOOOM_MAX_STACKS * ratio))
      if damage > 0 and target.hp > 0:
        self.damage_popups.append([castle_x - 80 if side == 1 else castle_x + 80, self.y, damage, 0.0])
      target.hp = max(0, target.hp - damage)

  def _damage_castle(self, target_player, attacker):
    if self.castle_damage_cooldowns[target_player.pid] > 0:
      return
    dmg = attacker.current_atk
    if self.smash_owner == attacker.pid:
      dmg *= 2
      dmg += self.smash_mag_bonus
    dmg *= 1.0 + HASTE_DAMAGE_BONUS * self.haste_strength()
    dmg = math.ceil(dmg)
    if target_player.doubles:
      dmg = math.ceil(dmg * DOUBLES_DAMAGE_MULTIPLIER)
    dmg = target_player.absorb_damage(dmg)
    if dmg > 0 and target_player.hp > 0:
      popup_x = FIELD_LEFT + 80 if target_player.side == 1 else FIELD_RIGHT - 80
      self.damage_popups.append([popup_x, self.y, dmg, 0.0])
    target_player.hp = max(0, target_player.hp - dmg)
    self.castle_damage_cooldowns[target_player.pid] = CASTLE_DAMAGE_COOLDOWN


def damage_popup_style(damage):
  size = (0.78 + min(max(damage, 0.0), 150.0) / 150.0) * 0.5
  color = ((255, 95, 175) if damage >= 100 else
           (255, 145, 65) if damage >= 60 else
           (255, 225, 105) if damage >= 35 else (245, 250, 255))
  return size, color


def determine_winner(p1, p2):
  if p1.hp <= 0:
    return 2
  if p2.hp <= 0:
    return 1
  return None


ONLINE_PLAYER_STATE_FIELDS = (
    "x", "y", "hp", "stamina", "break_timer", "hit_cooldown_timer",
    "power_timer", "speed_timer", "skill_cooldown", "slots", "deck",
    "sp", "sp_flash_timer", "base_speed", "attack_growth", "vx", "vy",
    "fixed_team", "slot_cooldowns", "basic_power_timer", "heal_timer",
    "giant_timer", "radius", "dash_timer", "dash_direction", "basic_uses", "shields",
    "haste_mag_timer", "haste_rift", "haste_slash", "haste_warp_trail",
    "max_hp", "corrosion_flash", "booom_stacks", "booom_flinch_timer")

__all__ = [
    name for name, value in globals().items()
    if name.isupper() or name in {
        "Ball", "Player", "set_match_geometry", "haste_slash_size",
        "haste_slash_effect_factor", "haste_steer_velocity", "haste_slash_steer_strength",
        "haste_reflect_velocity", "haste_slash_contact", "determine_winner",
        "damage_popup_style",
    }
]
