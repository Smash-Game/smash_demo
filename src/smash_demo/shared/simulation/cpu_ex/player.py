"""V11 CPU for local fixed-team singles. Each match owns its history."""

import random
from collections import defaultdict

from ..player_sim import Player
from smash_demo.shared.rules.player import STAMINA_COST_ON_HIT
from . import adaptation, burst, feint, timing
from .counter import counter
from .finish import DAMAGE_SUBS, damage_score
from .hybrid import hybrid
from .pressure import pressure
from .perception import Perception
from .rally import rally
from .recovery import blink_direction, recover
from .strategy import plan, spin_ready


class Habits:
  def __init__(self):
    self.memory = defaultdict(lambda: [0.0, 0.0, 0.0])
    self.previous = 0
    self.hits = -1
    self.last_smash = False
    self.reads = self.correct = 0

  def keys(self, e):
    zone = int(e.y > 400) - int(e.y < 300)
    return (
      ("global",),
      ("zone", zone),
      ("sequence", self.previous),
      ("context", zone, self.previous),
    )

  def predict(self, e):
    mean = power = weight = 0.0
    for k, w in zip(self.keys(e), (1, 2, 2, 4)):
      n, y, s = self.memory[k]
      if n < 1:
        continue
      factor = w * n / (n + 4)
      mean += factor * y / n
      power += factor * s / n
      weight += factor
    return (mean / (weight + 1), power / (weight + 1))

  def observe(self, p, e, b):
    if b.hit_count != self.hits:
      self.hits = b.hit_count
      if b.last_touch_pid == e.pid and abs(b.vx) > 1:
        direction = max(-1, min(1, b.vy / abs(b.vx)))
        pred, _ = self.predict(e)
        if abs(pred) > 0.12 and abs(direction) > 0.12:
          self.reads += 1
          self.correct += int(pred * direction > 0)
        for k in self.keys(e):
          n, y, s = self.memory[k]
          self.memory[k] = [n * 0.87 + 1, y * 0.87 + direction, s * 0.87]
        self.previous = int(direction > 0.12) - int(direction < -0.12)
    smash = b.smash_owner == e.pid
    if smash and (not self.last_smash):
      for k in self.keys(e):
        row = self.memory[k]
        row[2] = min(row[0], row[2] + 1)
    self.last_smash = smash


class ExPlayer(Player):
  def __init__(self, *args, enemy: Player, seed: int | None = None, **kwargs):
    super().__init__(*args, **kwargs)
    self.enemy = enemy
    self.cpu_level = 5
    self.allow_spin = True
    self.front = False
    self.push = True
    self.action = self.aim = None
    self.confirm = self.frame = 0
    self.queue = {}
    self.target = (self.x, self.y)
    self.recovery_route = None
    self.recovery_early = False
    self.burst_until = self.finish_until = -1
    self.burst_kind = None
    self.last_attack = -500
    self.last_drink_hit = -1
    self.drink_follow = None
    self.tick_credit = 0.0
    self.planner = (
      hybrid if self.slots[2] == "Speed" else counter if "Speed" in self.slots[:2] else plan
    )
    self.rng = random.Random(seed)
    self.perception = Perception()
    self.habits = Habits()
    self.last_input = -1
    self.motor = 8
    self.choice = 12
    self.last_skill = -999
    self.open_until = -1
    adaptation.setup(self)
    feint.setup(self)

  def _cpu_get_move(self, ball):
    if self.frame <= self.burst_until and self.observation.vx*(3-2*self.side) < 0:
      return self.burst_target[0]-self.x, self.burst_target[1]-self.y
    return (self.target[0] - self.x, self.target[1] - self.y)

  def _cpu_update_skills(self, dt, b):
    """Run reaction delays on a 60 Hz clock even when rendering slows."""
    self.observation = self.perception.observe(b, self.enemy, dt)
    self.tick_credit += dt * 60
    while self.tick_credit >= 1 - 1e-09:
      self.tick_credit -= 1
      self._think(1 / 60, b)

  def _think(self, dt, ball):
    b = self.observation
    f = self.frame
    self.frame += 1
    e = self.enemy
    self.habits.observe(self, e, b)
    adaptation.observe(self, e, b)
    feint.observe(self, e, b)
    # Track incoming trajectories one tick slower than simple positioning.
    # Predictive targets can already be queued before the opponent hits.
    sign = 1 if self.side == 1 else -1
    self.motor = 9 if sign * b.vx < 0 else 8
    self.requests = []
    self.lag = self.motor
    dx, dy = self.planner(self, e, b, dt * self.motor)
    if sign * b.vx > 0 and (not self.action) and (not self.is_broken):
      eta = (e.x - b.x) / b.vx
      if 0 < eta < 0.55:
        slope, smash = self.habits.predict(e)
        if abs(slope) > 0.045 or smash > 0.23:
          expected = max(153, min(547, e.y + slope * min(395, abs(e.x - self.x))))
          dy = dy * 0.5 + (expected - self.y) * 0.5
          if e.sp >= 50:
            dx -= sign * min(60, smash * 110)
    dx, dy = pressure(self, e, b, dx, dy)
    if (
      self.action == "spin"
      and "Speed" in self.slots[:2]
      and (f < self.safety)
      and (self.stamina < 36)
    ):
      self.action = self.aim = None
    recovery = recover(self, b)
    if recovery is not None:
      # A detour takes precedence over stale attack/burst targets. Keep
      # the motor delay, but do not issue incompatible attack/skill intents.
      self.action = self.aim = None
      self.burst_until = f-1
      if "Speed" in self.slots[:2] and not self.dash_timer:
        recovery_aim = blink_direction(self,e,b,self.choice/60,recovery)
        if recovery_aim is not None:
          self.action,self.aim = "recover",recovery_aim
    timing.decide(self, e, b)
    # Prepare a possible emergency save early enough for the skill delay.
    # This queues a check, not an unconditional activation.
    intent = self.action
    if (self.slots[2] == "Speed" and not intent and not self.is_broken
        and self.slot_cooldowns[2] <= 0 and sign*b.vx < 0 and (b.x-self.x)*sign > 0):
      home = b.geometry.field_left if sign == 1 else b.geometry.field_right
      eta = (abs(b.x-home)-b.radius)/abs(b.vx)
      if self.choice/60 < eta < self.choice/60 + .48:
        self.requests.append(2)
        intent = "save"
    dx, dy = rally(self, e, b, dx, dy)
    dx, dy = adaptation.adjust(self, e, b, dx, dy)
    dx, dy = feint.decide(self, e, b, dx, dy)
    if recovery is not None:
      dx, dy = recovery
    if f <= self.finish_until and b.last_touch_pid == self.pid and sign*b.vx > 0:
      if spin_ready(self,b) and 3 not in self.requests and timing.smash_lane(self,e,b):
        self.requests.append(3)
    turn = self.perception.movement_delay(f, dy)
    self.queue.setdefault(f + self.motor + turn, []).append(
      (f, (self.x + dx, self.y + dy), [], None, None, None)
    )
    if self.requests:
      # Preserve attach vs remote intent and discard stale requests after a return.
      bomb = (b.booom_owner, b.hit_count) if self.slots[2] == "Booom" and 2 in self.requests else None
      self.queue.setdefault(f + self.choice, []).append(
        (f, None, self.requests, self.aim, intent, bomb)
      )
    self.requests = None
    if self.drink_follow and f >= self.drink_follow[0]:
      _, remaining, attack = self.drink_follow
      self.drink_follow = None
      if (b.hit_count == self.last_drink_hit and attack == (sign * b.vx > 0)
          and timing.drink_window(self, e, b, 0, False, follow=True)):
        count = min(remaining, timing.drink_count(self, e, b, False))
        if count:
          self._drink(ball, b, f, count, attack)
    for when, target, req, aim, action, bomb in self.queue.pop(f, []):
      if target is not None:
        if when > self.last_input:
          self.target, self.last_input = (target, when)
        continue
      if when <= self.last_skill:
        continue
      for i in req:
        if f - getattr(self, "pressed" + str(i), -999) < 12:
          continue
        if i < 2 and self.slots[i] in DAMAGE_SUBS:
          smash = (3 in req and f - getattr(self, "pressed3", -999) >= 12
                   and timing.smash_lane(self, e, b))
          detonate = (bomb == (b.booom_owner, b.hit_count) and timing.bomb_window(self, e, b, 0)
                      and f - getattr(self, "pressed2", -999) >= 12)
          if not damage_score(self, e, b, self.slots[i], 0, smash, detonate):
            continue
        if i == 2 and self.slots[2] == "Speed":
          destination = burst.target(self, e, b, action)
          if destination is None:
            continue
          tx, ty, eta = destination
          self.burst_target = tx, ty
          self.burst_kind = action
          self.burst_until = f + max(2, round(eta*60))
          if action == "spin":
            self.finish_until = self.burst_until + 10
        # Re-evaluate a queued defensive blink if the ball has passed us.
        # Never use the stale interception aim to chase a ball into our castle.
        skill_aim = aim
        if i < 2 and self.slots[i] == "Speed":
          if action == "recover" or (action == "save" and (self.recovery_route or (b.x-self.x)*sign < 0)):
            skill_aim = blink_direction(self, e, b)
            if skill_aim is None:
              continue
        if i < 3 and self.slots[i] == "Speed" and action == "spin":
          if self.recovery_route or not spin_ready(self, b) or sign * b.vx >= 0 or e.is_broken:
            continue
          if i < 2 and self.stamina <= self.stamina_cost(10) + STAMINA_COST_ON_HIT:
            continue
        if i == 2 and self.slots[2] == "Haste" and self.haste_rift is not None:
          if not timing.slash(self, e, b, 0):
            continue
        drinking = i == 2 and self.slots[2] == "Drinker"
        if drinking:
          smash = 3 in req and timing.smash_lane(self, e, b)
          if timing.drink_window(self, e, b, 0, smash):
            count = timing.drink_count(self, e, b, smash)
            if count:
              self._drink(ball, b, f, count, sign * b.vx > 0)
          continue
        if i == 2 and bomb is not None:
          if bomb != (b.booom_owner, b.hit_count) or not timing.bomb_window(self, e, b, 0):
            continue
        if i == 3 and not timing.smash_lane(self, e, b):
          continue
        setattr(self, "pressed" + str(i), f)
        old = self.move_input
        if i < 3 and self.slots[i] == "Speed" and skill_aim:
          self.move_input = skill_aim
        before = tuple(self.slot_cooldowns)
        rain = i < 2 and self.slots[i] == "Rainbless"
        if rain:
          uses = self.basic_uses[i]
          pairing = uses >= 2 and timing.two_cast_window(
              self.hp, self.max_hp, max(timing.threats(self, e, b, timing.FIXED_COOLDOWNS[i])))
        self.use_skill(i, ball)
        if rain and self.basic_uses[i] < uses:
          self.rain_follow = pairing
        self.move_input = old
        if (
          i < 3
          and self.slots[i] == "Speed"
          and (self.slot_cooldowns[i] > before[i])
          and (action == "spin")
        ):
          self.last_attack = f
      self.last_skill = when

  def _drink(self, ball, b, frame, count, attack):
    before = self.drinker_bottles
    self.use_skill(2, ball)
    if self.drinker_bottles < before:
      self.pressed2 = frame
      self.last_drink_hit = b.hit_count
      if count > 1:
        self.drink_follow = (frame + timing.DRINK_INTERVAL, count - 1, attack)
