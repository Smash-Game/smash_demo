"""Client-only state and subprocess lifecycle for the ranking dashboard."""
from datetime import datetime
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid

from .ranking_engine import (SCHEMA, TEAMS, TOTALS, FINALIST_COUNT, QUICK_GAMES, REPEAT_OPTIONS, aggregate, fingerprint, quick_plan,
                             read_json, write_json)
from .ranking_metrics import analytics
from .ranking_character import character_profile

DEFAULT_ROOT=Path(__file__).resolve().parents[4]/".local"/"rankings"
TABS=("finals","qualifiers","roles","matchup","analytics","matches","history")
ANALYSIS_VIEWS=("time","break","scoring","conceding","damage","skills")
SORT_KEYS=("rank","win_rate","fast_win","mean_win","self_break","opp_break","conversion","hp")
MATRIX_PAGE=9
PAGE_SIZE=12
CHARACTER_PAGE=8
SEARCH_PAGE=20
CHARACTER_VIEWS=("opponents","builds","allies","stats")


class RankingSession:
  def __init__(self,root=DEFAULT_ROOT):
    self.root=Path(root)
    self.process=None
    self.active=None
    self.status={}
    self.history=[]
    self.summary=None
    self.selected=None
    self.precise=None
    self.precise_repeats=1
    self.repeats=1
    self.quick=None
    self.pending=None
    self.error=""
    self.tab="finals"
    self.page=0
    self.focus=0
    self.role_phase="final"
    self.main_filter=self.sub_filter=None
    self.filter_open=None
    self.sort_key="rank"
    self.sort_reverse=False
    self.analysis_view="time"
    self.analysis_scope="team"
    self.character=None
    self.character_role="main"
    self.character_view="opponents"
    self.enemy_role="main"
    self.character_return=False
    self.search_query=""
    self._character_key=None
    self._character_profile={}
    self.detail_team=None
    self.detail_mode="matches"
    self.match_team=None
    self.detail_match=None
    self._cache_key=None
    self._cache_rows=[]
    self.last_poll=0.
    self.code=fingerprint()
    self.refresh()

  def refresh(self,select=None):
    """Read all run headers, but load a full summary only when selected."""
    self.history=[]
    self.precise=self.quick=self.pending=None
    self.precise_repeats=1
    try:
      self.root.mkdir(parents=True,exist_ok=True)
      for folder in sorted(self.root.iterdir(),reverse=True):
        if not folder.is_dir():
          continue
        try:
          meta=read_json(folder/"run.json")
          status=read_json(folder/"status.json")
          if meta["schema"]!=SCHEMA:
            continue
          complete=status["state"]=="complete" and (folder/"summary.json").is_file()
          self.history.append({"id":folder.name,"mode":meta["mode"],
            "date":meta["date"],"state":status["state"],"done":status["done"],
            "total":status["total"],"elapsed":status.get("elapsed",0),
            "baseline":meta.get("baseline"),"repeats":meta.get("repeats",1),"complete":complete})
          if complete and meta["mode"]=="precise" and self.precise is None:
            # Do not enable quick on obsolete rosters or corrupt fixtures.
            if meta["teams"]==[list(t) for t in TEAMS]:
              try:
                quick_plan(read_json(folder/"fixtures.json"),meta.get("repeats",1))
                self.precise=folder.name
                self.precise_repeats=meta.get("repeats",1)
              except (OSError,ValueError,KeyError,TypeError,IndexError):
                pass
          if complete and meta["mode"]=="quick" and self.quick is None:
            self.quick=folder.name
          if (not complete and self.pending is None and meta["fingerprint"]==self.code
              and (status["state"] in ("paused","error")
                   or time.time()-(folder/"status.json").stat().st_mtime>120)):
            self.pending=folder.name
        except (OSError,ValueError,KeyError,TypeError,IndexError) as exc:
          self.error=f"{folder.name}: {exc}"
      latest=next((r["id"] for r in self.history if r["complete"]),None)
      choice=select or self.selected or latest
      if choice:
        self.select(choice)
      else:
        self.summary=None
      if self.process is None:
        self.status=self._status(self.pending) if self.pending else {}
    except OSError as exc:
      self.error=str(exc)

  def _status(self,run_id):
    try:
      return read_json(self.root/run_id/"status.json")
    except (OSError,ValueError,TypeError):
      return {}

  def select(self,run_id):
    try:
      data=read_json(self.root/run_id/"summary.json")
      if data["meta"]["schema"]!=SCHEMA:
        raise ValueError("Incompatible ranking summary")
      # Old saved results are still viewable after a roster change. Win
      # times are derived from old logs; missing telemetry is not fabricated.
      if "analytics" not in data:
        data["analytics"]=analytics([r for r in data["matches"] if r["phase"]=="final"],data["teams"])
        data["qualifier_analytics"]=analytics([r for r in data["matches"] if r["phase"]=="qualifier"],data["teams"])
      self.summary=data
      self.selected=run_id
      self._cache_key=None
      self.detail_team=self.match_team=self.detail_match=None
      self.character=None
      self.character_return=False
      self._character_key=None
      self.main_filter=self.sub_filter=None
      self.filter_open=None
      self.page=0
      self.role_phase="final"
    except (OSError,ValueError,KeyError,TypeError) as exc:
      self.error=str(exc)

  @property
  def busy(self):
    return self.process is not None

  @property
  def quick_repeats(self):
    return min(self.repeats,self.precise_repeats)

  def _launch(self,folder):
    stop=folder/"stop"
    stop.unlink(missing_ok=True)
    env=os.environ.copy()
    src=str(Path(__file__).resolve().parents[3])
    env["PYTHONPATH"]=os.pathsep.join(filter(None,(src,env.get("PYTHONPATH"))))
    flags=getattr(subprocess,"CREATE_NO_WINDOW",0)
    with (folder/"worker.log").open("a",encoding="utf-8") as log:
      self.process=subprocess.Popen(
          [sys.executable,"-m","smash_demo.client.app.ranking_worker",str(folder.resolve())],
          env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=flags)
    self.active=folder.name
    self.status=self._status(self.active)
    self.last_poll=0.
    meta=read_json(folder/"run.json")
    self.history=[{"id":folder.name,"mode":meta["mode"],"date":meta["date"],
                  "state":self.status.get("state","running"),
                  "done":self.status.get("done",0),"total":TOTALS[meta["mode"]]*meta.get("repeats",1),
                  "elapsed":self.status.get("elapsed",0),"baseline":meta.get("baseline"),"repeats":meta.get("repeats",1),
                  "complete":False}]+[r for r in self.history if r["id"]!=folder.name]

  def start(self,mode):
    if self.busy or mode not in TOTALS or (mode=="quick" and not self.precise):
      return
    self.error=""
    try:
      # Fix the precise selection and fixture subset at launch; future
      # calculations cannot overwrite or silently reselect this baseline.
      jobs=None
      baseline_rates={}
      baseline=self.precise if mode=="quick" else None
      repeats=self.quick_repeats if baseline else self.repeats
      if baseline:
        jobs=quick_plan(read_json(self.root/baseline/"fixtures.json"),repeats)
        precise=read_json(self.root/baseline/"summary.json")
        ids={j["id"] for j in jobs}
        stats=aggregate(r for r in precise["matches"] if r["id"] in ids)
        if len(stats)!=FINALIST_COUNT or any(sum(v[:3])!=QUICK_GAMES*repeats for v in stats.values()):
          raise ValueError("Saved precise match results are incomplete")
        # The same six fixtures, not all sixteen: unchanged rules show
        # zero difference rather than sampling noise.
        baseline_rates={str(i):100*(v[0]+.5*v[2])/sum(v[:3]) for i,v in stats.items()}
      now=datetime.now().astimezone()
      run_id=now.strftime("%Y%m%d-%H%M%S-%f")+"-"+mode+"-"+uuid.uuid4().hex[:6]
      folder=self.root/run_id
      folder.mkdir(parents=True)
      meta={"schema":SCHEMA,"id":run_id,"date":now.isoformat(timespec="seconds"),
            "mode":mode,"baseline":baseline,"baseline_rates":baseline_rates,"fingerprint":self.code,"repeats":repeats,
            "teams":[list(t) for t in TEAMS]}
      write_json(folder/"run.json",meta)
      if jobs is not None:
        write_json(folder/"fixtures.json",jobs)
      write_json(folder/"status.json",{"state":"paused","done":0,"total":TOTALS[mode]*repeats,
                                         "elapsed":0,"phase":"","error":""})
      self._launch(folder)
    except (OSError,ValueError,KeyError,TypeError) as exc:
      self.error=str(exc)
      self.refresh()

  def pause(self):
    if self.busy and self.active:
      try:
        (self.root/self.active/"stop").touch()
        self.status["state"]="stopping"
      except OSError as exc:
        self.error=str(exc)

  def resume(self):
    if self.busy or not self.pending:
      return
    self.error=""
    try:
      self._launch(self.root/self.pending)
    except (OSError,ValueError) as exc:
      self.error=str(exc)

  def poll(self,force=False):
    if not self.busy or (not force and time.monotonic()-self.last_poll<.35):
      return
    self.last_poll=time.monotonic()
    progress=self._status(self.active)
    if progress:
      self.status=progress
      header=next((r for r in self.history if r["id"]==self.active),None)
      if header:
        header.update({k:progress[k] for k in ("state","done","total","elapsed") if k in progress})
    code=self.process.poll()
    if code is None:
      return
    run_id=self.active
    final=self.status
    self.process,self.active=None,None
    if code!=0:
      self.error=final.get("error") or f"Worker exited ({code}); see worker.log"
      if final.get("state") not in ("error","complete"):
        final={**final,"state":"error","error":self.error}
        try:
          write_json(self.root/run_id/"status.json",final)
        except OSError:
          pass
    complete=final.get("state")=="complete"
    self.refresh(select=run_id if complete else None)
    self.status=final
    if complete:
      self.tab="finals"

  def close(self):
    # Finish only the currently running handful of matches and persist them.
    if self.busy:
      self.pause()

  def set_tab(self,tab):
    self.tab=tab
    self.page=0
    self.role_phase="final"
    self.filter_open=None
    self.detail_team=self.detail_match=None
    self.character=None
    self.character_return=False
    self.match_team=None

  @property
  def names(self):
    return list(dict.fromkeys(t[0] for t in self.summary["teams"])) if self.summary else list(dict.fromkeys(t[0] for t in TEAMS))

  def open_character(self,name,role="main"):
    if not self.summary or name not in self.names or role not in ("main","sub"):
      return
    if self.tab=="qualifiers":
      self.role_phase="qualifier"
    elif self.tab not in ("roles","analytics","matchup"):
      self.role_phase="final"
    self.tab="roles"
    self.character=name
    self.character_role=role
    self.character_view="opponents"
    self.enemy_role="main"
    self.character_return=False
    self.detail_team=self.detail_match=None
    self.filter_open=None
    self.page=self.focus=0

  def profile(self):
    if not self.summary or not self.character:
      return {}
    key=(id(self.summary),self.character,self.character_role,self.role_phase)
    if key!=self._character_key:
      self._character_profile=character_profile(self.summary,self.character,self.character_role,self.role_phase)
      self._character_key=key
    return self._character_profile

  def character_rows(self):
    p=self.profile()
    if self.character_view=="opponents":
      return p.get("opponents",{}).get(self.enemy_role,[])
    if self.character_view in ("builds","allies"):
      return p.get(self.character_view,[])
    return []

  def search_matches(self):
    # Case-insensitive, whitespace-insensitive matching of English names.
    normalize=lambda n:"".join(n.casefold().split())
    q=normalize(self.search_query)
    return sorted((n for n in self.names if q in normalize(n)),
                  key=lambda n:(normalize(n)!=q,not normalize(n).startswith(q),n.casefold()))

  def search_edit(self,value):
    self.search_query=value[:60]
    self.filter_page=0
    self.focus=1 if self.search_matches() else 0

  def search_submit(self,app):
    matches=self.search_matches()
    if not matches:
      return
    controls=self.controls()
    # Enter selects the visible highlighted result, or the first match.
    action=controls[self.focus][0] if 0<=self.focus<len(controls) else ""
    name=action.split(":",1)[1] if action.startswith("search_result:") else matches[0]
    self.open_character(name)

  def analysis_data(self):
    if not self.summary:
      return {}
    key="qualifier_analytics" if self.role_phase=="qualifier" else "analytics"
    if key not in self.summary:
      # Unit-test previews and older result objects use the same fallback.
      phase="qualifier" if self.role_phase=="qualifier" else "final"
      self.summary[key]=analytics([r for r in self.summary["matches"] if r["phase"]==phase],self.summary["teams"])
    return self.summary[key]

  def _rank_analytics(self):
    phase="qualifier_analytics" if self.tab=="qualifiers" or (self.tab=="analytics" and self.role_phase=="qualifier") else "analytics"
    return self.summary.get(phase,{}).get("team",[]) if self.summary else []

  def _team_filter(self,team):
    t=self.summary["teams"][team]
    return (self.main_filter is None or t[0]==self.main_filter) and (self.sub_filter is None or self.sub_filter in t[1:])

  def _sort(self,rows):
    key=self.sort_key
    if key=="rank":
      return rows[::-1] if self.sort_reverse else rows
    def value(row):
      stats=row.get("analysis",row)
      w=stats.get("wins")
      if key=="win_rate":
        return row.get("rate",(100*(w.get("count",0)+.5*stats.get("draws",0))/max(1,stats.get("games",1))) if isinstance(w,dict) else 0)
      if key in ("fast_win","mean_win"):
        return w.get("min" if key=="fast_win" else "mean") if isinstance(w,dict) else None
      return {"self_break":stats.get("self_break_rate"),"opp_break":stats.get("opp_break_rate"),
              "conversion":stats.get("self_conversion"),"hp":row.get("hp_diff")}.get(key)
    # Missing measurements are always last, never silently ranked as zero.
    valid=[r for r in rows if value(r) is not None]
    missing=[r for r in rows if value(r) is None]
    ascending=key in ("fast_win","mean_win","self_break")
    valid.sort(key=value,reverse=(not ascending)!=self.sort_reverse)
    return valid+missing

  def rows(self):
    if self.tab=="history":
      return self.history
    if not self.summary:
      return []
    key=(id(self.summary),self.tab,self.role_phase,self.main_filter,self.sub_filter,
         self.sort_key,self.sort_reverse,self.analysis_scope,self.detail_team,self.match_team)
    if key==self._cache_key:
      return self._cache_rows
    rows=[]
    if self.tab=="matches":
      rows=[r for r in self.summary["matches"] if self.match_team is None
            or self.match_team in (r["left"],r["right"])]
    elif self.tab in ("finals","qualifiers"):
      by_id={r["id"]:r for r in self._rank_analytics()}
      rows=self._sort([{**r,"analysis":by_id.get(r["team"],{})} for r in self.summary[self.tab]
                       if self._team_filter(r["team"])])
    elif self.tab=="analytics":
      stats=self.analysis_data()
      if self.detail_team is not None:
        phase="qualifier" if self.role_phase=="qualifier" else "final"
        rows=[r for r in self.summary["matches"] if r["phase"]==phase
              and self.detail_team in (r["left"],r["right"])]
      else:
        rows=list(stats.get(self.analysis_scope,[]))
        if self.analysis_scope=="team":
          rows=[r for r in rows if self._team_filter(r["id"])]
          rankings=self.summary["qualifiers" if self.role_phase=="qualifier" else "finals"]
          hp={r["team"]:r["hp_diff"] for r in rankings}
          rows=[{**r,"hp_diff":hp.get(r["id"])} for r in rows]
        else:
          key_roles="qualifier_roles" if self.role_phase=="qualifier" else "roles"
          hp={r["character"]:r["hp_diff"] for r in self.summary[key_roles][self.analysis_scope]}
          rows=[{**r,"hp_diff":hp.get(r["id"])} for r in rows]
        rows=self._sort(rows)
    self._cache_key,self._cache_rows=key,rows
    return rows

  def opponent_stats(self):
    """Current team's empirical matchups grouped by enemy main."""
    groups={}
    for r in self.rows():
      side=1 if r["left"]==self.detail_team else 2
      opponent=self.summary["teams"][r["right" if side==1 else "left"]][0]
      g=groups.setdefault(opponent,{"name":opponent,"wins":0,"draws":0,"losses":0,"hp":0.,"time":0.})
      g["wins" if r["winner"]==side else "draws" if r["winner"] is None else "losses"]+=1
      g["hp"]+=r[f"hp{side}"]-r[f"hp{3-side}"]
      g["time"]+=r["seconds"]
    for g in groups.values():
      g["n"]=g["wins"]+g["losses"]+g["draws"]
      g["rate"]=100*(g["wins"]+.5*g["draws"])/g["n"]
    return sorted(groups.values(),key=lambda g:(-g["rate"],g["name"]))

  def match_events(self):
    row=next((r for r in self.summary["matches"] if r["id"]==self.detail_match),None) if self.summary else None
    if not row:
      return []
    tele=row.get("telemetry",{})
    events=list(tele.get("events",[]))
    for side,stats in enumerate(tele.get("players",[]),1):
      events.extend({"kind":"break","time":t,"target":side} for t in stats["break_times"])
    return sorted(events,key=lambda v:v["time"])

  @property
  def pages(self):
    if self.tab=="history":
      return max(1,(len(self.history)+PAGE_SIZE-1)//PAGE_SIZE)
    if not self.summary:
      return 1
    if self.tab=="roles" and self.character:
      return max(1,(len(self.character_rows())+CHARACTER_PAGE-1)//CHARACTER_PAGE)
    if self.tab=="roles":
      key="qualifier_roles" if self.role_phase=="qualifier" else "roles"
      n=max((len(v) for v in self.summary[key].values()),default=0)
      return max(1,(n+MATRIX_PAGE-1)//MATRIX_PAGE)
    if self.tab=="matchup":
      n=len(self.names)
      chunks=(n+MATRIX_PAGE-1)//MATRIX_PAGE
      return max(1,chunks**2)
    if self.tab=="analytics" and self.detail_team is not None:
      return max(1,((len(self.opponent_stats()) if self.detail_mode=="opponents" else len(self.rows()))+5)//6)
    if self.tab=="matches" and self.detail_match is not None:
      return max(1,(len(self.match_events())+PAGE_SIZE-1)//PAGE_SIZE)
    return max(1,(len(self.rows())+PAGE_SIZE-1)//PAGE_SIZE)

  def page_by(self,direction):
    if self.filter_open:
      size=SEARCH_PAGE if self.filter_open=="search" else 24
      self.filter_page=max(0,min((len(self.filter_options())-1)//size,self.filter_page+direction))
      self.focus=1
      return
    self.page=max(0,min(self.pages-1,self.page+direction))

  def controls(self):
    """Shared logical canvas rectangles: click, keyboard and controller."""
    out=[
      ("precise", (760,22,198,49),not self.busy),
      ("quick", (971,22,197,49),not self.busy and bool(self.precise)),
      ("repeat", (760,88,228,35),not self.busy),
      ("pause", (1002,88,166,35),(self.busy and self.status.get("state")!="stopping") or (not self.busy and bool(self.pending))),
      ("view_precise",(32,160,148,38),bool(self.precise)),
      ("view_quick",(188,160,148,38),bool(self.quick)),
    ]
    for i,tab in enumerate(TABS):
      width=1136//len(TABS)
      out.append(("tab_"+tab,(32+i*width,217,width-6,38),True))
    if self.tab in ("roles","matchup","analytics") and self.summary and self.summary["qualifiers"]:
      out.append(("phase",(940,264,228,28),True))
    if self.summary and self.tab=="roles":
      if self.character:
        out.append(("character_back",(32,264,113,34),True))
        out.append(("character_role",(453,264,125,34),True))
        for i,view in enumerate(CHARACTER_VIEWS):
          out.append(("character_view:"+view,(586+i*87,264,81,34),True))
        if self.character_view=="opponents":
          out.append(("enemy_role",(930,382,238,28),True))
        for i,row in enumerate(self.character_rows()[self.page*CHARACTER_PAGE:(self.page+1)*CHARACTER_PAGE]):
          if self.character_view=="builds":
            action="character_team:"+str(row["team"])
          elif self.character_view=="opponents":
            action=f"character:{self.enemy_role}:{row['name']}"
          else:
            action=f"character:{row['role']}:{row['name']}"
          out.append((action,(32,435+i*22,1136,22),True))
      else:
        key="qualifier_roles" if self.role_phase=="qualifier" else "roles"
        out.append(("search",(32,264,260,38),True))
        for n,role in enumerate(("main","sub")):
          for i,row in enumerate(self.summary[key][role][self.page*MATRIX_PAGE:(self.page+1)*MATRIX_PAGE]):
            out.append((f"character:{role}:{row['character']}",(36+n*574,350+i*28,552,26),True))
    if self.summary and self.tab in ("finals","qualifiers","analytics") and self.detail_team is None:
      offset=0
      if self.tab=="analytics":
        out.extend([("filter_view",(32,264,142,28),True),
                    ("scope",(182,264,108,28),True)])
        offset=265
      if self.tab!="analytics" or self.analysis_scope=="team":
        out.extend([("filter_main",(32+offset,264,155,28),True),
                    ("filter_sub",(195+offset,264,155,28),True)])
      out.extend([("filter_sort",(358+offset,264,140,28),True),
                  ("direction",(506+offset,264,57,28),True),
                  ("reset_filter",(571+offset,264,76,28),True)])
      if self.tab in ("finals","qualifiers") or self.analysis_scope=="team":
        for i,row in enumerate(self.rows()[self.page*PAGE_SIZE:(self.page+1)*PAGE_SIZE]):
          team=row["id"] if self.tab=="analytics" else row["team"]
          out.append(("team:"+str(team),(32,316+i*26,1136,25),True))
    if self.tab=="analytics" and self.detail_team is not None:
      out.extend([("detail_back",(32,270,120,34),True),
                  ("detail_log",(670,270,145,34),True),
                  ("detail_mode",(823,270,112,34),True)])
    if self.tab=="matches":
      if self.detail_match is not None:
        out.append(("match_back",(32,270,160,34),True))
      else:
        if self.match_team is not None:
          out.append(("unfilter_matches",(32,270,200,28),True))
        for i,row in enumerate(self.rows()[self.page*PAGE_SIZE:(self.page+1)*PAGE_SIZE]):
          out.append(("match:"+row["id"],(32,316+i*26,1136,25),True))
    if self.tab=="history":
      for i,row in enumerate(self.rows()[self.page*PAGE_SIZE:(self.page+1)*PAGE_SIZE]):
        if row["complete"]:
          out.append(("history:"+row["id"],(35,316+i*26,1130,25),True))
    if not (self.tab=="roles" and not self.character):
      out.append(("search",(540,665,207,35),bool(self.summary)))
    out.extend([("prev",(815,665,85,35),self.page>0),
                ("next",(909,665,85,35),self.page+1<self.pages),
                ("back",(1011,665,157,35),True)])
    if self.filter_open=="search":
      choices=self.search_matches()
      start=self.filter_page*SEARCH_PAGE
      out=[("filter_cancel",(886,140,190,36),True)]
      for i,name in enumerate(choices[start:start+SEARCH_PAGE]):
        out.append(("search_result:"+name,(124+(i%4)*241,272+(i//4)*52,228,43),True))
      out.extend([("filter_prev",(820,544,100,35),self.filter_page>0),
                  ("filter_next",(932,544,140,35),start+SEARCH_PAGE<len(choices))])
      return out
    if self.filter_open:
      choices=self.filter_options()
      # Modal menu uses a paged grid, supports arbitrary character counts.
      start=self.filter_page*24
      out=[("filter_cancel",(886,140,190,36),True)]
      for i,(value,label) in enumerate(choices[start:start+24]):
        out.append(("pick:"+value,(124+(i%4)*241,198+(i//4)*53,228,45),True))
      out.extend([("filter_prev",(820,544,100,35),self.filter_page>0),
                  ("filter_next",(932,544,140,35),start+24<len(choices))])
    return out

  def filter_options(self):
    if self.filter_open=="search":
      return [(n,n) for n in self.search_matches()]
    if self.filter_open in ("main","sub"):
      return [("__all__","All")]+[(n,n) for n in self.names]
    opts=ANALYSIS_VIEWS if self.filter_open=="view" else SORT_KEYS
    return [(n,n) for n in opts]

  def focus_by(self,direction):
    options=[i for i,(_,_,enabled) in enumerate(self.controls()) if enabled]
    if not options:
      return
    pos=options.index(self.focus) if self.focus in options else (-1 if direction>0 else 0)
    self.focus=options[(pos+direction)%len(options)]

  def activate(self,action,app):
    if action in ("precise","quick"):
      self.start(action)
    elif action=="repeat":
      self.repeats=REPEAT_OPTIONS[(REPEAT_OPTIONS.index(self.repeats)+1)%len(REPEAT_OPTIONS)]
    elif action=="pause":
      self.pause() if self.busy else self.resume()
    elif action.startswith("tab_"):
      self.set_tab(action[4:])
    elif action=="view_precise" and self.precise:
      self.select(self.precise)
    elif action=="view_quick" and self.quick:
      self.select(self.quick)
      if self.tab=="qualifiers":
        self.tab="finals"
    elif action=="search" and self.summary:
      self.filter_open="search"
      self.search_edit("")
    elif action.startswith("search_result:"):
      self.open_character(action.split(":",1)[1])
    elif action.startswith("character:"):
      _,role,name=action.split(":",2)
      self.open_character(name,role)
    elif action=="character_back":
      self.character=None
      self.character_return=False
      self.page=self.focus=0
    elif action=="character_role":
      self.character_role="main" if self.character_role=="sub" else "sub"
      self.page=0
    elif action.startswith("character_view:"):
      self.character_view=action.split(":",1)[1]
      self.page=0
    elif action=="enemy_role":
      self.enemy_role="sub" if self.enemy_role=="main" else "main"
      self.page=0
    elif action.startswith("character_team:"):
      self.character_return=True
      self.character_page=self.page
      self.tab="analytics"
      self.detail_team=int(action.split(":",1)[1])
      self.detail_mode="matches"
      self.page=self.focus=0
    elif action=="phase":
      self.role_phase="qualifier" if self.role_phase=="final" else "final"
      self.detail_team=None
      self.page=0
    elif action.startswith("filter_") and action[7:] in ("main","sub","sort","view"):
      self.filter_open=action[7:]
      self.filter_page=0
      self.focus=1
    elif action=="filter_cancel":
      self.filter_open=None
      self.focus=0
    elif action in ("filter_prev","filter_next"):
      self.filter_page+=1 if action=="filter_next" else -1
      self.focus=1
    elif action.startswith("pick:"):
      value=action[5:]
      if self.filter_open=="main": self.main_filter=None if value=="__all__" else value
      elif self.filter_open=="sub": self.sub_filter=None if value=="__all__" else value
      elif self.filter_open=="sort": self.sort_key=value
      elif self.filter_open=="view": self.analysis_view=value
      self.filter_open=None
      self.page=0
      self.focus=0
    elif action=="direction":
      self.sort_reverse=not self.sort_reverse
      self.page=0
    elif action=="reset_filter":
      self.main_filter=self.sub_filter=None
      self.sort_key="rank"
      self.sort_reverse=False
      self.page=0
    elif action=="scope":
      self.analysis_scope=("team","main","sub")[(("team","main","sub").index(self.analysis_scope)+1)%3]
      self.page=0
    elif action.startswith("team:"):
      from_qualifier=self.tab=="qualifiers" or self.tab=="analytics" and self.role_phase=="qualifier"
      self.tab="analytics"
      self.role_phase="qualifier" if from_qualifier else "final"
      self.detail_team=int(action[5:])
      self.detail_mode="matches"
      self.page=0
      self.focus=0
    elif action=="detail_back":
      self.detail_team=None
      if self.character_return:
        self.tab="roles"
        self.character_return=False
        self.page=self.character_page
      else:
        self.page=0
    elif action=="detail_mode":
      self.detail_mode="opponents" if self.detail_mode=="matches" else "matches"
      self.page=0
    elif action=="detail_log":
      self.match_team=self.detail_team
      self.detail_team=None
      self.tab="matches"
      self.page=0
    elif action=="unfilter_matches":
      self.match_team=None
      self.page=0
    elif action.startswith("match:"):
      self.detail_match=action[6:]
      self.page=0
      self.focus=0
    elif action=="match_back":
      self.detail_match=None
      self.page=0
    elif action.startswith("history:"):
      self.select(action.split(":",1)[1])
      self.set_tab("finals")
    elif action=="prev":
      self.page_by(-1)
    elif action=="next":
      self.page_by(1)
    elif action=="back":
      if self.filter_open:
        self.filter_open=None
        return
      if self.tab=="roles" and self.character:
        self.activate("character_back",app)
        return
      if self.tab=="analytics" and self.character_return and self.detail_team is not None:
        self.activate("detail_back",app)
        return
      app.state="title"
      app.menu_stage="mode"
      app.menu_cursor=4

  def confirm(self,app):
    controls=self.controls()
    if 0<=self.focus<len(controls) and controls[self.focus][2]:
      self.activate(controls[self.focus][0],app)

  def click(self,x,y,app):
    for i,(action,(l,t,w,h),enabled) in enumerate(self.controls()):
      if enabled and l<=x<l+w and t<=y<t+h:
        self.focus=i
        self.activate(action,app)
        break
