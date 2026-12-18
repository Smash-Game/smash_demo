"""Fixed singles only. Run inside the normal Player.update skill hook."""

from math import hypot

from smash_demo.shared.rules.skills import (
  BOOOM_BLAST_RADIUS_PER_STACK,
  BOOOM_MAX_STACK_BLAST_MULTIPLIER,
  BOOOM_MAX_STACKS,
  BOOOM_STACK_EFFECT_RATIO,
  HASTE_SLASH_LIFETIME,
  HASTE_SLASH_SPEED,
)
from smash_demo.shared.simulation.abilities.haste import (
  haste_blocks_smash,
  haste_slash_contact,
  haste_slash_size,
)


def slash(p, b, d):
  x, y = p.haste_rift
  if not -30 < (b.x - x) * d < 170 + abs(b.vx) * 0.11:
    return False
  t = 0
  while t < HASTE_SLASH_LIFETIME:
    end = min(t + 1 / 120, HASTE_SLASH_LIFETIME)
    v = d * HASTE_SLASH_SPEED
    strength = haste_slash_contact(
      b.x + b.vx * end,
      b.y + b.vy * end,
      b.radius,
      x + v * t,
      x + v * end,
      y,
      d,
      haste_slash_size(HASTE_SLASH_LIFETIME - end),
    )
    if strength:
      return end < 0.062 or abs(b.y - y) > 45 or abs(b.vx) > 700
    t = end
  return False


def decide(p, e, b):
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
  due = 4 + 9 * (b.is_smashed and b.smash_owner != p.pid) + 5 * (e.power_timer > 0)
  main = p.slots[2]
  press = p.requests.append
  if main == "Booom" and b.booom_owner == p.pid:
    radius = (
      BOOOM_BLAST_RADIUS_PER_STACK * BOOOM_MAX_STACKS * BOOOM_STACK_EFFECT_RATIO[b.booom_stacks]
    )
    if b.booom_stacks == BOOOM_MAX_STACKS:
      radius *= BOOOM_MAX_STACK_BLAST_MULTIPLIER
    if gap <= radius or (opp < radius + e.radius and ux > 0 and (gap > radius + 60)):
      press(2)
  if p.slot_cooldowns[2] <= 0:
    if main == "Haste":
      if p.haste_rift is None:
        if abs(p.y - g.center_y) < 100 or near < 140:
          press(2)
      elif b.smash_owner != p.pid and slash(p, b, d):
        press(2)
    elif main == "Grim Reaper":
      if not p.grim_active and (not p.grim_smashes_remaining) and (b.game_level >= 1):
        press(2)
    elif main == "Booom":
      if b.booom_owner is None and p.booom_stacks and (ux > 0) and (eta < 0.27 or opp < 130):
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
    elif main == "Rainbless":
      if loss >= 30 or (loss >= 16 and defend):
        press(2)
    elif main == "Drinker":
      if (
        p.drinker_bottles
        and p.alcohol <= 45
        and (risk < 0.45 and loss > p.shield_amount or (eta < 0.18 and p.alcohol < 40))
      ):
        press(2)
    elif main == "Shrine Maiden" and (p.miko_next != 2 or loss > 8 or risk < 0.85 or near < 160):
      press(2)
  smash = (
    p.sp >= 50
    and (not b.is_smashed)
    and (not haste_blocks_smash(p, b))
    and (ux > 0)
    and (
      eta < 0.08
      or (attack and (e.is_broken or e.stamina <= 18 or p.sp >= 90))
      or p.grim_smashes_remaining > 0
    )
  )
  if max(p.slot_cooldowns[:2]) <= 0:
    scores = []
    for i, s in enumerate(p.slots[:2]):
      if not p.has_basic_uses(i):
        continue
      n = 0
      if s == "Giant" and st <= p.max_stamina - 17.5 and (near < 170 or st < 19):
        n = 120 if st <= due + 5 else 67
      elif s == "Drinker" and (st < 20 or (loss >= 8 and st <= p.max_stamina - 10)):
        n = 115 if st <= due + 5 else 66
      elif s == "Rainbless" and loss >= 15:
        n = 110 if risk < 0.33 or p.hp < 40 else 68
      elif s == "Power" and (eta < 0.28 or smash):
        n = 82
      elif s == "Haste" and smash:
        n = 95
      elif s == "Grim Reaper" and eta < 0.28:
        n = 78 if loss > 5 else 54
      elif s == "Booom" and ux > 0 and (opp < 155) and (e.stamina < 38):
        n = 60
      elif s == "Shrine Maiden" and (attack or defend or loss > 18):
        n = 58
      elif s == "Speed" and p.action:
        n = 118 if p.action == "save" else 79
      if n:
        scores.append((n, i))
    if scores:
      press(max(scores)[1])
  if smash:
    press(3)
