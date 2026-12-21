"""Read-only ranking telemetry at the existing simulation event boundaries.

Observations describe conditions on a scoring flight, not proven causal
counterfactuals. No random calls or changes to the authoritative mechanics.
"""
from collections import Counter, defaultdict
from statistics import median, mean
from smash_demo.shared.simulation import Ball
from smash_demo.shared.simulation.cpu_ex.player import ExPlayer
from smash_demo.shared.rules.ball import SPIN_DELAY_DISTANCE


CAUSES=("break","flinch","smash","spin","haste","speed_spin","wall","open_lane","other")
DAMAGE=("castle_hp","blast_hp","poison_hp","corrosion_hp","self_hp","shield_damage","corrosion_max_hp")
BINS=(30,60,90,120,180,240)


def new_metrics():
  return {"break_times":[],"break_ticks":0,"returns":0,"converted":0,"contacts":0,
          "castle_hits":0,"blast_hits":0,"smashes":0,"spins":0,"skills":[0,0,0],
          "remote_blasts":0,"castle_hp":0.,"blast_hp":0.,"poison_hp":0.,"corrosion_hp":0.,
          "self_hp":0.,"shield_damage":0.,"corrosion_max_hp":0.,"healed":0.,
          "causes":{}}


class ObservedPlayer(ExPlayer):
  def __init__(self,*args,**kwargs):
    super().__init__(*args,**kwargs)
    self.metrics=new_metrics()
    self.metric_time=0.

  def consume_stamina(self,amount,ball_contact=False):
    before=self.is_broken
    result=super().consume_stamina(amount,ball_contact)
    if not before and self.is_broken:
      self.metrics["break_times"].append(round(self.metric_time,3))
    return result

  def update(self,*args,**kwargs):
    hp=self.hp
    result=super().update(*args,**kwargs)
    # HP loss during the player's own update (e.g. alcohol), not castle damage.
    self.metrics["self_hp"]+=max(0,hp-self.hp)
    return result

  def apply_corrosion(self,amount,flash=False):
    hp,mhp=self.hp,self.max_hp
    result=super().apply_corrosion(amount,flash)
    self.metrics["corrosion_hp"]+=max(0,hp-self.hp)
    self.metrics["corrosion_max_hp"]+=max(0,mhp-self.max_hp)
    return result

  def restore_hp(self,amount):
    hp=self.hp
    result=super().restore_hp(amount)
    self.metrics["healed"]+=max(0,self.hp-hp)
    return result

  def use_skill(self,slot_idx,ball):
    if 0<=slot_idx<3:
      cd=self.slot_cooldowns[slot_idx]
      remote=ball.booom_remote_requested
      result=super().use_skill(slot_idx,ball)
      if self.slot_cooldowns[slot_idx]>cd:
        self.metrics["skills"][slot_idx]+=1
      if not remote and ball.booom_remote_requested:
        self.metrics["remote_blasts"]+=1
      return result
    return super().use_skill(slot_idx,ball)


class ObservedBall(Ball):
  def __init__(self,*args,**kwargs):
    super().__init__(*args,**kwargs)
    self.players=()
    self.events=[]
    self.return_owner=None
    self.speed_return=False
    self.wall_seen=False
    self.passed={}
    self.spin_seen=False

  def _reset_flight(self):
    self.return_owner=None
    self.speed_return=False
    self.wall_seen=False
    self.passed.clear()
    self.spin_seen=False

  def activate_smash(self,owner_pid,mag=None):
    result=(super().activate_smash(owner_pid) if mag is None
            else super().activate_smash(owner_pid,mag))
    if self.smash_owner==owner_pid:
      for player in self.players:
        if player.pid==owner_pid:
          player.metrics["smashes"]+=1
          break
    return result

  def apply_haste_slash(self,strength,owner_pid):
    result=super().apply_haste_slash(strength,owner_pid)
    self._reset_flight()
    return result

  def _collide_player(self,p,players,step,steps,dt,step_dt):
    d=1 if p.side==1 else -1
    if self.vx*d<0:
      # The ball crosses the defender's x plane; record measured separation
      # at the substep, not the defender's later position at castle impact.
      px=p.x-p.vx*(dt-(step+1)*step_dt)
      py=p.y-p.vy*(dt-(step+1)*step_dt)
      if (self.x-px)*d<=0<(self.x-self.vx*step_dt-px)*d:
        self.passed[p.pid]=round(abs(self.y-py)-(p.radius+self.radius),1)
      g=self.geometry
      if ((self.y<=g.field_top+self.radius and self.vy>0)
          or (self.y>=g.field_bottom-self.radius and self.vy<0)):
        self.wall_seen=True
    before=self.hit_count
    was_in_aura=self.in_aura[p.pid]
    result=super()._collide_player(p,players,step,steps,dt,step_dt)
    if self.hit_count!=before:
      p.metrics["contacts"]+=self.hit_count-before
      self._reset_flight()
      if self.vx*d>0:
        p.metrics["returns"]+=1
        self.return_owner=p.pid
        self.speed_return=p.speed_timer>0 or p.dash_timer>0
    if was_in_aura and not self.in_aura[p.pid] and self.curve_rate and self.last_touch_pid==p.pid:
      if not self.spin_seen:
        p.metrics["spins"]+=1
        self.spin_seen=True
    return result

  def _damage_castle(self,target_player,attacker):
    t,a=target_player,attacker
    if self.castle_damage_cooldowns[t.pid]>0:
      return super()._damage_castle(t,a)
    hp,shield=t.hp,t.shield_amount
    gap=self.passed.get(t.pid)
    tags=[]
    if t.is_broken: tags.append("break")
    if t.booom_flinch_timer>0: tags.append("flinch")
    if self.is_smashed: tags.append("smash")
    if self.curve_rate and self.spin_distance>SPIN_DELAY_DISTANCE:
      tags.append("spin")
      if self.speed_return: tags.append("speed_spin")
    if self.haste_strength()>0: tags.append("haste")
    if self.wall_seen: tags.append("wall")
    if gap is not None and gap>0: tags.append("open_lane")
    if not tags: tags.append("other")
    result=super()._damage_castle(t,a)
    damage=max(0,hp-t.hp)
    absorbed=max(0,shield-t.shield_amount)
    a.metrics["castle_hits"]+=1
    a.metrics["castle_hp"]+=damage
    t.metrics["shield_damage"]+=absorbed
    if self.return_owner==a.pid:
      a.metrics["converted"]+=1
    for tag in tags:
      counts=a.metrics["causes"]
      counts[tag]=counts.get(tag,0)+1
    self.events.append({"kind":"castle","time":round(a.metric_time,3),"attacker":a.pid,"target":t.pid,
                        "hp_damage":round(damage,4),"shield":round(absorbed,4),
                        "tags":tags,"gap":gap,"target_hp":round(t.hp,4)})
    self._reset_flight()
    return result

  def apply_poison_damage(self,target,attacker,amount):
    hp,shield=target.hp,target.shield_amount
    result=super().apply_poison_damage(target,attacker,amount)
    damage=max(0,hp-target.hp)
    absorbed=max(0,shield-target.shield_amount)
    attacker.metrics["poison_hp"]+=damage
    target.metrics["shield_damage"]+=absorbed
    self.events.append({"kind":"poison","time":round(attacker.metric_time,3),
                        "attacker":attacker.pid,"target":target.pid,"hp_damage":round(damage,4),
                        "shield":round(absorbed,4),"tags":["poison"],"target_hp":round(target.hp,4)})
    return result

  def detonate_booom(self,players,origin=None):
    if self.booom_owner is None:
      return super().detonate_booom(players,origin)
    a=next((p for p in players if p.pid==self.booom_owner),None)
    t=next((p for p in players if p.side!=self.booom_side),None)
    if a is None or t is None:
      return super().detonate_booom(players,origin)
    hp,shield=t.hp,t.shield_amount
    stacks=self.booom_stacks
    result=super().detonate_booom(players,origin)
    damage=max(0,hp-t.hp)
    absorbed=max(0,shield-t.shield_amount)
    if damage or absorbed:
      a.metrics["blast_hits"]+=1
      a.metrics["blast_hp"]+=damage
      t.metrics["shield_damage"]+=absorbed
      self.events.append({"kind":"blast","time":round(a.metric_time,3),"attacker":a.pid,"target":t.pid,
                          "hp_damage":round(damage,4),"shield":round(absorbed,4),"stacks":stacks,
                          "tags":["booom"],"target_hp":round(t.hp,4)})
    return result


def time_stats(times):
  return {"count":len(times),"min":min(times) if times else None,
          "mean":mean(times) if times else None,"median":median(times) if times else None,
          "max":max(times) if times else None,
          "hist":[sum((BINS[i-1] if i else -1)<t<=b for t in times) for i,b in enumerate(BINS)]}


def _acc():
  return {"games":0,"seconds":0.,"wins":[],"losses":[],"draws":0,"detailed":0,"detail_seconds":0.,
          "sums":Counter(),"causes":Counter(),"against":Counter()}


def _add(acc,row,side):
  acc["games"]+=1
  acc["seconds"]+=row["seconds"]
  if row["winner"]==side: acc["wins"].append(row["seconds"])
  elif row["winner"]==3-side: acc["losses"].append(row["seconds"])
  else: acc["draws"]+=1
  tele=row.get("telemetry")
  if not tele:
    return
  acc["detailed"]+=1
  acc["detail_seconds"]+=row["seconds"]
  p,o=tele["players"][side-1],tele["players"][2-side]
  s=acc["sums"]
  for prefix,values in (("self_",p),("opp_",o)):
    for k in ("returns","converted","contacts","castle_hits","blast_hits","smashes","spins","remote_blasts","healed",*DAMAGE):
      s[prefix+k]+=values.get(k,0)
    s[prefix+"breaks"]+=len(values["break_times"])
    s[prefix+"break_games"]+=bool(values["break_times"])
    s[prefix+"break_ticks"]+=values["break_ticks"]
    for i,count in enumerate(values["skills"]): s[prefix+"skill"+str(i)]+=count
  acc["causes"].update(p["causes"])
  acc["against"].update(o["causes"])


def _finish(acc):
  n=acc["detailed"]
  s=acc["sums"]
  out={"games":acc["games"],"detailed":n,"wins":time_stats(acc["wins"]),
       "losses":time_stats(acc["losses"]),"draws":acc["draws"]}
  if not n:
    return out
  for prefix in ("self_","opp_"):
    out[prefix+"break_rate"]=100*s[prefix+"break_games"]/n
    out[prefix+"breaks"]=s[prefix+"breaks"]/n
    out[prefix+"break_time"]=100*s[prefix+"break_ticks"]/max(1,acc["detail_seconds"]*60)
    out[prefix+"conversion"]=100*s[prefix+"converted"]/s[prefix+"returns"] if s[prefix+"returns"] else None
    for k in ("returns","contacts","castle_hits","blast_hits","smashes","spins","remote_blasts","healed",*DAMAGE):
      out[prefix+k]=s[prefix+k]/n
    out[prefix+"skills"]=[s[prefix+"skill"+str(i)]/n for i in range(3)]
  out["causes"]={k:acc["causes"][k] for k in CAUSES}
  out["against"]={k:acc["against"][k] for k in CAUSES}
  out["castle_events"]=s["self_castle_hits"]
  out["against_events"]=s["opp_castle_hits"]
  return out


def analytics(rows,teams):
  groups={"team":defaultdict(_acc),"main":defaultdict(_acc),"sub":defaultdict(_acc)}
  overall=_acc()
  for row in rows:
    for side,key,other in ((1,"left","right"),(2,"right","left")):
      i,j=row[key],row[other]
      own,opp=teams[i],teams[j]
      _add(overall,row,side)
      _add(groups["team"][i],row,side)
      if own[0]!=opp[0]: _add(groups["main"][own[0]],row,side)
      for name in own[1:]:
        if name not in opp[1:]: _add(groups["sub"][name],row,side)
  result={"overall":_finish(overall)}
  for scope,group in groups.items():
    result[scope]=[{"id":i,**_finish(a)} for i,a in group.items()]
    result[scope].sort(key=lambda r:(-(r["wins"]["count"]+.5*r["draws"])/r["games"],str(r["id"])))
  return result


def export_analytics(write,summary):
  metrics=["self_break_rate","opp_break_rate","self_breaks","opp_breaks","self_break_time","opp_break_time",
           "self_conversion","opp_conversion","self_returns","opp_returns","self_castle_hits","opp_castle_hits",
           "self_blast_hits","opp_blast_hits","self_smashes","opp_smashes","self_spins","opp_spins",
           *[prefix+k for prefix in ("self_","opp_") for k in (*DAMAGE,"healed")]]
  def label(scope,row):
    return " / ".join(summary["teams"][row["id"]]) if scope=="team" else row["id"]
  write("analytics.csv",["Phase","Scope","Name","Games","Detailed games","Wins","Losses","Draws",
         "Fastest win","Mean win","Median win","Slowest win","Mean loss",
         *[f"Win count {BINS[i-1] if i else 0}-{bound}s" for i,bound in enumerate(BINS)],*metrics,
         "Sub1 uses/game","Sub2 uses/game","Main uses/game","Castle events",
         *["Score "+k for k in CAUSES],*["Concede "+k for k in CAUSES]],
        [[phase,scope,label(scope,r),r["games"],r["detailed"],r["wins"]["count"],r["losses"]["count"],r["draws"],
          *[r["wins"][k] for k in ("min","mean","median","max")],r["losses"]["mean"],*r["wins"]["hist"],
          *[r.get(k) for k in metrics],*r.get("self_skills",[None]*3),r.get("castle_events"),
          *[r.get("causes",{}).get(k) for k in CAUSES],*[r.get("against",{}).get(k) for k in CAUSES]]
         for phase,key in (("final","analytics"),("qualifier","qualifier_analytics"))
         for scope in ("team","main","sub") for r in summary[key][scope]])
  write("scoring_events.csv",["Match","Seconds","Kind","Attacker side","Target side","HP damage","Shield absorbed",
          "Observed conditions","Pass clearance","Target HP","Booom stacks"],
        [[r["id"],v["time"],v["kind"],v["attacker"],v["target"],v["hp_damage"],v["shield"],
          "|".join(v["tags"]),v.get("gap"),v["target_hp"],v.get("stacks")]
         for r in summary["matches"] for v in r.get("telemetry",{}).get("events",[])])
  write("break_events.csv",["Match","Seconds","Side","Main","Sub1","Sub2"],
        [[r["id"],t,side,*summary["teams"][r["left" if side==1 else "right"]]]
         for r in summary["matches"] for side,p in enumerate(r.get("telemetry",{}).get("players",[]),1)
         for t in p["break_times"]])

  # One row per player per match; full event timestamps are in companion CSVs.
  fields=("returns","converted","contacts","castle_hits","blast_hits","smashes","spins",
          "remote_blasts","healed",*DAMAGE)
  write("match_analytics.csv",["Match","Phase","Seconds","Side","Main","Sub1","Sub2","Opponent main",
        "Opponent sub1","Opponent sub2","Result","HP remaining fraction","Break count","Break seconds",
        *fields,"Sub1 uses","Sub2 uses","Main uses",*["Score "+k for k in CAUSES]],
        [[r["id"],r["phase"],r["seconds"],side,*summary["teams"][r[key]],*summary["teams"][r[other]],
          "win" if r["winner"]==side else "draw" if r["winner"] is None else "loss",r[f"hp{side}"],
          len(p["break_times"]),p["break_ticks"]/60,*[p.get(k) for k in fields],
          *p["skills"],*[p["causes"].get(k,0) for k in CAUSES]]
         for r in summary["matches"] for side,key,other in ((1,"left","right"),(2,"right","left"))
         for p in r.get("telemetry",{}).get("players",[])[side-1:side]])
