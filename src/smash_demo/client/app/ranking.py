"""Client-only state and subprocess lifecycle for the ranking dashboard."""
from datetime import datetime
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid

from .ranking_engine import (SCHEMA, TEAMS, TOTALS, aggregate, fingerprint, quick_plan,
                             read_json, write_json)

DEFAULT_ROOT=Path(__file__).resolve().parents[4]/".local"/"rankings"
TABS=("finals","qualifiers","roles","matchup","matches","history")
PAGE_SIZE=12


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
    self.quick=None
    self.pending=None
    self.error=""
    self.tab="finals"
    self.page=0
    self.focus=0
    self.role_phase="final"
    self.last_poll=0.
    self.code=fingerprint()
    self.refresh()

  def refresh(self,select=None):
    """Read all run headers, but load a full summary only when selected."""
    self.history=[]
    self.precise=self.quick=self.pending=None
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
            "baseline":meta.get("baseline"),"complete":complete})
          if complete and meta["mode"]=="precise" and self.precise is None:
            # Do not enable quick on obsolete rosters or corrupt fixtures.
            if meta["teams"]==[list(t) for t in TEAMS]:
              try:
                quick_plan(read_json(folder/"fixtures.json"))
                self.precise=folder.name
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
      self.summary=data
      self.selected=run_id
      self.page=0
      self.role_phase="final"
    except (OSError,ValueError,KeyError,TypeError) as exc:
      self.error=str(exc)

  @property
  def busy(self):
    return self.process is not None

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
                  "done":self.status.get("done",0),"total":TOTALS[meta["mode"]],
                  "elapsed":self.status.get("elapsed",0),"baseline":meta.get("baseline"),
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
      if baseline:
        jobs=quick_plan(read_json(self.root/baseline/"fixtures.json"))
        precise=read_json(self.root/baseline/"summary.json")
        ids={j["id"] for j in jobs}
        stats=aggregate(r for r in precise["matches"] if r["id"] in ids)
        if len(stats)!=63 or any(sum(v[:3])!=6 for v in stats.values()):
          raise ValueError("Saved precise match results are incomplete")
        # The same six fixtures, not all sixteen: unchanged rules show
        # zero difference rather than sampling noise.
        baseline_rates={str(i):100*(v[0]+.5*v[2])/sum(v[:3]) for i,v in stats.items()}
      now=datetime.now().astimezone()
      run_id=now.strftime("%Y%m%d-%H%M%S-%f")+"-"+mode+"-"+uuid.uuid4().hex[:6]
      folder=self.root/run_id
      folder.mkdir(parents=True)
      meta={"schema":SCHEMA,"id":run_id,"date":now.isoformat(timespec="seconds"),
            "mode":mode,"baseline":baseline,"baseline_rates":baseline_rates,"fingerprint":self.code,
            "teams":[list(t) for t in TEAMS]}
      write_json(folder/"run.json",meta)
      if jobs is not None:
        write_json(folder/"fixtures.json",jobs)
      write_json(folder/"status.json",{"state":"paused","done":0,"total":TOTALS[mode],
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

  def rows(self):
    if self.tab=="history":
      return self.history
    if not self.summary:
      return []
    if self.tab=="matches":
      return self.summary["matches"]
    if self.tab in ("finals","qualifiers"):
      return self.summary[self.tab]
    return []

  @property
  def pages(self):
    return max(1,(len(self.rows())+PAGE_SIZE-1)//PAGE_SIZE)

  def page_by(self,direction):
    self.page=max(0,min(self.pages-1,self.page+direction))

  def controls(self):
    """Shared logical canvas rectangles: click, keyboard and controller."""
    out=[
      ("precise", (760,22,198,49),not self.busy),
      ("quick", (971,22,197,49),not self.busy and bool(self.precise)),
      ("pause", (1002,88,166,35),(self.busy and self.status.get("state")!="stopping") or (not self.busy and bool(self.pending))),
      ("view_precise",(32,160,148,38),bool(self.precise)),
      ("view_quick",(188,160,148,38),bool(self.quick)),
    ]
    for i,tab in enumerate(TABS):
      out.append(("tab_"+tab,(32+i*189,217,181,38),True))
    if self.tab in ("roles","matchup") and self.summary and self.summary["qualifiers"]:
      out.append(("phase",(940,270,228,34),True))
    if self.tab=="history":
      for i,row in enumerate(self.rows()[self.page*PAGE_SIZE:(self.page+1)*PAGE_SIZE]):
        if row["complete"]:
          out.append(("history:"+row["id"],(35,316+i*26,1130,25),True))
    out.extend([("prev",(815,665,85,35),self.page>0),
                ("next",(909,665,85,35),self.page+1<self.pages),
                ("back",(1011,665,157,35),True)])
    return out

  def focus_by(self,direction):
    options=[i for i,(_,_,enabled) in enumerate(self.controls()) if enabled]
    if not options:
      return
    pos=options.index(self.focus) if self.focus in options else (-1 if direction>0 else 0)
    self.focus=options[(pos+direction)%len(options)]

  def activate(self,action,app):
    if action in ("precise","quick"):
      self.start(action)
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
    elif action=="phase":
      self.role_phase="qualifier" if self.role_phase=="final" else "final"
    elif action.startswith("history:"):
      self.select(action.split(":",1)[1])
      self.set_tab("finals")
    elif action=="prev":
      self.page_by(-1)
    elif action=="next":
      self.page_by(1)
    elif action=="back":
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
