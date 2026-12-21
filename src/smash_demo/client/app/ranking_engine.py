"""Local-only tournament fixtures, real EX simulation and analytics.

No pygame or networking: workers run the same 60 Hz Player/Ball updates.
"""
from collections import Counter, defaultdict
from itertools import combinations
import csv
import hashlib
import json
from pathlib import Path
import random
import time

from smash_demo.shared.rules.characters import CHARACTERS
from smash_demo.shared.simulation import determine_winner
from .ranking_metrics import ObservedBall, ObservedPlayer, analytics, export_analytics

SCHEMA = 1
SEED = 20261221
CAP_TICKS = 14400
def roster_spec(characters):
  """Derive all counts and teams from the live registered character list."""
  mains=tuple(characters)
  if len(set(mains))!=len(mains) or len(mains)<5:
    raise ValueError("Ranking requires at least five distinct characters")
  teams=tuple((m,*s) for m in mains
              for s in combinations((n for n in mains if n!=m),2))
  groups={m:[i for i,t in enumerate(teams) if t[0]==m] for m in mains}
  finalists=min(7,len(next(iter(groups.values()))))
  quick_rounds=min(3,(len(mains)-1)//2)
  totals={"precise":len(teams)*4+len(mains)*(len(mains)-1)*finalists,
          "quick":len(mains)*quick_rounds*finalists}
  return mains,teams,groups,finalists,quick_rounds,totals


MAINS,TEAMS,GROUPS,FINALISTS_PER_MAIN,QUICK_ROUNDS,TOTALS = roster_spec(CHARACTERS)
QUALIFIER_COUNT = len(TEAMS)*4
FINAL_COUNT = TOTALS["precise"]-QUALIFIER_COUNT
QUICK_COUNT = TOTALS["quick"]
FINALIST_COUNT = len(MAINS)*FINALISTS_PER_MAIN
QUICK_GAMES = QUICK_ROUNDS*2
REPEAT_OPTIONS = (1,2,3,5,10)


def fingerprint() -> str:
  """Prevent resuming a partially recorded run with changed simulation code."""
  root = Path(__file__).resolve().parents[2]/"shared"
  digest = hashlib.sha256()
  for folder in ("rules", "simulation"):
    for p in sorted((root/folder).rglob("*.py")):
      digest.update(p.relative_to(root).as_posix().encode())
      digest.update(p.read_bytes())
  digest.update(Path(__file__).read_bytes())
  digest.update(Path(__file__).with_name("ranking_metrics.py").read_bytes())
  return digest.hexdigest()[:16]


def _pair(a,b):
  return tuple(sorted((a,b)))


def _jobs(pairs, phase):
  return [{"id": f"{phase}:{i}", "phase":phase, "left":a, "right":b,
           "seed":SEED+10000*(1 if phase=="qualifier" else 2)+i}
          for i,(a,b) in enumerate(pairs)]


def repeat_plan(jobs: list[dict], repeats: int) -> list[dict]:
  """Keep the original fixtures, adding independent seeded trials of each."""
  if repeats not in REPEAT_OPTIONS:
    raise ValueError("Invalid calculation multiplier")
  if repeats==1:
    return jobs
  count=len(jobs)
  result=list(jobs)
  for repeat in range(1,repeats):
    for job in jobs:
      phase,index=job["id"].split(":")
      result.append({**job,"id":f"{phase}:{int(index)+repeat*count}",
                     "seed":job["seed"]+repeat*1_000_000,"repeat":repeat})
  return result


def qualifier_plan() -> tuple[list[dict], set, random.Random]:
  rng = random.Random(SEED)
  used,pairs = set(),[]
  def add(a,b):
    k = _pair(a,b)
    if a==b or k in used:
      raise ValueError("Duplicate qualifier fixture")
    used.add(k)
    pairs.append((a,b))
  for ids in GROUPS.values():
    for _ in range(2):
      for __ in range(10000):
        p = rng.sample(ids,len(ids))
        q = list(zip(p,p[1:]+p[:1]))
        if not any(_pair(a,b) in used for a,b in q):
          break
      else:
        raise RuntimeError("Cannot construct qualifier fixtures")
      for a,b in q:
        add(a,b)
  order = rng.sample(MAINS,len(MAINS))
  for offset in (1,2):
    for i,m in enumerate(order):
      n = order[(i+offset)%len(order)]
      for a,b in zip(rng.sample(GROUPS[m],len(GROUPS[m])),
                     rng.sample(GROUPS[n],len(GROUPS[n]))):
        add(a,b)
  rng.shuffle(pairs)
  return _jobs(pairs,"qualifier"),used,rng


def _stat():
  return [0,0,0,0.,0.]


def _record(v,row,side):
  w=row["winner"]
  v[0 if w==side else 2 if w is None else 1]+=1
  v[3]+=row[f"hp{side}"]-row[f"hp{3-side}"]
  v[4]+=row["seconds"]


def aggregate(rows) -> dict:
  stats=defaultdict(_stat)
  for row in rows:
    _record(stats[row["left"]],row,1)
    _record(stats[row["right"]],row,2)
  return dict(stats)


def _score(v):
  return v[0]+v[2]*.5


def _values(v):
  n=sum(v[:3])
  return {"wins":v[0],"losses":v[1],"draws":v[2],"games":n,
          "rate":100*_score(v)/n if n else 0,
          "hp_diff":v[3]/n if n else 0,"seconds":v[4]/n if n else 0}


def selected_teams(rows,repeats=1) -> dict:
  s=aggregate(rows)
  if len(s)!=len(TEAMS) or any(sum(v[:3])!=8*repeats for v in s.values()):
    raise ValueError("Qualifier is incomplete")
  return {m:sorted(ids,key=lambda i:(-_score(s[i]),-s[i][3],i))[:FINALISTS_PER_MAIN]
          for m,ids in GROUPS.items()}


def final_plan(selected, used, rng) -> list[dict]:
  pairs=[]
  used=set(used)
  for ma,mb in combinations(MAINS,2):
    a,b=selected[ma],selected[mb]
    for orientation in range(2):
      for _ in range(10000):
        q=list(zip(rng.sample(a,FINALISTS_PER_MAIN),rng.sample(b,FINALISTS_PER_MAIN)))
        if not any(_pair(i,j) in used for i,j in q):
          break
      else:
        raise RuntimeError("Cannot construct finals fixtures")
      for i,j in q:
        used.add(_pair(i,j))
        pairs.append((i,j) if orientation==0 else (j,i))
  rng.shuffle(pairs)
  return _jobs(pairs,"final")


def quick_plan(precise_jobs: list[dict],repeats=1) -> list[dict]:
  """Use the saved finals' actual opponents and seeds, 3 home + 3 away."""
  if repeats not in REPEAT_OPTIONS:
    raise ValueError("Invalid calculation multiplier")
  index={m:i for i,m in enumerate(MAINS)}
  jobs=[]
  for job in precise_jobs:
    if job["phase"]!="final" or job.get("repeat",0)>=repeats:
      continue
    a,b=(index[TEAMS[job[k]][0]] for k in ("left","right"))
    if (b-a)%len(MAINS) in range(1,QUICK_ROUNDS+1):
      jobs.append(dict(job))
  left=Counter(j["left"] for j in jobs)
  right=Counter(j["right"] for j in jobs)
  if len(jobs)!=QUICK_COUNT*repeats or len(left)!=FINALIST_COUNT or left!=right or set(left.values())!={QUICK_ROUNDS*repeats}:
    raise ValueError("Saved precise fixtures are missing or incompatible")
  return jobs


def simulate(job: dict) -> dict:
  random.seed(job["seed"])
  p1,p2=(ObservedPlayer(pid,200 if pid==1 else 1000,350,None,{},[],None,True,
          [*TEAMS[i][1:],TEAMS[i][0]],enemy=None,seed=job["seed"]+pid)
          for pid,i in ((1,job["left"]),(2,job["right"])))
  p1.enemy,p2.enemy=p2,p1
  b=ObservedBall(None)
  dt=1/60
  u1,u2,ub=p1.update,p2.update,b.update
  winner=None
  b.players=(p1,p2)
  for f in range(CAP_TICKS):
    p1.metric_time=p2.metric_time=(f+1)*dt
    u1(dt,None,b)
    u2(dt,None,b)
    ub(dt,p1,p2)
    p1.metrics["break_ticks"]+=p1.is_broken
    p2.metrics["break_ticks"]+=p2.is_broken
    winner=determine_winner(p1,p2)
    if winner is not None:
      break
  return {**job,"winner":winner,"hp1":p1.hp/p1.max_hp if p1.max_hp else 0,"hp2":p2.hp/p2.max_hp if p2.max_hp else 0,
          "seconds":(f+1)/60,"hits":b.hit_count,
          "telemetry":{"version":1,"players":[p1.metrics,p2.metrics],"events":b.events}}


def _rank(stats, team=False):
  ordered=sorted(stats,key=lambda i:(-_score(stats[i])/sum(stats[i][:3]),
                              -stats[i][3]/sum(stats[i][:3]),i))
  result=[]
  prev=None
  rank=0
  for pos,i in enumerate(ordered,1):
    v=_values(stats[i])
    if v["rate"]!=prev:
      rank=pos
      prev=v["rate"]
    result.append({"rank":rank,("team" if team else "character"):i,**v})
  return result


def roles(rows):
  main,sub=defaultdict(_stat),defaultdict(_stat)
  for row in rows:
    for side,key,other in ((1,"left","right"),(2,"right","left")):
      own,opp=TEAMS[row[key]],TEAMS[row[other]]
      if own[0]!=opp[0]:
        _record(main[own[0]],row,side)
      for s in own[1:]:
        if s not in opp[1:]:
          _record(sub[s],row,side)
  return {"main":_rank(main),"sub":_rank(sub)}


def matchup(rows):
  stats=defaultdict(_stat)
  for row in rows:
    a,b=(TEAMS[row[k]][0] for k in ("left","right"))
    if a!=b:
      _record(stats[(a,b)],row,1)
      _record(stats[(b,a)],row,2)
  return {a:{b:_values(stats[(a,b)]) for b in MAINS if (a,b) in stats} for a in MAINS}


def summarize(meta,rows):
  q=[r for r in rows if r["phase"]=="qualifier"]
  f=[r for r in rows if r["phase"]=="final"]
  stats=aggregate(q)
  finalists=_rank(aggregate(f),team=True)
  rank_by_team={r["team"]:r["rank"] for r in finalists}
  qualifiers=[]
  for m,ids in GROUPS.items():
    group=_rank({i:stats[i] for i in ids if i in stats},team=True)
    for pos,r in enumerate(group,1):
      r["group_position"]=pos
      r["selected"]=r["team"] in rank_by_team
      r["final_rank"]=rank_by_team.get(r["team"])
    qualifiers.extend(group)
  return {"meta":meta,"teams":[list(t) for t in TEAMS],"finals":finalists,
          "qualifiers":qualifiers,"roles":roles(f),"qualifier_roles":roles(q),
          "matchup":matchup(f),"qualifier_matchup":matchup(q),
          "analytics":analytics(f,TEAMS),"qualifier_analytics":analytics(q,TEAMS),
          "matches":sorted(rows,key=lambda r:(r["phase"]!="qualifier",int(r["id"].split(":")[1]))),
          "metrics":{"games":len(rows),"seconds":sum(r["seconds"] for r in rows),
                     "avg_seconds":sum(r["seconds"] for r in rows)/max(1,len(rows)),
                     "hits":sum(r.get("hits",0) for r in rows),
                     "left_wins":sum(r["winner"]==1 for r in rows),
                     "right_wins":sum(r["winner"]==2 for r in rows),
                     "draws":sum(r["winner"] is None for r in rows)}}


def write_json(path,value):
  tmp=path.with_suffix(path.suffix+".tmp")
  tmp.write_text(json.dumps(value,ensure_ascii=False),encoding="utf-8")
  # Windows may briefly lock the destination while the dashboard polls it.
  for attempt in range(10):
    try:
      tmp.replace(path)
      break
    except PermissionError:
      if attempt==9:
        raise
      time.sleep(.02)


def read_json(path):
  return json.loads(path.read_text(encoding="utf-8"))


def export_csv(folder,summary):
  def write(name,header,rows):
    path=folder/name
    tmp=path.with_suffix(".tmp")
    with tmp.open("w",encoding="utf-8-sig",newline="") as f:
      w=csv.writer(f)
      w.writerow(header)
      w.writerows(rows)
    tmp.replace(path)
  fields=("wins","losses","draws","rate","hp_diff","seconds")
  for key in ("finals","qualifiers"):
    quals=key=="qualifiers"
    write(key+".csv",["Rank","Main","Sub1","Sub2",*fields,
          *(["Group position","Selected","Final rank"] if quals else [])],
          [[r["rank"],*TEAMS[r["team"]],*[r[k] for k in fields],
            *([r["group_position"],r["selected"],r["final_rank"]] if quals else [])]
           for r in summary[key]])
  write("roles.csv",["Phase","Role","Rank","Character",*fields],
        [[phase,role,r["rank"],r["character"],*[r[k] for k in fields]]
         for phase,key in (("final","roles"),("qualifier","qualifier_roles"))
         for role,rs in summary[key].items() for r in rs])
  write("matchups.csv",["Phase","Main","Opponent",*fields],
        [[phase,a,b,*[v[k] for k in fields]]
         for phase,key in (("final","matchup"),("qualifier","qualifier_matchup"))
         for a,rs in summary[key].items() for b,v in rs.items()])
  export_analytics(write,summary)
  write("matches.csv",["Phase","ID","Left main","Left sub1","Left sub2",
         "Right main","Right sub1","Right sub2","Seed","Winner","HP left","HP right","Seconds","Hits"],
        [[r["phase"],r["id"],*TEAMS[r["left"]],*TEAMS[r["right"]],
          r["seed"],r["winner"] or 0,r["hp1"],r["hp2"],r["seconds"],r.get("hits",0)]
         for r in summary["matches"]])
