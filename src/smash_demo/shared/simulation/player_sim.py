"""Player状態、タイマー、入力意図、スキル、スタミナ/Break処理。"""
import random

from smash_demo.shared.rules.player import (
    MAX_HP,
    PLAYER_BASE_SPEED,
    PLAYER_CORE_RADIUS,
    PLAYER_RADIUS,
)
from smash_demo.shared.rules.skills import (
    BASIC_SKILL_USES,
    DRINKER_MAX_BOTTLES, POISON_ST_BONUS, POISON_HP_BONUS,
)

from smash_demo.shared.rules.geometry import DEFAULT_GEOMETRY, MatchGeometry
from smash_demo.shared.simulation.cpu_ai import (
    conserve_stamina,
    compute_cpu_move,
    compute_doubles_cpu_move,
    formation_score,
    update_cpu_skills,
    update_doubles_cpu_skills,
    update_doubles_formation,
)
from smash_demo.shared.simulation.skills import draw_card, execute_skill
from smash_demo.shared.simulation.player_movement import apply_player_movement
from smash_demo.shared.simulation.player_timers import advance_player_timers
from smash_demo.shared.simulation.player_stamina import (
    advance_stamina,
    calculate_stamina_cost,
    consume_stamina,
    register_ball_hit,
)
from smash_demo.shared.simulation import player_health
from smash_demo.shared.simulation import player_stats
from smash_demo.shared.simulation.player_control import resolve_move_input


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
    self.base_speed = player_stats.base_stats(self).speed * scale
    self.initial_max_hp = player_stats.base_stats(self).max_hp
    if health_limit is None:
      self.health_limit[0] = self.initial_max_hp
    self.slot_cooldowns = [0.0, 0.0, 0.0]
    self.basic_uses = [BASIC_SKILL_USES, BASIC_SKILL_USES]
    self.move_input = (0.0, 0.0)
    self.dash_timer = 0.0
    self.dash_direction = (0.0, 0.0)
    self.basic_power_timer = 0.0
    self.haste_mag_timer = 0.0
    self.haste_rift = None
    self.haste_slash = None
    self.haste_smash_sealed = False
    self.haste_warp_trail = None
    self.miko_next = random.randrange(3) if self.fixed_team and self.fixed_team[2] == 'Shrine Maiden' else 0
    self.miko_last_sub = None
    self.miko_timers = [0.0, 0.0, 0.0]
    self.grim_active = False
    self.grim_main_timer = 0.0
    self.grim_smashes_remaining = 0
    self.grim_hp_bonus = 0.0
    self.blood_points = 0.0
    self.grim_sub_blood_uses = {}
    self.grim_sub_timer = 0.0
    self.poison_main_timer = 0.0
    self.poison_passive_cd = 0.0
    self.poison_sub_timer = 0.0
    self.match_ball = None
    self.heal_timer = 0.0
    self.giant_timer = 0.0
    self.booom_stacks = 1 if self.fixed_team and self.fixed_team[2] == "Booom" else 0
    self.booom_charge = 0.0
    self.booom_debuff_timer = 0.0
    self.booom_forced_delay = 0.0
    self.booom_flinch_timer = 0.0
    self.booom_knockback_x = 0.0
    self.booom_knockback_y = 0.0
    self.alcohol = 0.0
    self.drinker_bottles = DRINKER_MAX_BOTTLES if self.fixed_team and self.fixed_team[2] == "Drinker" else 0
    self.drinker_charge = 0.0
    self.drinker_phase = 0.0

    if health is None:
      self.hp = self.initial_max_hp
    self.stamina = self.max_stamina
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
  def max_stamina(self):
    return (player_stats.base_stats(self).max_stamina + player_stats.blood_stamina_bonus(self)
            + (POISON_ST_BONUS if self.poison_main_timer > 0 else 0))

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
    self.health_limit[0] = max(0.0, min(self.max_hp_ceiling, value))

  @property
  def max_hp_ceiling(self):
    bonus = self.grim_hp_bonus + (POISON_HP_BONUS if self.poison_main_timer > 0 else 0)
    if self.teammate is not None:
      bonus += self.teammate.grim_hp_bonus
      if self.teammate.poison_main_timer > 0:
        bonus += POISON_HP_BONUS
    return self.initial_max_hp + bonus

  def apply_corrosion(self, amount, flash=False):
    return player_health.apply_corrosion(self, amount, flash)

  @property
  def shield_amount(self):
    return player_health.shield_amount(self)

  def update_shields(self, dt):
    return player_health.update_shields(self, dt)

  def absorb_damage(self, damage):
    return player_health.absorb_damage(self, damage)

  def restore_hp(self, amount):
    return player_health.restore_hp(self, amount)

  def add_shield(self, amount, duration):
    return player_health.add_shield(self, amount, duration)

  @property
  def is_broken(self):
    return self.break_timer > 0

  @property
  def current_atk(self):
    return player_stats.current_atk(self)

  @property
  def current_def(self):
    return player_stats.current_def(self)

  @property
  def upr(self):
    return player_stats.current_upr(self)

  @property
  def current_mag(self):
    return player_stats.current_mag(self)

  @property
  def current_speed(self):
    return player_stats.current_speed(self)

  def has_basic_uses(self, slot_idx):
    return self.slots[slot_idx] == "Speed" or self.basic_uses[slot_idx] > 0

  def basic_uses_label(self, slot_idx):
    return "∞" if self.slots[slot_idx] == "Speed" else str(self.basic_uses[slot_idx])

  def update(self, dt, keys, ball, stick=(0.0, 0.0), move_override=None, *, allow_cpu_skills=True):
    old_x, old_y = self.x, self.y
    forced_delay, flinch = advance_player_timers(self, dt)

    if self.is_cpu:
      if self.doubles:
        self._update_doubles_formation(dt, ball)
      if allow_cpu_skills:
        self._cpu_update_skills(dt, ball)

    advance_stamina(self, dt, forced_delay, getattr(ball, "progress", 0.0))

    dx, dy = resolve_move_input(self, dt, keys, ball, stick, move_override)

    self.move_input = (dx, dy)
    apply_player_movement(
        self, dt, dx, dy, move_override, flinch, (old_x, old_y)
    )

  def _cpu_get_move(self, ball):
    return compute_cpu_move(self, ball)

  def _cpu_conserve_stamina(self, ball, dx, dy):
    return conserve_stamina(self, ball, dx, dy)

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
    return register_ball_hit(self, extra_stamina_cost)

  def stamina_cost(self, amount):
    return calculate_stamina_cost(self, amount)

  def consume_stamina(self, amount, ball_contact=False):
    return consume_stamina(self, amount, ball_contact)

  def draw_card(self):
    return draw_card(self)

  def use_skill(self, slot_idx, ball):
    execute_skill(self, slot_idx, ball)
