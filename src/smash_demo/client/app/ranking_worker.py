"""A separate local Python process, with bounded parallel match workers."""
from concurrent.futures import ProcessPoolExecutor, wait, FIRST_COMPLETED
import json
import os
from pathlib import Path
import sys
import time

from .ranking_engine import (SCHEMA, TEAMS, TOTALS, export_csv, final_plan,
                             fingerprint, qualifier_plan, read_json, selected_teams, repeat_plan, REPEAT_OPTIONS,
                             simulate, summarize, write_json)


def load_journal(path):
  rows={}
  if not path.exists():
    return rows
  # A crash mid-write may leave an incomplete last line. Retain every
  # complete record and discard only the incomplete tail before continuing.
  with path.open("rb+") as f:
    for line in iter(f.readline,b""):
      if not line.endswith(b"\n"):
        f.seek(-len(line),1)
        f.truncate()
        break
      row=json.loads(line)
      if row["id"] in rows:
        raise ValueError("Duplicate match in saved journal")
      rows[row["id"]]=row
  return rows


def run(folder: Path, *, workers=None, runner=simulate):
  meta=read_json(folder/"run.json")
  if meta["schema"]!=SCHEMA or meta["teams"]!=[list(t) for t in TEAMS]:
    raise ValueError("Incompatible ranking data")
  if meta["fingerprint"]!=fingerprint():
    raise ValueError("Game code changed; start a new calculation")
  status_path=folder/"status.json"
  previous=read_json(status_path) if status_path.exists() else {}
  start=time.monotonic()
  elapsed=float(previous.get("elapsed",0))
  rows=load_journal(folder/"matches.jsonl")
  repeats=meta.get("repeats",1)
  if repeats not in REPEAT_OPTIONS:
    raise ValueError("Invalid calculation multiplier")
  total=TOTALS[meta["mode"]]*repeats
  stop=folder/"stop"
  workers=workers or max(1,min(12,(os.cpu_count() or 2)-1))
  def status(state,phase="",error=""):
    write_json(status_path,{"state":state,"done":len(rows),"total":total,"phase":phase,
                     "elapsed":elapsed+time.monotonic()-start,"workers":workers,"error":error})
  def play(jobs,pool,out):
    known={j["id"]:j for j in jobs}
    for id,row in rows.items():
      if id in known and any(row[k]!=v for k,v in known[id].items()):
        raise ValueError("Saved fixture does not match journal")
    remaining=iter(j for j in jobs if j["id"] not in rows)
    pending=set()
    phase=jobs[0]["phase"]
    def submit():
      if stop.exists():
        return
      j=next(remaining,None)
      if j is not None:
        pending.add(pool.submit(runner,j))
    for _ in range(workers):
      submit()
    status("running",phase)
    while pending:
      finished,pending_now=wait(pending,return_when=FIRST_COMPLETED)
      pending=pending_now
      for future in finished:
        row=future.result()
        out.write(json.dumps(row,separators=(",",":"))+"\n")
        out.flush()
        rows[row["id"]]=row
        submit()
      status("stopping" if stop.exists() else "running",phase)
    return all(j["id"] in rows for j in jobs)
  try:
    with ProcessPoolExecutor(max_workers=workers) as pool, (folder/"matches.jsonl").open("a",encoding="utf-8",buffering=1) as out:
      if meta["mode"]=="precise":
        base_q,used,rng=qualifier_plan()
        q=repeat_plan(base_q,repeats)
        write_json(folder/"fixtures.json",q)
        if not play(q,pool,out):
          status("paused","qualifier")
          return
        f=repeat_plan(final_plan(selected_teams([r for r in rows.values() if r["phase"]=="qualifier"],repeats),used,rng),repeats)
        jobs=q+f
        write_json(folder/"fixtures.json",jobs)
      else:
        f=read_json(folder/"fixtures.json")
        jobs=f
      if not play(f,pool,out):
        status("paused","final")
        return
    if len(rows)!=total or {j["id"] for j in jobs}!=set(rows):
      raise ValueError("Tournament is incomplete")
    meta["elapsed"]=elapsed+time.monotonic()-start
    summary=summarize(meta,list(rows.values()))
    export_csv(folder,summary)
    write_json(folder/"summary.json",summary)
    status("complete","final")
  except Exception as exc:
    status("error",error=f"{type(exc).__name__}: {exc}")
    raise


if __name__=="__main__":
  # Windows multiprocessing spawn imports this module without executing main.
  from multiprocessing import freeze_support
  freeze_support()
  run(Path(sys.argv[1]))
