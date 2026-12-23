"""Ball状態とサブステップ進行の調整役。個別処理は専用モジュールへ委譲する。"""
import math
import random

from smash_demo.shared.rules.ball import (
    AURA_SLOW_DURATION,
    AURA_SLOW_MARGIN,
    BALL_BASE_SPEED,
    BALL_BASE_DAMAGE,
    GAME_LEVEL_PROGRESS_INTERVAL,
    BALL_RADIUS,
    PROGRESS_MULTIPLIER,
    RAW_SPEED_PER_HIT,
    RAW_SPEED_PER_SECOND,
)
from smash_demo.shared.rules.geometry import DEFAULT_GEOMETRY, MatchGeometry
from smash_demo.shared.rules.player import BASE_MAG
from smash_demo.shared.rules.skills import BOOOM_CONTACT_EXPLOSION_DELAY
from smash_demo.shared.simulation.rub_speed import RubSpeed
from smash_demo.shared.simulation.ball_tick import prepare_ball_tick
from smash_demo.shared.simulation.ball_motion import (
    apply_ball_spin,
    calculate_ball_substeps,
    normalize_ball_speed,
)
from smash_demo.shared.simulation.abilities import detonate_booom
from smash_demo.shared.simulation.ball_boundaries import (
    resolve_horizontal_boundary,
    resolve_vertical_boundary,
)
from smash_demo.shared.simulation.collision import collide_player
from smash_demo.shared.simulation.damage import apply_castle_damage
from smash_demo.shared.simulation.abilities.haste import (
    advance_haste_slashes,
    apply_haste_slash,
    clear_haste_boost,
    haste_slash_contact,
    haste_slash_effect_factor,
    haste_slash_launch_velocity,
    haste_slash_size,
    haste_strength,
)
from smash_demo.shared.simulation.zone_corrosion import advance_zone_corrosion
from smash_demo.shared.simulation.abilities.poisoner import emit_poison_gas, advance_poison_ball, apply_poison_damage
from smash_demo.shared.simulation.ball_timers import (
    advance_castle_damage_cooldowns,
    advance_damage_popups,
)
from smash_demo.shared.simulation.ball_smash import (
    activate_smash,
    clear_smash,
    is_smashed,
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
    self.aura_slow = {}
    self.aura_rearm = {}
    self.in_aura = {1: False, 2: False}
    self.rubbing = {1: 0.0, 2: 0.0}
    self.castle_damage_cooldowns = {1: 0.0, 2: 0.0}
    self.curve_rate = 0.0
    self.spin_elapsed = 0.0
    self.spin_distance = 0.0
    self.damage_popups = []
    self.zone_hold_time = [0.0, 0.0]
    self.booom_owner = None
    self.booom_side = None
    self.booom_stacks = 0
    self.booom_basic_events = []
    self.booom_blast = None
    self.booom_remote_requested = False
    self.booom_contact_delay = None
    self.poison_clouds = []
    self.poison_emit_at = {}
    self.poison_pending = {1:{},2:{}}
    self.poison_until = [0,0]
    self.reset()

  @property
  def progress(self):
    return max(0.0, (
        self.elapsed * RAW_SPEED_PER_SECOND
        + self.speed_hit_credit * RAW_SPEED_PER_HIT
    ) * (self.level_growth * PROGRESS_MULTIPLIER))

  @property
  def game_level(self):
    # Avoid losing a level to round-off at an exact progress boundary.
    return int((self.progress + 1e-9) / GAME_LEVEL_PROGRESS_INTERVAL)

  @property
  def normal_speed(self):
    return (BALL_BASE_SPEED + self.progress) * self.scale

  @property
  def base_damage(self):
    return BALL_BASE_DAMAGE + self.game_level

  @property
  def flight_speed(self):
    return self.normal_speed * self.rub_speed.multiplier

  def reset(self):
    self.rub_speed = RubSpeed()
    self.aura_slow.clear()
    self.aura_rearm.clear()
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
    return is_smashed(self)

  def activate_smash(self, owner_pid, mag=BASE_MAG):
    return activate_smash(self, owner_pid, mag)

  def clear_smash(self):
    return clear_smash(self)

  def haste_strength(self):
    return haste_strength(self)

  def apply_haste_slash(self, strength, owner_pid):
    return apply_haste_slash(self, strength, owner_pid)

  def clear_haste_boost(self):
    return clear_haste_boost(self)

  def advance_damage_popups(self, dt):
    advance_damage_popups(self, dt)

  def advance_zone_corrosion(self, dt, p1, p2):
    advance_zone_corrosion(self, dt, p1, p2)

  def _apply_spin(self, step_dt: float) -> None:
    apply_ball_spin(self, step_dt)

  def _step_haste_slashes(self, players, step_dt: float) -> bool:
    return advance_haste_slashes(
        self,
        players,
        step_dt,
        launch_velocity=haste_slash_launch_velocity,
    )

  def _collide_player(self, p, players, step: int, steps: int, dt: float, step_dt: float):
    origin = collide_player(self, p, players, step, dt, step_dt)
    # One pulse per entry. Even an ineligible entry must exit to rearm.
    pid = p.pid
    if self.in_aura[pid]:
      if pid not in self.aura_slow:
        ready = self.elapsed >= self.aura_rearm.get(pid, 0) and not self.is_smashed
        self.aura_slow[pid] = 0.0 if ready else AURA_SLOW_DURATION
      else:
        self.aura_slow[pid] += step_dt
    elif pid in self.aura_slow:
      del self.aura_slow[pid]
      self.aura_rearm[pid] = self.elapsed + AURA_SLOW_DURATION
    return origin

  def _aura_factor(self, players):
    if not self.aura_slow or self.is_smashed or self.haste_strength():
      return 1.0
    slow = 0.0
    for player in players:
      age = self.aura_slow.get(player.pid, AURA_SLOW_DURATION)
      if age < AURA_SLOW_DURATION:
        u = age / AURA_SLOW_DURATION
        margin = self.normal_speed - player.base_speed + AURA_SLOW_MARGIN * self.scale
        slow = max(slow, (1 - u*u*(3 - 2*u)) * max(0.0, margin))
    return 1.0 - slow / self.normal_speed if slow else 1.0

  def update(self, dt, p1, p2, extra_players=()):
    self.advance_damage_popups(dt)
    players = (p1, p2, *extra_players)
    from smash_demo.shared.simulation.abilities.grim_reaper import advance_grim_effects
    remote_origin = (self.x,self.y) if self.booom_remote_requested else None
    before = self.elapsed
    emitters = tuple(p for p in players if p.poison_main_timer>0)
    normal_speed = prepare_ball_tick(self, dt, players)
    advance_grim_effects(self, players, dt)

    self.rub_speed.advance(dt)
    flight_speed = normal_speed * self.rub_speed.multiplier
    target_speed = normalize_ball_speed(self, flight_speed)
    steps, step_dt = calculate_ball_substeps(
        self, players, dt, flight_speed, target_speed
    )
    for step in range(steps):
      pending_contact_blast = self.booom_contact_delay is not None
      advance_castle_damage_cooldowns(self, step_dt)
      self._apply_spin(step_dt)
      # Affect travel only. Preserve incident velocity for collision response.
      factor = self._aura_factor(players)
      if factor != 1.0:
        self.vx *= factor
        self.vy *= factor
      self.x += self.vx * step_dt
      self.y += self.vy * step_dt
      if factor != 1.0:
        self.vx /= factor
        self.vy /= factor
      adjust_haste_speed = self._step_haste_slashes(players, step_dt)
      if adjust_haste_speed and math.hypot(self.vx, self.vy):
        normalize_ball_speed(self, self.flight_speed)

      resolve_vertical_boundary(self)

      blast_origin = None
      for p in players:
        origin = self._collide_player(p, players, step, steps, dt, step_dt)
        if blast_origin is None and origin is not None:
          blast_origin = origin

      castle_origin = resolve_horizontal_boundary(
          self, players, p1, p2, defer_booom=True
      )
      if self.booom_owner is not None:
        if pending_contact_blast:
          self.booom_contact_delay -= step_dt
          if self.booom_contact_delay <= 1e-9:
            self.detonate_booom(players)
        elif blast_origin is not None:
          self.booom_contact_delay = BOOOM_CONTACT_EXPLOSION_DELAY
          self.booom_remote_requested = False
        elif castle_origin is not None:
          self.detonate_booom(players, origin=castle_origin)

      if emitters:
        emit_poison_gas(self,emitters,before+(step+1)*step_dt)
      self.advance_zone_corrosion(step_dt, p1, p2)

    # A same-tick physical return/castle contact takes priority over a
    # queued remote explosion. Keep the button-press origin for a free shot.
    if self.booom_remote_requested and self.booom_contact_delay is None:
      self.booom_remote_requested = False
      self.detonate_booom(players, origin=remote_origin)
    if self.poison_clouds or self.poison_pending[1] or self.poison_pending[2]:
      advance_poison_ball(self,players,before)

  def apply_poison_damage(self,target,attacker,amount):
    apply_poison_damage(self,target,attacker,amount)

  def detonate_booom(self, players, origin=None):
    detonate_booom(self, players, origin=origin)

  def _damage_castle(self, target_player, attacker):
    apply_castle_damage(self, target_player, attacker)

