"""Character-centric views derived exclusively from a selected saved run."""
from collections import defaultdict
from .ranking_engine import _record, _stat, _values


def character_profile(summary: dict, name: str, role: str, phase: str) -> dict:
  key="qualifier_roles" if phase=="qualifier" else "roles"
  overview=next((r for r in summary[key][role] if r["character"]==name),None)
  teams=summary["teams"]
  rankings=summary["qualifiers" if phase=="qualifier" else "finals"]
  def has(team):
    return name==team[0] if role=="main" else name in team[1:]
  builds=sorted((r for r in rankings if has(teams[r["team"]])),
                key=lambda r:(-r["rate"],-r["hp_diff"],r["team"]))
  opponents={r:defaultdict(_stat) for r in ("main","sub")}
  allies=defaultdict(_stat)
  for row in summary["matches"]:
    if row["phase"]!=phase:
      continue
    for side,k,other in ((1,"left","right"),(2,"right","left")):
      own,enemy=teams[row[k]],teams[row[other]]
      # Same-role mirrors are excluded just as in the role rankings.
      if not has(own) or has(enemy):
        continue
      _record(opponents["main"][enemy[0]],row,side)
      for sub in enemy[1:]:
        _record(opponents["sub"][sub],row,side)
      if role=="sub":
        _record(allies[("main",own[0])],row,side)
      for sub in own[1:]:
        if sub!=name:
          _record(allies[("sub",sub)],row,side)
  def ordered(rows):
    return sorted(rows,key=lambda r:(-r["rate"],-r["hp_diff"],r["name"]))
  return {
      "overview":overview,"builds":builds,
      "opponents":{r:ordered([{"name":n,**_values(v)} for n,v in stats.items()])
                   for r,stats in opponents.items()},
      "allies":ordered([{"role":r,"name":n,**_values(v)} for (r,n),v in allies.items()])
  }
