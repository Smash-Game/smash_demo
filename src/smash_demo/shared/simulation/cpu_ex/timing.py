"""Fixed singles only. Run inside the normal Player.update skill hook."""
from ...rules.modes import BASIC_HEAL_AMOUNT

from math import ceil, hypot
from smash_demo.shared.rules.ball import BALL_BASE_DAMAGE
from copy import copy
from .strategy import path, PROFILES
from .corrosion import escape_smash
from .rain_guard import plan, threats, two_cast_window
from .finish import DAMAGE_SUBS, blast_radius, damage_score
from smash_demo.shared.rules.player import STAMINA_COST_ON_HIT, SMASH_EXTRA_STAMINA_COST
from smash_demo.shared.rules.skills import POWER_EXTRA_STAMINA_DMG

from smash_demo.shared.rules.skills import (
  BOOOM_REMOTE_DELAY,
  DRINKER_ALCOHOL_PER_BOTTLE,
  DRINKER_ALCOHOL_DECAY,
  DRINKER_ALCOHOL_MAX,
  DRINKER_ALCOHOL_PER_ATK,
  DRINKER_DAMAGE_PER_SECOND,
  DRINKER_SHIELD_AMOUNT,
  DRINKER_DAMAGE_THRESHOLD,
  FIXED_COOLDOWNS, RAINBLESS_SHIELD_CAP,
  HASTE_SLASH_LIFETIME,
  HASTE_SLASH_SPEED,
  MIKO_HEAL_RATIO_PER_SECOND, MIKO_STAT_BONUS,
)
from smash_demo.shared.simulation.abilities.poisoner import pending_poison_ticks
from smash_demo.shared.simulation.abilities.haste import (
  haste_blocks_smash,
  haste_slash_contact,
  haste_slash_size,
)


def slash(p, e, b, delay):
  """Spend the rift only on a threatening, interceptable incoming shot."""
  d = 1 if p.side == 1 else -1
  if p.haste_rift is None or b.vx * d >= 0 or b.smash_owner == p.pid:
    return False
  hit = STAMINA_COST_ON_HIT + (POWER_EXTRA_STAMINA_DMG if e.power_timer > 0 else 0)
  reserve = STAMINA_COST_ON_HIT + SMASH_EXTRA_STAMINA_COST
  low = p.stamina <= p.stamina_cost(hit) + reserve
  if not (low or b.is_smashed or hypot(b.vx, b.vy) >= 700 * b.scale):
    return False
  x, y = p.haste_rift
  if not -30 < (b.x + b.vx * delay - x) * d < 170 + abs(b.vx) * 0.11:
    return False
  t = 0
  while t < HASTE_SLASH_LIFETIME:
    end = min(t + 1 / 120, HASTE_SLASH_LIFETIME)
    v = d * HASTE_SLASH_SPEED
    strength = haste_slash_contact(
      b.x + b.vx * (delay + end),
      b.y + b.vy * (delay + end),
      b.radius,
      x + v * t,
      x + v * end,
      y,
      d,
      haste_slash_size(HASTE_SLASH_LIFETIME - end),
    )
    if strength:
      return True
    t = end
  return False


def smash_lane(p, e, b):
  """Estimate the gap at the defender, including spin and wall bounces."""
  d = 1 if p.side == 1 else -1
  if b.vx * d <= 0 or b.is_smashed:
    return False
  distance = (e.x - b.x) * d
  if distance < -e.radius - b.radius:
    return True
  cost = STAMINA_COST_ON_HIT + SMASH_EXTRA_STAMINA_COST
  if p.power_timer > 0:
    cost += POWER_EXTRA_STAMINA_DMG
  if not e.is_broken and e.stamina <= e.stamina_cost(cost):
    return True
  shot = copy(b)
  shot.vx *= 2
  shot.vy *= 2
  shot.smash_owner = p.pid
  future = e.y + max(-55, min(55, e.vy * 0.15))
  margin = -distance
  for t, x, y in path(shot):
    radius = b.radius + (e.core_radius if t < e.break_timer else e.radius)
    margin = abs(future - y) - radius
    if hypot(x - e.x, y - future) < radius + 12:
      return False
    if (x - e.x) * d > radius:
      return True
  return margin > 32


def bomb_window(p, e, b, delay):
  """Plan with the observed trajectory, then recheck at the actual button press."""
  d = 1 if p.side == 1 else -1
  g = b.geometry
  if b.vx * d <= 0 or p.is_broken or p.booom_flinch_timer > 0:
    return False
  x, y = b.x, b.y
  if delay:
    for t, x, y in path(b):
      if t >= delay:
        break
    else:
      return False
  goal = g.field_right if d == 1 else g.field_left
  gap = (goal - x) * d
  if gap <= b.radius:
    return False
  if b.booom_owner == p.pid:
    elapsed = FIXED_COOLDOWNS[2] - p.slot_cooldowns[2]
    if elapsed + delay < BOOOM_REMOTE_DELAY:
      return False
    radius = blast_radius(b.booom_stacks, b.scale)
    return gap <= radius or hypot(x - e.x - e.vx * delay, y - e.y - e.vy * delay) <= radius + e.radius
  boundary = g.left_move_limit if d == 1 else g.right_move_limit
  return (b.booom_owner is None and p.booom_stacks > 0 and p.slot_cooldowns[2] <= 0
          and (x - boundary) * d > 0
          and hypot(x - p.x, y - p.y) > p.radius + b.radius + 20 * b.scale)


DRINK_INTERVAL = 6  # 60 Hz ticks between deliberate follow-up inputs.


def drink_count(p, e, b, smash):
  """Choose the smallest finishing or lifesaving burst, otherwise stay below 70."""
  d = 1 if p.side == 1 else -1
  attack = b.vx * d > 0
  a, target = (p, e) if attack else (e, p)
  g = b.geometry
  goal = g.field_right if b.vx > 0 else g.field_left
  eta = max(0, (abs(goal - b.x) - b.radius) / max(1, abs(b.vx)))
  smashing = b.is_smashed or (attack and smash)
  if smashing and not b.is_smashed:
    eta *= 0.5
  hp = target.hp + target.shield_amount
  base = BALL_BASE_DAMAGE + b.game_level
  cost = DRINKER_ALCOHOL_PER_BOTTLE
  safe = 0
  for n in range(p.drinker_bottles + 1):
    if n and (n - 1) * DRINK_INTERVAL / 60 >= eta:
      break
    level = p.alcohol + n * cost
    if level >= DRINKER_ALCOHOL_MAX:
      break
    extra = max(0, level - DRINKER_DAMAGE_THRESHOLD)
    damage = base + max(0, a.current_atk - target.current_def)
    if attack:
      bonus = int(max(0, level - eta * DRINKER_ALCOHOL_DECAY) / DRINKER_ALCOHOL_PER_ATK)
      damage = base + max(0, a.current_atk - int(p.alcohol / DRINKER_ALCOHOL_PER_ATK)
                          + bonus - target.current_def)
    damage = ceil(damage * 1.5 + a.current_mag * 2) if smashing else ceil(damage)
    if attack:
      if hp <= damage and p.hp > min(eta, extra / DRINKER_ALCOHOL_DECAY) * DRINKER_DAMAGE_PER_SECOND:
        return n
      if not extra and (n <= 1 or smashing or e.is_broken):
        safe = n
    else:
      shield = min(n * DRINKER_SHIELD_AMOUNT, p.max_hp - hp)
      if hp <= damage < hp + shield - extra / DRINKER_ALCOHOL_DECAY * DRINKER_DAMAGE_PER_SECOND:
        return n
      if not extra and (n - 1) * DRINKER_SHIELD_AMOUNT < min(p.max_hp - hp, damage - p.shield_amount):
        safe = n
  return safe


def drink_window(p, e, b, delay, smash, follow=False):
  """Use a bottle for a scoring chance or an incoming shot likely to get through."""
  if (not p.drinker_bottles or p.is_broken or p.booom_flinch_timer > 0
      or p.alcohol + DRINKER_ALCOHOL_PER_BOTTLE >= DRINKER_ALCOHOL_MAX
      or (not follow and p.last_drink_hit == b.hit_count)):
    return False
  d = 1 if p.side == 1 else -1
  g = b.geometry
  if b.vx * d > 0:
    goal = g.field_right if d == 1 else g.field_left
    eta = ((goal - b.x) * d - b.radius) / abs(b.vx)
    if b.last_touch_pid != p.pid or not delay < eta <= delay + 0.85:
      return False
    passed = (b.x - e.x) * d > e.radius + b.radius
    return passed or e.is_broken or b.smash_owner == p.pid or (smash and smash_lane(p, e, b))
  if b.vx == 0 or p.max_hp - p.hp <= p.shield_amount:
    return False
  home = g.field_left if d == 1 else g.field_right
  eta = ((b.x - home) * d - b.radius) / abs(b.vx)
  if not delay < eta <= delay + 0.45:
    return False
  t = (p.x - b.x) / b.vx
  if t <= 0 or b.is_smashed:
    return True
  top = g.field_top + b.radius
  height = g.field_bottom - b.radius - top
  y = top + height - abs((b.y + b.vy * t - top) % (2 * height) - height)
  reach = p.radius + b.radius + p.current_speed * max(0, t - p.motor / 60)
  return abs(y - p.y) > reach or p.stamina <= p.stamina_cost(STAMINA_COST_ON_HIT)


def rain_priority(p, e, b, risk, near, due, uses):
  """Reserve the two-second shield for incoming danger, with a bounded wait."""
  missing = p.max_hp - p.hp - p.shield_amount
  if missing < BASIC_HEAL_AMOUNT:
    p.rain_since = None
    return 0
  low_st = p.stamina <= max(0.4 * p.max_stamina, p.stamina_cost(due + 5))
  if low_st:
    p.rain_since = None
    return 110
  now = threats(p,e,b)
  strategy = plan(p.hp + p.shield_amount, p.max_hp, now)
  delay = p.choice / 60
  if uses >= 2 and not (0 < risk <= delay + 1.8):
    peak = max(threats(p,e,b,FIXED_COOLDOWNS[0]))
    if two_cast_window(p.hp, p.max_hp, peak):
      return 114
  if uses == 1 and getattr(p, "rain_follow", False):
    peak = max(now)
    if p.hp + BASIC_HEAL_AMOUNT <= peak < min(p.max_hp, p.hp + BASIC_HEAL_AMOUNT + RAINBLESS_SHIELD_CAP):
      if delay < risk <= delay + 1.45:
        return 116
      if not (b.booom_owner == e.pid and b.booom_stacks):
        return 0
  if strategy == 'heal':
    p.rain_since = None
    return 110
  if strategy == 'shield' and 0 < risk < (1.55 if not b.is_smashed and e.sp >= 50 else 0.95):
    return 116
  if getattr(p, 'rain_since', None) is None:
    p.rain_since = p.frame
  delay = p.choice / 60
  incoming = 0 < risk < delay + 0.75
  fragile = p.stamina <= p.stamina_cost(due + 5)
  if incoming:
    t = (p.x - b.x) / b.vx
    passed = t <= 0
    top = b.geometry.field_top + b.radius
    h = b.geometry.field_bottom - b.radius - top
    y = top + h - abs((b.y + b.vy*t - top) % (2*h) - h)
    late = abs(y-p.y) > p.radius+b.radius + p.current_speed*max(0,t-p.motor/60)
    if (passed or late or fragile or (b.is_smashed and risk < delay + 0.42)) and risk > delay:
      return 113
  if b.booom_owner == e.pid and b.booom_stacks and near < blast_radius(b.booom_stacks,b.scale)+p.radius+80:
    return 111
  if strategy == "shield" and near < 180 and risk < 1.6:
    return 110
  wait = 480 if uses > 1 else 720
  if missing >= 15 and p.frame - p.rain_since >= wait:
    return 68
  return 0


def miko_priority(p,e,b,delay,smash=False):
  """Evaluate possible (not pre-rolled) blessings and their 8-second value."""
  if p.is_broken or p.booom_flinch_timer > 0:
    return 0
  possible = [i for i in range(3) if i != p.miko_last_sub]
  d = 1 if p.side == 1 else -1
  g = b.geometry
  bonus = MIKO_STAT_BONUS
  scores = [0.,0.,0.]
  decisive = False
  # ATK is worth gambling on when a genuine damage window is open.
  if 0 in possible and p.miko_timers[0] <= delay:
    if damage_score(p,e,b,"Power",delay,smash,False):
      gain = max(0,p.current_atk+bonus-e.current_def)-max(0,p.current_atk-e.current_def)
      powered = (b.is_smashed and b.smash_owner==p.pid) or smash
      damage = BALL_BASE_DAMAGE+b.game_level+max(0,p.current_atk-e.current_def)
      if powered:
        damage = damage*1.5+2*p.current_mag
        gain *= 1.5
      scores[0] = gain
      decisive |= damage < e.hp+e.shield_amount <= damage+gain
  # DEF is useful on an imminent castle hit, not just an incoming rally.
  if 1 in possible and p.miko_timers[1] <= delay and b.vx*d < 0:
    home = g.field_left if d==1 else g.field_right
    eta = ((b.x-home)*d-b.radius)/abs(b.vx)
    if delay < eta < delay+.85:
      reserve = STAMINA_COST_ON_HIT
      if e.power_timer > 0:
        reserve += POWER_EXTRA_STAMINA_DMG
      if b.is_smashed:
        reserve += SMASH_EXTRA_STAMINA_COST
      reachable = False
      if not p.recovery_route and p.stamina > p.stamina_cost(reserve):
        for t,x,y in path(b):
          if (x-p.x)*d < 0:
            break
          if hypot(x-p.x,y-p.y) <= p.radius+b.radius+max(0,t-p.motor/60)*p.current_speed:
            reachable = True
            break
      if not reachable:
        gain = max(0,e.current_atk-p.current_def)-max(0,e.current_atk-p.current_def-bonus)
        damage = BALL_BASE_DAMAGE+b.game_level+max(0,e.current_atk-p.current_def)
        if b.is_smashed:
          gain *= 1.5
          damage = damage*1.5+2*e.current_mag
        scores[1] = gain
        decisive |= damage-gain < p.hp+p.shield_amount <= damage
  # Healing provides value only for genuinely missing HP, excluding any
  # remaining healing blessing (and the previous roll cannot repeat).
  if 2 in possible and p.miko_timers[2] <= delay:
    missing = p.max_hp-p.hp
    total = p.max_hp*MIKO_HEAL_RATIO_PER_SECOND*FIXED_COOLDOWNS[0]
    if missing >= total*.75:
      scores[2] = min(missing,total)
  expected = sum(scores)/len(possible)
  if decisive:
    return 104
  useful = sum(scores[i]>=5 for i in possible)
  if useful >= 2 and expected >= 6:
    return 76
  # Unlikely to be helped in a neutral rally; keep limited uses until
  # a meaningful conversion, emergency, or substantial healing crisis.
  if expected >= 4.5 and max(scores[:2]) >= 14:
    return 70
  if expected >= 6 and (scores[0]>=10 or scores[1]>=10
                       or (scores[2]>0 and p.hp<=p.max_hp*.70)):
    return 64
  if scores[2]>0 and p.hp<=p.max_hp*.35:
    return 72
  return 0


def decide(p, e, b, *, consider_smash=True):
  if p.is_broken or p.booom_flinch_timer > 0:
    return
  d = 1 if p.side == 1 else -1
  ux = b.vx * d
  g = b.geometry
  goal = g.field_right if d == 1 else g.field_left
  home = g.field_left if d == 1 else g.field_right
  gap = (goal - b.x) * d
  eta = (gap - b.radius) / ux if ux > 0 else 999
  risk = ((b.x - home) * d - b.radius) / -ux if ux < 0 else 999
  near = hypot(p.x - b.x, p.y - b.y)
  opp = hypot(e.x - b.x, e.y - b.y)
  attack = eta < 0.8 or (ux > 0 and opp < 200)
  defend = risk < 0.65 or (ux < 0 and near < 185)
  loss = p.max_hp - p.hp
  st = p.stamina
  due = STAMINA_COST_ON_HIT + SMASH_EXTRA_STAMINA_COST * (b.is_smashed and b.smash_owner != p.pid) + POWER_EXTRA_STAMINA_DMG * (e.power_timer > 0)
  main = p.slots[2]
  press = p.requests.append
  if main == "Booom" and bomb_window(p, e, b, p.choice / 60):
    press(2)
  if p.slot_cooldowns[2] <= 0:
    if main == "Haste":
      if p.haste_rift is None:
        if abs(p.y - g.center_y) < 100 or near < 140:
          press(2)
      elif slash(p, e, b, p.choice / 60):
        press(2)
    elif main == "Grim Reaper":
      if not p.grim_active and (not p.grim_smashes_remaining) and (b.game_level >= 1):
        press(2)
    elif main == "Giant":
      if ux < 0 and near < 210 and ((b.x - p.x) * d > -90) or near < 96:
        press(2)
    elif main == "Speed":
      if p.action:
        press(2)
    elif main == "Power":
      if attack or near < 115:
        press(2)
    elif main == "Poisoner":
      if pending_poison_ticks(b,p)>=2 or attack or (ux>0 and p.sp>=50 and b.last_touch_pid==p.pid):
        press(2)
    elif main == "Rainbless":
      if loss >= 30 or (loss >= 16 and defend):
        press(2)
    elif main == "Shrine Maiden" and (p.miko_next != 2 or loss > 8 or risk < 0.85 or near < 160):
      press(2)
    elif main not in PROFILES and (attack or defend):
      press(2)
  smash = (
    consider_smash
    and p.sp >= 50
    and (not b.is_smashed)
    and (not haste_blocks_smash(p, b))
    and (ux > 0)
    and (
      (b.last_touch_pid == p.pid and (e.x - b.x) / b.vx < 0.70
       and smash_lane(p, e, b))
      or eta < 0.08
      or (attack and (e.is_broken or e.stamina <= 18 or p.sp >= 90))
      or p.grim_smashes_remaining > 0
      or escape_smash(p,b,p.choice/60)
    )
  )
  if max(p.slot_cooldowns[:2]) > 0:
    p.rain_since = None
  if max(p.slot_cooldowns[:2]) <= 0:
    reserve = ("Rainbless" in p.slots[:2] and loss - p.shield_amount >= BASIC_HEAL_AMOUNT
               and p.has_basic_uses(p.slots.index("Rainbless"))
               and st <= max(0.4 * p.max_stamina, p.stamina_cost(due + 5)))
    scores = []
    for i, s in enumerate(p.slots[:2]):
      if not p.has_basic_uses(i):
        continue
      n = 0
      if reserve and s in ("Giant", "Drinker"):
        n = 120
      elif s == "Giant" and st <= p.max_stamina - 17.5 and (near < 170 or st < 19):
        n = 120 if st <= due + 5 else 67
      elif s == "Drinker" and (st < 20 or (loss >= 8 and st <= p.max_stamina - 10)):
        n = 115 if st <= due + 5 else 66
      elif s == "Rainbless":
        n = rain_priority(p, e, b, risk, near, due, p.basic_uses[i])
      elif s in DAMAGE_SUBS:
        n = damage_score(p, e, b, s, p.choice / 60, smash, main == "Booom" and 2 in p.requests)
      elif s == "Booom" and ux > 0 and (opp < 155) and (e.stamina < 38):
        n = 60
      elif s == "Poisoner" and p.poison_sub_timer<=0 and ux>0 and (eta<0.45 or (attack and (smash or e.is_broken))):
        n = 82 if smash or e.is_broken else 63
      elif s == "Shrine Maiden":
        n = miko_priority(p,e,b,p.choice/60,smash)
      elif s == "Speed" and p.action:
        n = 118 if p.action in ("save", "recover") else 79
      elif s not in PROFILES and (attack or defend):
        n = 55
      if n:
        scores.append((n, i))
    if scores:
      press(max(scores)[1])
  if main == "Drinker" and drink_window(p, e, b, p.choice / 60, smash):
    press(2)
  if smash:
    press(3)
