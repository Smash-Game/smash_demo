"""Poisoner: global-second snapshot DOT, injection and lingering ball gas."""
import math
from smash_demo.shared.rules.skills import (
    POISON_MAIN_DURATION, POISON_MAIN_COOLDOWN, POISON_PASSIVE_COOLDOWN,
    POISON_TICKS, POISON_ST_BONUS, POISON_SUB_DURATION, POISON_SUB_TICKS,
    POISON_GAS_DURATION, POISON_GAS_INTERVAL, POISON_GAS_RADIUS,
)
from smash_demo.shared.simulation.abilities.grim_reaper import record_hp_loss, heal_from_damage

EPS=1e-8


def apply_poison_skill(player, special, ball):
  if special:
    if player.poison_main_timer>0:
      return False,None
    player.poison_main_timer=POISON_MAIN_DURATION
    player.poison_passive_cd=0.0
    player.stamina=min(player.max_stamina,player.stamina+POISON_ST_BONUS)
    ball.poison_emit_at[player.pid]=ball.elapsed
    return True,POISON_MAIN_COOLDOWN
  player.poison_sub_timer=POISON_SUB_DURATION
  return True,None


def advance_poison_player(player, dt):
  if player.poison_main_timer>0:
    player.poison_main_timer=max(0.0,player.poison_main_timer-dt)
    if player.poison_main_timer<EPS:
      player.poison_main_timer=0.0
      player.stamina=min(player.stamina,player.max_stamina)
  if player.poison_passive_cd>0:
    player.poison_passive_cd=max(0.0,player.poison_passive_cd-dt)
    if player.poison_passive_cd<EPS:
      player.poison_passive_cd=0.0
  if player.poison_sub_timer>0:
    player.poison_sub_timer=max(0.0,player.poison_sub_timer-dt)
    if player.poison_sub_timer<EPS:
      player.poison_sub_timer=0.0


def schedule_poison(ball, attacker, target, amount, ticks, now):
  if amount<=0 or target.hp<=0 or attacker.side==target.side:
    return
  # First tick is due after one full second, rounded forward to the global
  # second boundary. Every subsequent tick is exactly one game second apart.
  first=math.ceil(now+1-EPS)
  pending=ball.poison_pending[target.side]
  for tick in range(first,first+ticks):
    previous=pending.get(tick)
    if previous is None or amount>previous[0]:
      pending[tick]=(amount,attacker.pid)
  ball.poison_until[target.side-1]=max(pending)


def poison_attack(ball, attacker, target, *, now=None, gas=False):
  """A confirmed castle attack (not a DOT tick) can trigger an armed poison."""
  if attacker.side==target.side or target.hp<=0:
    return
  now=ball.elapsed if now is None else now
  if attacker.fixed_team and attacker.fixed_team[2]=="Poisoner":
    if attacker.poison_main_timer>0 or attacker.poison_passive_cd<=EPS:
      schedule_poison(ball,attacker,target,int(attacker.current_mag//4),POISON_TICKS,now)
      if attacker.poison_main_timer<=0:
        attacker.poison_passive_cd=POISON_PASSIVE_COOLDOWN
  if not gas and attacker.poison_sub_timer>0:
    attacker.poison_sub_timer=0.0
    schedule_poison(ball,attacker,target,int(attacker.current_mag//5),POISON_SUB_TICKS,now)


def emit_poison_gas(ball, emitters, now):
  for player in emitters:
    due=ball.poison_emit_at.get(player.pid,now)
    if now+EPS<due:
      continue
    ball.poison_clouds.append([ball.x,ball.y,player.pid,now+POISON_GAS_DURATION])
    # Maintain the emission lattice instead of accumulating frame rounding.
    ball.poison_emit_at[player.pid]=due+max(1,math.floor((now-due+EPS)/POISON_GAS_INTERVAL)+1)*POISON_GAS_INTERVAL


def apply_poison_damage(ball, target, attacker, amount):
  damage=target.absorb_damage(amount)
  actual=min(target.hp,max(0,damage))
  if actual>0:
    x=ball.geometry.field_left+80 if target.side==1 else ball.geometry.field_right-80
    ball.damage_popups.append([x,ball.geometry.center_y,damage,0.0])
  target.hp=max(0,target.hp-damage)
  record_hp_loss(target,actual)
  heal_from_damage(attacker,target,actual)


def advance_poison_ball(ball, players, before):
  """One check per elapsed game second, per gas owner and per target side."""
  if not ball.poison_clouds and not any(ball.poison_pending.values()):
    return
  by_pid={p.pid:p for p in players}
  by_side={}
  for p in players:
    by_side.setdefault(p.side,p)  # Doubles castle HP is shared.
  for tick in range(math.floor(before+EPS)+1,math.floor(ball.elapsed+EPS)+1):
    for side,pending in ball.poison_pending.items():
      item=pending.pop(tick,None)
      if item and side in by_side and item[1] in by_pid:
        ball.apply_poison_damage(by_side[side],by_pid[item[1]],item[0])
      ball.poison_until[side-1]=max(pending,default=0)
    hit=set()
    radius=POISON_GAS_RADIUS*ball.scale
    for x,y,pid,expires in ball.poison_clouds:
      if pid in hit or pid not in by_pid or not expires-POISON_GAS_DURATION-EPS<=tick<=expires+EPS:
        continue
      attacker=by_pid[pid]
      target=by_side.get(3-attacker.side)
      castle=ball.geometry.field_right if attacker.side==1 else ball.geometry.field_left
      if target is not None and abs(castle-x)<=radius:
        hit.add(pid)
        poison_attack(ball,attacker,target,now=tick,gas=True)
  ball.poison_clouds[:]=[c for c in ball.poison_clouds if c[3]>ball.elapsed+EPS]
