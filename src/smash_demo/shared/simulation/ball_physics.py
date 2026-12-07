"""Ball状態とサブステップ進行の調整役。個別処理は専用モジュールへ委譲する。"""
import math
import random

from smash_demo.shared.rules.ball import (
    BALL_BASE_SPEED,
    BALL_RADIUS,
    BALL_SPEED_PER_HIT,
    BALL_SPEED_PER_SECOND,
    DAMAGE_POPUP_DURATION,
    MAX_BALL_SPEED,
)
from smash_demo.shared.rules.skills import (
    HASTE_BOOST_DISTANCE,
)

from smash_demo.shared.rules.geometry import DEFAULT_GEOMETRY, MatchGeometry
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
from smash_demo.shared.simulation.haste import (
    advance_haste_slashes,
    haste_reflect_velocity,
    haste_slash_contact,
    haste_slash_effect_factor,
    haste_slash_size,
    haste_slash_steer_strength,
    haste_steer_velocity,
)
from smash_demo.shared.simulation.zone_corrosion import advance_zone_corrosion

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
    advance_zone_corrosion(self, dt, p1, p2)

  def _apply_spin(self, step_dt: float) -> None:
    apply_ball_spin(self, step_dt)

  def _step_haste_slashes(self, players, step_dt: float) -> bool:
    return advance_haste_slashes(
        self,
        players,
        step_dt,
        reflect_velocity=haste_reflect_velocity,
        steer_velocity=haste_steer_velocity,
    )

  def _collide_player(self, p, players, step: int, steps: int, dt: float, step_dt: float) -> None:
    collide_player(self, p, players, step, dt, step_dt)

  def update(self, dt, p1, p2, extra_players=()):
    self.advance_damage_popups(dt)
    players = (p1, p2, *extra_players)
    normal_speed = prepare_ball_tick(self, dt, players)

    target_speed = normalize_ball_speed(self, normal_speed)
    steps, step_dt = calculate_ball_substeps(
        self, players, dt, normal_speed, target_speed
    )
    for step in range(steps):
      for pid in self.castle_damage_cooldowns:
        self.castle_damage_cooldowns[pid] = max(
            0.0, self.castle_damage_cooldowns[pid] - step_dt
        )
      self._apply_spin(step_dt)
      self.x += self.vx * step_dt
      self.y += self.vy * step_dt
      adjust_haste_speed = self._step_haste_slashes(players, step_dt)
      if adjust_haste_speed and math.hypot(self.vx, self.vy):
        normalize_ball_speed(self, self.normal_speed)

      resolve_vertical_boundary(self)

      for p in players:
        self._collide_player(p, players, step, steps, dt, step_dt)

      resolve_horizontal_boundary(self, players, p1, p2)

      self.advance_zone_corrosion(step_dt, p1, p2)

  def detonate_booom(self, players):
    detonate_booom(self, players)

  def _damage_castle(self, target_player, attacker):
    apply_castle_damage(self, target_player, attacker)
