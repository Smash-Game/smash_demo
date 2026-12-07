"""ボールエンティティ（Ball）のサブステップ物理・スピン・オーラ/コア衝突・ゾーン腐食処理。"""
import math
import random

from smash_demo.shared.rules.ball import (
    ATTACK_GROWTH_AMOUNT,
    ATTACK_GROWTH_INTERVAL,
    AURA_CONTACT_DELAY,
    BALL_BASE_SPEED,
    BALL_DEEP_HIT_BONUS,
    BALL_RADIUS,
    BALL_SPEED_PER_HIT,
    BALL_SPEED_PER_SECOND,
    CURVE_FROM_RUBBING,
    DAMAGE_POPUP_DURATION,
    GIANT_OUTWARD_IMPULSE,
    MAX_BALL_SPEED,
    MIN_SPIN_RATE,
    MIN_SPIN_TURN_RADIUS,
    SPIN_DELAY,
    SPIN_RAMP_DURATION,
    SPIN_STAMINA_COST_PER_RATE,
)
from smash_demo.shared.rules.modes import (
    DOUBLES_STAMINA_MULTIPLIER,
)
from smash_demo.shared.rules.player import (
    AURA_STAMINA_COST_PER_SEC,
    CORROSION_HOLD_SECONDS,
    CORROSION_INITIAL,
    CORROSION_PER_SECOND,
    PLAYER_SPEED_GROWTH_RATIO,
    PLAYER_SPEED_MARGIN,
    SMASH_EXTRA_STAMINA_COST,
    STAMINA_REGEN_DELAY,
)
from smash_demo.shared.rules.skills import (
    BOOOM_BASIC_DURATION,
    BOOOM_BASIC_REGEN_DELAY_MULTIPLIER,
    BOOOM_BLAST_DURATION,
    BOOOM_BLAST_RADIUS_PER_STACK,
    BOOOM_CASTLE_ATK_RATIO_PER_STACK,
    BOOOM_FLINCH_DURATION,
    BOOOM_MAX_KNOCKBACK,
    BOOOM_MAX_STACKS,
    BOOOM_MAX_STACK_BLAST_MULTIPLIER,
    BOOOM_STACK_EFFECT_RATIO,
    BOOOM_STAMINA_DAMAGE_PER_STACK,
    HASTE_BOOST_DISTANCE,
    HASTE_SLASH_SPEED,
    HASTE_SPEED_BONUS,
    POWER_EXTRA_STAMINA_DMG,
)

from smash_demo.shared.rules.geometry import DEFAULT_GEOMETRY, MatchGeometry
from smash_demo.shared.simulation.damage import apply_castle_damage
from smash_demo.shared.simulation.haste import (
    haste_reflect_velocity,
    haste_slash_contact,
    haste_slash_effect_factor,
    haste_slash_size,
    haste_slash_steer_strength,
    haste_steer_velocity,
)


class Ball:
  def __init__(
      self,
      img,
      smash_img=None,
      scale=1.0,
      level_growth=1.0,
      geometry: MatchGeometry = DEFAULT_GEOMETRY,
  ):
    self.img = img
    self.smash_img = smash_img
    self.scale = scale
    self.level_growth = level_growth
    self.geometry = geometry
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
    self.booom_owner = None
    self.booom_side = None
    self.booom_stacks = 0
    self.booom_basic_events = []
    self.booom_blast = None
    self.booom_remote_requested = False
    self.reset()

  @property
  def normal_speed(self):
    growth = (
        self.elapsed * BALL_SPEED_PER_SECOND
        + self.speed_hit_credit * BALL_SPEED_PER_HIT
    ) * self.level_growth
    return min(MAX_BALL_SPEED, BALL_BASE_SPEED + growth) * self.scale

  def reset(self):
    self.x = float(self.geometry.center_x)
    self.y = float(self.geometry.center_y_int)
    angle = random.choice(
        [random.uniform(-0.5, 0.5), random.uniform(math.pi - 0.5, math.pi + 0.5)]
    )
    self.vx = math.cos(angle) * self.normal_speed
    self.vy = math.sin(angle) * self.normal_speed
    self.smash_owner = None
    self.smash_mag_bonus = 0
    self.last_touch_pid = None
    self.haste_boost = 0.0
    self.haste_distance = 0.0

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
    return self.haste_boost * max(
        0.0, 1.0 - self.haste_distance / (HASTE_BOOST_DISTANCE * self.scale)
    )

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
        popup for popup in self.damage_popups if popup[3] < DAMAGE_POPUP_DURATION
    ]

  def advance_zone_corrosion(self, dt, p1, p2):
    geom = self.geometry
    in_zone = (
        geom.field_left <= self.x <= geom.left_move_limit,
        geom.right_move_limit <= self.x <= geom.field_right,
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

  def _apply_spin(self, step_dt: float) -> None:
    if not self.curve_rate:
      return
    start_time = self.spin_elapsed
    self.spin_elapsed += step_dt
    active_dt = max(0.0, self.spin_elapsed - max(start_time, SPIN_DELAY))
    start_strength = min(
        1.0, max(0.0, (start_time - SPIN_DELAY) / SPIN_RAMP_DURATION)
    )
    end_strength = min(
        1.0, max(0.0, (self.spin_elapsed - SPIN_DELAY) / SPIN_RAMP_DURATION)
    )
    max_turn_rate = math.hypot(self.vx, self.vy) / (MIN_SPIN_TURN_RADIUS * self.scale)
    turn_rate = max(-max_turn_rate, min(max_turn_rate, self.curve_rate))
    angle = turn_rate * (start_strength + end_strength) * 0.5 * active_dt
    cosine, sine = math.cos(angle), math.sin(angle)
    self.vx, self.vy = (
        self.vx * cosine - self.vy * sine,
        self.vx * sine + self.vy * cosine,
    )

  def _step_haste_slashes(self, players, step_dt: float) -> bool:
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
      strength = (
          0.0
          if already_hit
          else haste_slash_contact(
              self.x, self.y, self.radius, slash_x, next_x, slash_y, direction, slash_scale
          )
      )
      if strength:
        effect_strength = strength * haste_slash_effect_factor(remaining - active_dt)
        self.apply_haste_slash(effect_strength, player.pid)
        if self.vx * direction <= 0:
          self.vx, self.vy = haste_reflect_velocity(
              self.vx, self.vy, self.y, slash_y, direction, slash_scale
          )
        self.vx, self.vy = haste_steer_velocity(
            self.vx, self.vy, direction, haste_slash_steer_strength(strength)
        )
        self.spin_elapsed = 0.0
        adjust_haste_speed = True
        already_hit = True
      remaining -= active_dt
      player.haste_slash = (
          [next_x, slash_y, remaining, already_hit] if remaining > 0 else None
      )
    return adjust_haste_speed

  def _collide_player(self, p, players, step: int, steps: int, dt: float, step_dt: float) -> None:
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
      return

    if self.booom_owner is not None and p.side != self.booom_side:
      self.detonate_booom(players)

    p.stamina_regen_delay = (
        STAMINA_REGEN_DELAY
        * (DOUBLES_STAMINA_MULTIPLIER if p.doubles else 1.0)
        * (BOOOM_BASIC_REGEN_DELAY_MULTIPLIER if p.booom_debuff_timer > 0 else 1.0)
    )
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
    nx, ny = (dx / dist, dy / dist) if dist else (1.0 if p.side == 1 else -1.0, 0.0)
    if not p.is_broken:
      depth = min(
          1.0, max(0.0, (self.radius + p.radius - dist) / (p.radius - p.core_radius))
      )
      tangent_speed = -p.vx * ny + p.vy * nx
      self.rubbing[p.pid] += (
          tangent_speed / self.scale * depth * CURVE_FROM_RUBBING * step_dt
      )
    pressing = p.vx * nx + p.vy * ny > math.hypot(self.vx, self.vy)
    if not self.aura_locked[p.pid] and not p.is_broken:
      self.aura_timers[p.pid] += step_dt
    ready = (
        not p.is_broken
        and not self.aura_locked[p.pid]
        and (not pressing or self.aura_timers[p.pid] >= AURA_CONTACT_DELAY)
    )
    if not core_contact and not ready:
      return

    extra_cost = (
        POWER_EXTRA_STAMINA_DMG
        if any(opponent.power_timer > 0 for opponent in opponents)
        else 0.0
    )
    smash_player = next(
        (other for other in players if other.pid == self.smash_owner), None
    )
    if self.is_smashed and smash_player is not None and smash_player.side != p.side:
      extra_cost += SMASH_EXTRA_STAMINA_COST
    hit = not self.aura_locked[p.pid] and p.on_ball_hit(extra_cost)
    if hit:
      self.clear_smash()
      self.last_touch_pid = p.pid
      self.hit_count += 1
      penetration = min(
          1.0, max(0.0, (self.radius + p.radius - dist) / (p.radius - p.core_radius))
      )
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
      inward = (self.vx - p.vx) * nx + (self.vy - p.vy) * ny
      if inward < 0:
        self.vx -= 2 * inward * nx
        self.vy -= 2 * inward * ny
      if hit and p.giant_timer > 0:
        self.vx += nx * self.normal_speed * GIANT_OUTWARD_IMPULSE
        self.vy += ny * self.normal_speed * GIANT_OUTWARD_IMPULSE
      self.x = px + nx * (core_dist + 0.01)
      self.y = py + ny * (core_dist + 0.01)

  def update(self, dt, p1, p2, extra_players=()):
    geom = self.geometry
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
      player.attack_growth = (
          int(self.elapsed * self.level_growth / ATTACK_GROWTH_INTERVAL)
          * ATTACK_GROWTH_AMOUNT
      )

    speed = math.hypot(self.vx, self.vy)
    target_speed = (
        normal_speed
        * (2.0 if self.is_smashed else 1.0)
        * (1.0 + HASTE_SPEED_BONUS * self.haste_strength())
    )
    if speed:
      self.vx *= target_speed / speed
      self.vy *= target_speed / speed

    collision_speed = target_speed
    if any(
        p.haste_slash is not None and (len(p.haste_slash) < 4 or not p.haste_slash[3])
        for p in players
    ):
      collision_speed = max(
          collision_speed,
          normal_speed * (2.0 if self.is_smashed else 1.0) * (1.0 + HASTE_SPEED_BONUS),
      )
    relative_speed = collision_speed + max(math.hypot(p.vx, p.vy) for p in players)
    steps = max(1, math.ceil(relative_speed * dt / (self.radius / 2)))
    step_dt = dt / steps
    for step in range(steps):
      for pid in self.castle_damage_cooldowns:
        self.castle_damage_cooldowns[pid] = max(
            0.0, self.castle_damage_cooldowns[pid] - step_dt
        )
      self._apply_spin(step_dt)
      self.x += self.vx * step_dt
      self.y += self.vy * step_dt
      adjust_haste_speed = self._step_haste_slashes(players, step_dt)
      speed = math.hypot(self.vx, self.vy)
      if speed and adjust_haste_speed:
        adjusted = (
            self.normal_speed
            * (2.0 if self.is_smashed else 1.0)
            * (1.0 + HASTE_SPEED_BONUS * self.haste_strength())
        )
        self.vx *= adjusted / speed
        self.vy *= adjusted / speed

      if self.y - self.radius <= geom.field_top:
        self.y = geom.field_top + self.radius
        self.vy = abs(self.vy)
      elif self.y + self.radius >= geom.field_bottom:
        self.y = geom.field_bottom - self.radius
        self.vy = -abs(self.vy)

      for p in players:
        self._collide_player(p, players, step, steps, dt, step_dt)

      if self.x - self.radius <= geom.field_left:
        self.detonate_booom(players)
        self.x = geom.field_left + self.radius
        self.vx = abs(self.vx)
        attacker = next(
            (p for p in players if p.pid == self.last_touch_pid and p.side == 2), p2
        )
        self._damage_castle(target_player=p1, attacker=attacker)
        self.clear_haste_boost()
        self.clear_smash()
        self.curve_rate = 0.0
        self.rubbing = {p.pid: 0.0 for p in players}
      elif self.x + self.radius >= geom.field_right:
        self.detonate_booom(players)
        self.x = geom.field_right - self.radius
        self.vx = -abs(self.vx)
        attacker = next(
            (p for p in players if p.pid == self.last_touch_pid and p.side == 1), p1
        )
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
        player.booom_forced_delay = max(
            player.booom_forced_delay, STAMINA_REGEN_DELAY * 2
        )
        player.booom_flinch_timer = max(player.booom_flinch_timer, BOOOM_FLINCH_DURATION)
        nx, ny = (
            (dx / distance, dy / distance)
            if distance
            else ((1.0 if side == 1 else -1.0), 0.0)
        )
        player.booom_knockback_x += nx * BOOOM_MAX_KNOCKBACK * ratio * self.scale
        player.booom_knockback_y += ny * BOOOM_MAX_KNOCKBACK * ratio * self.scale
    castle_x = self.geometry.field_right if side == 1 else self.geometry.field_left
    target = next((player for player in players if player.side != side), None)
    attacker = next((player for player in players if player.pid == owner), None)
    if target is not None and attacker is not None and abs(castle_x - self.x) <= radius:
      damage = math.ceil(
          attacker.current_atk * BOOOM_CASTLE_ATK_RATIO_PER_STACK * BOOOM_MAX_STACKS * ratio
      )
      damage = target.absorb_damage(damage)
      if damage > 0 and target.hp > 0:
        popup_x = castle_x - 80 if side == 1 else castle_x + 80
        self.damage_popups.append([popup_x, self.y, damage, 0.0])
      target.hp = max(0, target.hp - damage)

  def _damage_castle(self, target_player, attacker):
    apply_castle_damage(self, target_player, attacker)
