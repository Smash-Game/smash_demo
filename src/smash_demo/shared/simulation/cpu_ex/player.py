"""V11 CPU for local fixed-team singles. Each match owns its history."""

import random
from math import exp, hypot
from collections import defaultdict

from ..player_sim import Player
from smash_demo.shared.rules.player import MAX_SP, STAMINA_COST_ON_HIT
from . import adaptation, burst, feint, timing
from .counter import counter
from .difficulty import PROFILES as DIFFICULTIES, basic_plan, chase_goal, wants_smash
from .corrosion import escape_smash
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
  uses_ex_control = True

  def __init__(self, *args, enemy: Player, seed: int | None = None, level: int = 5, **kwargs):
    super().__init__(*args, **kwargs)
    self.enemy = enemy
    self.cpu_level = level
    self.difficulty = DIFFICULTIES.get(level)
    self.allow_spin = level == 5
    self.beginner_flight = None
    self.beginner_y_error = self.beginner_x_error = 0.0
    self.beginner_smash_until = -1
    self.beginner_outgoing_goal = self.beginner_incoming_x = None
    self.beginner_swing_goal = None
    self.beginner_chase_active = False
    self.beginner_motion = None
    self.beginner_track_goal = None
    self.beginner_track_until = -1
    self.front = False
    self.push = True
    self.action = self.aim = None
    self.confirm = self.frame = 0
    self.queue = {}
    self.target = (self.x, self.y)
    self.planned_goal = None
    self.goal_context = None
    self.turn_intent = [0, 0]
    self.pending_turn = [0, 0]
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
    self.perception = Perception(1 / self.difficulty.hz if self.difficulty else None)
    self.habits = Habits()
    self.last_input = -1
    self.motor = self.difficulty.motor if self.difficulty else 8
    self.choice = self.difficulty.choice if self.difficulty else 12
    self.last_skill = -999
    self.open_until = -1
    adaptation.setup(self)
    feint.setup(self)

  def _cpu_get_move(self, ball):
    if (self.frame <= self.burst_until and
        (self.observation.vx*(3-2*self.side) < 0
         or (self.burst_kind == "spin" and self.observation.last_touch_pid == self.pid
             and hypot(self.observation.x-self.x,self.observation.y-self.y)
                 < self.radius+self.observation.radius+36*self.scale))):
      return self.burst_target[0]-self.x, self.burst_target[1]-self.y
    if self.difficulty and self.beginner_chase_active:
      goal = chase_goal(self,self.observation,self.difficulty)
      if goal is None:
        self.beginner_track_goal = None
      elif self.beginner_track_goal is None or self.frame >= self.beginner_track_until:
        self.beginner_track_goal = goal
        self.beginner_track_until = self.frame+self.difficulty.decision
      self.target = self.beginner_track_goal or (self.x,self.y)
    dx,dy = self.target[0]-self.x,self.target[1]-self.y
    if not self.recovery_route and hypot(dx,dy) < 3*self.scale:
      return 0.0,0.0
    return dx,dy

  def _steady_goal(self,b,dx,dy,urgent=False):
    """Suppress indecisive ordinary reversals, not a new urgent command."""
    pos = (self.x,self.y)
    goal = (self.x+dx,self.y+dy)
    context = (b.hit_count,b.smash_owner,b.last_touch_pid,(b.vx>0)-(b.vx<0))
    if urgent or self.planned_goal is None or context != self.goal_context:
      self.planned_goal = goal
      self.goal_context = context
      self.turn_intent = [(g>x)-(g<x) for g,x in zip(goal,pos)]
      self.pending_turn = [0,0]
      return goal
    result = list(goal)
    for i,(g,x,old) in enumerate(zip(goal,pos,self.planned_goal)):
      if abs(g-old) <= 5*self.scale:
        result[i] = old
        self.pending_turn[i] = 0
        continue
      direction = (g-x>3*self.scale)-(g-x<-3*self.scale)
      if direction and self.turn_intent[i] and direction != self.turn_intent[i]:
        # Require another consistent decision for a reversal during the
        # same flight. Keep walking to the old target, never pause to think.
        if self.pending_turn[i] != direction:
          self.pending_turn[i] = direction
          result[i] = old
          continue
      self.pending_turn[i] = 0
      if direction:
        self.turn_intent[i] = direction
    self.planned_goal = tuple(result)
    return self.planned_goal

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
    if self.difficulty:
      self._think_basic(ball, b, e, f)
      return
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
    if recovery is not None:
      # Ordinary attack position searches would be thrown away by recovery.
      # Keep skill timing, but do not spend time on conflicting movement.
      self.return_goal = self.return_state = self.trick = None
      if sign*b.vx > 0:
        rally(self,e,b,dx,dy)
      dx,dy = recovery
    else:
      dx,dy = rally(self,e,b,dx,dy)
      dx,dy = adaptation.adjust(self,e,b,dx,dy)
      dx,dy = feint.decide(self,e,b,dx,dy)
    if f <= self.finish_until and b.last_touch_pid == self.pid and sign*b.vx > 0:
      if spin_ready(self,b) and 3 not in self.requests and timing.smash_lane(self,e,b):
        self.requests.append(3)
    urgent = (recovery is not None or bool(self.action) or b.is_smashed
              or self.dash_timer > 0 or self.is_broken or bool(self.trick))
    target = self._steady_goal(b,dx,dy,urgent)
    turn = self.perception.movement_delay(f,target[1]-self.y)
    self.queue.setdefault(f + self.motor + turn, []).append(
      (f,target,[],None,None,None)
    )
    if self.requests:
      # Preserve attach vs remote intent and discard stale requests after a return.
      bomb = (b.booom_owner, b.hit_count) if self.slots[2] == "Booom" and 2 in self.requests else None
      self.queue.setdefault(f + self.choice, []).append(
        (f, None, self.requests, self.aim, intent, bomb)
      )
    self.requests = None
    self._execute_queue(ball, b, e, f, sign)

  def _think_basic(self, ball, b, e, f):
    profile = self.difficulty
    sign = 1 if self.side == 1 else -1
    if f % profile.decision == 0:
      self.action = self.aim = None
      self.lag = self.motor
      dx, dy = basic_plan(self, e, b, profile)
      # Share the stable EX detour, but not its offensive sweep or reads.
      # Beginners react to a missed ball instead of predicting the miss
      # well in advance. Lv3 can start turning just as it reaches them.
      gap = (b.x-self.x)*sign
      recovery = (recover(self, b) if self.recovery_route or gap < 0
                  or (self.cpu_level == 3 and gap <= self.radius+b.radius)
                  else None)
      chase = None
      if recovery is not None:
        self.beginner_swing_goal = None
        dx, dy = recovery
        self.burst_until = f-1
        if self.cpu_level == 3:
          aim = blink_direction(self, e, b, self.choice/60, recovery)
          if aim is not None:
            self.action, self.aim = "recover", aim
      else:
        was_chasing = self.beginner_swing_goal is not None
        chase = chase_goal(self,b,profile)
        self.beginner_swing_goal = chase
        if chase is not None:
          dx,dy = chase[0]-self.x,chase[1]-self.y
        elif was_chasing and sign*b.vx > 0:
          # Watching the return starts from where the run actually ended,
          # not the pre-contact anchor.
          self.beginner_outgoing_goal = (self.x,self.y)
          dx,dy = 0.,0.
        if self.cpu_level >= 2 and self.slots[2] == "Speed" and sign*b.vx < 0 and b.is_smashed:
          self.action = "save"
      target = self._steady_goal(b, dx, dy, recovery is not None or chase is not None)
      turn = self.perception.movement_delay(f, target[1]-self.y)
      motor = profile.chase_motor if chase is not None else self.motor
      self.queue.setdefault(f+motor+turn, []).append(
        (f,target,[],None,"beginner_chase" if chase is not None else None,None))

    # Lv1-2 spend freely. Lv3 recognizes a plainly blocked shot, but
    # does not run the full EX tactical search.
    queued_smash = (f % profile.decision == 0 and f > self.beginner_smash_until
                    and self.sp >= MAX_SP and sign*b.vx > 0 and not b.is_smashed
                    and not self.is_broken and self.booom_flinch_timer <= 0
                    and wants_smash(self,e,b))
    if queued_smash:
      self.beginner_smash_until = f+self.choice
      self.queue.setdefault(self.beginner_smash_until, []).append(
          (f,None,[3],None,None,None))
    if f % profile.skill_interval == 0 and not queued_smash:
      self.requests = []
      timing.decide(self, e, b, consider_smash=False)
      # One input per decision, without skill combos or offensive blink.
      requests = [i for i in self.requests if i != 3 and
                  not (i < 2 and self.slots[i] == "Speed" and self.cpu_level < 3)]
      if requests:
        i = requests[0]
        bomb = (b.booom_owner, b.hit_count) if i == 2 and self.slots[2] == "Booom" else None
        self.queue.setdefault(f+self.choice, []).append(
          (f,None,[i],self.aim,self.action,bomb))
      self.requests = None
    self._execute_queue(ball, b, e, f, sign)

  def steer_beginner_input(self, dx, dy, dt):
    """Steer toward the visible ball, with sluggish braking/reversal."""
    if not self.difficulty or (not self.beginner_chase_active and self.beginner_motion is None):
      return dx,dy
    length = max(1,hypot(dx,dy))
    dx,dy = dx/length,dy/length
    vx,vy = self.beginner_motion or (0.,0.)
    speed,desired = hypot(vx,vy),hypot(dx,dy)
    # Starting movement is responsive. A running beginner has trouble
    # releasing a key or reversing in time; don't teleport the aim.
    braking = desired < speed-.08 or vx*dx+vy*dy < .65*speed*desired
    tau = self.difficulty.follow_ticks/60*(.70 if braking else .45)
    alpha = 1-exp(-dt/tau)
    vx,vy = vx+alpha*(dx-vx),vy+alpha*(dy-vy)
    if not self.beginner_chase_active and hypot(dx-vx,dy-vy)<.035:
      self.beginner_motion = None
      return dx,dy
    self.beginner_motion = vx,vy
    return vx,vy

  def limit_contact_input(self, dx, dy):
    """Allow natural spin, but avoid fast lateral rubbing at beginner levels."""
    if not self.difficulty or not hasattr(self, "observation"):
      return dx, dy
    b = self.observation
    rx, ry = b.x-self.x, b.y-self.y
    distance = hypot(rx, ry)
    if not 0 < distance <= self.radius+b.radius+8*self.scale:
      return dx, dy
    length = max(1, hypot(dx, dy))
    dx, dy = dx/length, dy/length
    nx, ny = rx/distance, ry/distance
    radial = dx*nx+dy*ny
    tangent = -dx*ny+dy*nx
    limit = self.difficulty.contact_tangent
    tangent = max(-limit, min(limit, tangent))
    return radial*nx-tangent*ny, radial*ny+tangent*nx

  def _execute_queue(self, ball, b, e, f, sign):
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
          if self.difficulty:
            active = action == "beginner_chase"
            if active != self.beginner_chase_active:
              self.beginner_track_goal = None
            self.beginner_chase_active = active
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
        if i < 2 and self.slots[i] == "Shrine Maiden":
          smash = 3 in req and timing.smash_lane(self,e,b)
          if not timing.miko_priority(self,e,b,0,smash):
            continue
        if i == 2 and self.slots[2] == "Speed":
          destination = burst.target(self, e, b, action)
          if destination is None:
            continue
          tx, ty, eta = destination
          self.burst_target = tx, ty
          self.burst_kind = action
          self.burst_until = f + max(2, round(eta*60)) + (3 if action == "spin" else 0)
          if action == "spin":
            self.finish_until = self.burst_until + 18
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
              self._drink(ball, b, f, min(count, 1) if self.difficulty else count, sign * b.vx > 0)
          continue
        if i == 2 and bomb is not None:
          if bomb != (b.booom_owner, b.hit_count) or not timing.bomb_window(self, e, b, 0):
            continue
        if i == 3:
          if self.difficulty:
            if sign*b.vx <= 0 or not wants_smash(self,e,b):
              continue
          elif not (timing.smash_lane(self,e,b) or escape_smash(self,b,0)):
            continue
        setattr(self, "pressed" + str(i), f)
        old = self.move_input
        if i < 3 and self.slots[i] == "Speed" and skill_aim:
          self.move_input = skill_aim
        before = tuple(self.slot_cooldowns)
        rain = i < 2 and self.slots[i] == "Rainbless"
        if rain:
          uses = self.basic_uses[i]
          pairing = not self.difficulty and uses >= 2 and timing.two_cast_window(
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
