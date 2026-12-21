"""Local ranking schedule, persistence, UI state and headless worker tests."""
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from smash_demo.client.app import ranking_engine as e
from smash_demo.client.app.ranking import RankingSession
from smash_demo.client.app.ranking_worker import run
from smash_demo.client.app.state import ClientAppState, menu_choices


def fake_match(job):
  # Test the real worker/journal/aggregation without running 1512 full matches.
  return {**job,"winner":1 if job["seed"]%2 else 2,"hp1":.75,"hp2":.5,"seconds":30,"hits":12}


class RankingTests(unittest.TestCase):
  def setUp(self):
    self.tmp=tempfile.TemporaryDirectory()
    self.addCleanup(self.tmp.cleanup)
    self.root=Path(self.tmp.name)

  def plan(self):
    q,used,rng=e.qualifier_plan()
    f=e.final_plan(e.selected_teams([fake_match(x) for x in q]),used,rng)
    return q,f

  def test_schedule_and_quick_subset(self):
    q,f=self.plan()
    self.assertEqual((len(e.TEAMS),len(q),len(f)),(252,1008,504))
    for jobs,count,teams in ((q,4,252),(f,8,63),(e.quick_plan(f),3,63)):
      l=Counter(j["left"] for j in jobs)
      r=Counter(j["right"] for j in jobs)
      self.assertEqual(l,r)
      self.assertEqual(len(l),teams)
      self.assertEqual(set(l.values()),{count})
    quick=e.quick_plan(f)
    by_id={j["id"]:j for j in f}
    self.assertEqual(len(quick),189)
    self.assertTrue(all(j==by_id[j["id"]] for j in quick))
    self.assertEqual(len({tuple(sorted((j["left"],j["right"]))) for j in q+f}),1512)

  def test_roster_expansion(self):
    from math import comb
    for n in (10,12,16):
      mains,teams,groups,finalists,rounds,totals=e.roster_spec([f"Character {i}" for i in range(n)])
      self.assertEqual(len(teams),n*comb(n-1,2))
      self.assertEqual(totals["precise"],4*len(teams)+7*n*(n-1))
      self.assertEqual(totals["quick"],21*n)
      with patch.multiple(e,MAINS=mains,TEAMS=teams,GROUPS=groups,
                          FINALISTS_PER_MAIN=finalists,QUICK_ROUNDS=rounds,TOTALS=totals,
                          FINALIST_COUNT=n*finalists,QUICK_COUNT=totals["quick"]):
        q,f=self.plan()
        quick=e.quick_plan(f)
        self.assertEqual(len(q)+len(f),totals["precise"])
        self.assertEqual(len(quick),totals["quick"])
        self.assertEqual(len({tuple(sorted((j["left"],j["right"]))) for j in q+f}),totals["precise"])
        for schedule,count,num in ((q,4,len(teams)),(f,n-1,n*7),(quick,3,n*7)):
          l=Counter(j["left"] for j in schedule)
          self.assertEqual(l,Counter(j["right"] for j in schedule))
          self.assertEqual(len(l),num)
          self.assertEqual(set(l.values()),{count})

  def test_observed_metrics(self):
    from smash_demo.client.app.ranking_metrics import analytics,new_metrics
    a,b=new_metrics(),new_metrics()
    a.update(break_times=[5.2,10.],break_ticks=180,returns=20,converted=5,castle_hits=5,
             skills=[2,3,1],causes={"smash":2,"break":3})
    b.update(break_times=[18.],break_ticks=60,castle_hits=1,causes={"spin":1},castle_hp=12.)
    teams=e.TEAMS
    r={"left":0,"right":len(e.GROUPS[e.MAINS[0]]),"winner":1,"seconds":30.,"telemetry":{"players":[a,b]}}
    v={row["id"]:row for row in analytics([r],teams)["team"]}[0]
    self.assertEqual(v["wins"]["hist"],[1,0,0,0,0,0])
    self.assertEqual(v["self_breaks"],2)
    self.assertEqual(v["self_break_rate"],100)
    self.assertEqual(v["self_break_time"],10)
    self.assertEqual(v["self_conversion"],25)
    self.assertEqual(v["opp_castle_hp"],12)
    self.assertEqual(v["causes"]["break"],3)
    self.assertEqual(v["against"]["spin"],1)
    del r["telemetry"]
    self.assertNotIn("self_break_rate",analytics([r],teams)["team"][0])

  def test_real_physics_is_deterministic(self):
    q,_,_=e.qualifier_plan()
    with patch.object(e,"CAP_TICKS",90):
      r=e.simulate(q[0])
      self.assertEqual(r,e.simulate(q[0]))
      self.assertEqual(r["seconds"],1.5)

  def test_first_run_gate_menu_and_history(self):
    session=RankingSession(self.root)
    self.assertFalse(session.precise)
    self.assertIsNone(session.summary)
    with patch.object(session,"_launch") as launch:
      session.start("quick")
      launch.assert_not_called()
      session.start("precise")
      launch.assert_called_once()
      folder=launch.call_args.args[0]
    self.assertTrue((folder/"run.json").exists())
    self.assertEqual(menu_choices(ClientAppState(),True)[-1],"ランキング")
    # Pause before any work, then resume the exact same folder.
    (folder/"stop").touch()
    run(folder,workers=2,runner=fake_match)
    self.assertEqual(e.read_json(folder/"status.json")["state"],"paused")
    (folder/"stop").unlink()
    run(folder,workers=2,runner=fake_match)
    data=e.read_json(folder/"summary.json")
    self.assertEqual(len(data["matches"]),1512)
    self.assertEqual(len(data["finals"]),63)
    self.assertEqual(len(data["qualifiers"]),252)
    self.assertTrue(all((folder/f"{n}.csv").exists() for n in
                         ("matches","roles","matchups","qualifiers","finals","analytics","scoring_events","break_events","match_analytics")))
    reopened=RankingSession(self.root)
    self.assertEqual(reopened.precise,folder.name)
    self.assertEqual(reopened.summary["meta"]["mode"],"precise")
    with patch.object(reopened,"_launch") as launch:
      reopened.start("quick")
      quick_folder=launch.call_args.args[0]
    self.assertNotEqual(folder,quick_folder)
    self.assertEqual(e.read_json(quick_folder/"run.json")["baseline"],folder.name)
    self.assertEqual(e.read_json(quick_folder/"fixtures.json"),
                     e.quick_plan(e.read_json(folder/"fixtures.json")))
    run(quick_folder,workers=2,runner=fake_match)
    reopened=RankingSession(self.root)
    self.assertEqual(reopened.summary["meta"]["mode"],"quick")
    self.assertEqual(len(reopened.summary["matches"]),189)
    self.assertEqual(len(reopened.history),2)
    self.assertEqual(reopened.summary["qualifiers"],[])
    baseline=reopened.summary["meta"]["baseline_rates"]
    self.assertEqual(len(baseline),63)
    for row in reopened.summary["finals"]:
      self.assertAlmostEqual(row["rate"],baseline[str(row["team"])])
    reopened.select(folder.name)
    self.assertEqual(len(reopened.summary["qualifiers"]),252)
    reopened.set_tab("history")
    self.assertEqual(len(reopened.rows()),2)
    app=SimpleNamespace()
    reopened.activate("back",app)
    self.assertEqual(app.state,"title")

  def test_dashboard_empty_controls_and_data_views(self):
    from unittest.mock import Mock
    from smash_demo.client.presentation.ui.ranking import draw_ranking
    from smash_demo.client.app.ranking import TABS
    session=RankingSession(self.root)
    app=SimpleNamespace(ranking=session)
    pg=Mock()
    screen=Mock()
    img=Mock()
    img.get_width.return_value=10
    img.get_height.return_value=15
    font=Mock()
    font.render.return_value=img
    assets=SimpleNamespace(font_s=font,font_m=font,font_l=font,use_jp=True)
    draw_ranking(pg,screen,None,app,assets,None)
    with patch.object(session,"start") as start:
      session.click(1050,40,app)
      start.assert_not_called()
      session.click(800,40,app)
      start.assert_called_once_with("precise")
    q,f=self.plan()
    meta={"mode":"precise","date":"2026-12-21T12:00:00","fingerprint":session.code}
    session.summary=e.summarize(meta,[fake_match(x) for x in q+f])
    for tab in TABS:
      session.set_tab(tab)
      draw_ranking(pg,screen,None,app,assets,None)
      if tab in ("roles","matchup"):
        session.role_phase="qualifier"
        draw_ranking(pg,screen,None,app,assets,None)
    session.set_tab("finals")
    session.activate("filter_main",app)
    session.activate("pick:"+e.MAINS[0],app)
    self.assertTrue(session.rows())
    self.assertTrue(all(e.TEAMS[r["team"]][0]==e.MAINS[0] for r in session.rows()))
    session.activate("filter_sort",app)
    session.activate("pick:mean_win",app)
    session.activate("team:"+str(session.rows()[0]["team"]),app)
    draw_ranking(pg,screen,None,app,assets,None)
    session.activate("detail_log",app)
    session.activate("match:"+session.rows()[0]["id"],app)
    draw_ranking(pg,screen,None,app,assets,None)
    session.set_tab("analytics")
    from smash_demo.client.app.ranking import ANALYSIS_VIEWS
    for scope in ("team","main","sub"):
      session.analysis_scope=scope
      for view in ANALYSIS_VIEWS:
        session.analysis_view=view
        draw_ranking(pg,screen,None,app,assets,None)
    session.activate("filter_view",app)
    draw_ranking(pg,screen,None,app,assets,None)
    session.activate("filter_cancel",app)
    meta={**meta,"mode":"quick","baseline":"precise-test"}
    session.summary=e.summarize(meta,[fake_match(x) for x in e.quick_plan(f)])
    for tab in TABS:
      session.set_tab(tab)
      draw_ranking(pg,screen,None,app,assets,None)

  def test_changed_logic_rejects_resume(self):
    session=RankingSession(self.root)
    with patch.object(session,"_launch") as launch:
      session.start("precise")
      folder=launch.call_args.args[0]
    data=e.read_json(folder/"run.json")
    data["fingerprint"]="other-version"
    e.write_json(folder/"run.json",data)
    with self.assertRaisesRegex(ValueError,"Game code changed"):
      run(folder,workers=1,runner=fake_match)


if __name__=="__main__":
  unittest.main()
