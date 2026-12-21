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
    self.assertEqual((len(e.TEAMS),len(q),len(f)),(len(e.TEAMS),e.QUALIFIER_COUNT,e.FINAL_COUNT))
    for jobs,count,teams in ((q,4,len(e.TEAMS)),(f,len(e.MAINS)-1,e.FINALIST_COUNT),(e.quick_plan(f),e.QUICK_ROUNDS,e.FINALIST_COUNT)):
      l=Counter(j["left"] for j in jobs)
      r=Counter(j["right"] for j in jobs)
      self.assertEqual(l,r)
      self.assertEqual(len(l),teams)
      self.assertEqual(set(l.values()),{count})
    quick=e.quick_plan(f)
    by_id={j["id"]:j for j in f}
    self.assertEqual(len(quick),e.QUICK_COUNT)
    self.assertTrue(all(j==by_id[j["id"]] for j in quick))
    self.assertEqual(len({tuple(sorted((j["left"],j["right"]))) for j in q+f}),e.TOTALS["precise"])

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

  def test_multiplier_repeated_fixtures_and_baseline(self):
    # Full persistence path with synthetic outcomes (real worker and selection).
    session=RankingSession(self.root)
    session.repeats=2
    with patch.object(session,"_launch") as launch:
      session.start("precise")
      folder=launch.call_args.args[0]
    self.assertEqual(e.read_json(folder/"run.json")["repeats"],2)
    self.assertEqual(e.read_json(folder/"status.json")["total"],2*e.TOTALS["precise"])
    (folder/"stop").touch()
    run(folder,workers=2,runner=fake_match)
    self.assertEqual(e.read_json(folder/"status.json")["state"],"paused")
    self.assertEqual(len(e.read_json(folder/"fixtures.json")),2*e.QUALIFIER_COUNT)
    (folder/"stop").unlink()
    run(folder,workers=2,runner=fake_match)
    data=e.read_json(folder/"summary.json")
    matches=data["matches"]
    self.assertEqual(len(matches),2*e.TOTALS["precise"])
    self.assertEqual(len({r["id"] for r in matches}),2*e.TOTALS["precise"])
    self.assertEqual(len({r["seed"] for r in matches}),2*e.TOTALS["precise"])
    self.assertTrue(all(r["games"]==16 for r in data["qualifiers"]))
    self.assertTrue(all(r["games"]==4*(len(e.MAINS)-1) for r in data["finals"]))
    exact=e.read_json(folder/"fixtures.json")
    for phase in ("qualifier","final"):
      originals=[r for r in exact if r["phase"]==phase and not r.get("repeat")]
      extras=[r for r in exact if r["phase"]==phase and r.get("repeat")==1]
      self.assertEqual([(r["left"],r["right"]) for r in originals],[(r["left"],r["right"]) for r in extras])
      self.assertEqual(Counter(r["left"] for r in extras),Counter(r["right"] for r in extras))
    reopened=RankingSession(self.root)
    self.assertEqual(reopened.precise_repeats,2)
    reopened.repeats=5
    self.assertEqual(reopened.quick_repeats,2)
    with patch.object(reopened,"_launch") as launch:
      reopened.start("quick")
      quick=launch.call_args.args[0]
    self.assertEqual(e.read_json(quick/"status.json")["total"],2*e.QUICK_COUNT)
    self.assertEqual(e.read_json(quick/"fixtures.json"),e.quick_plan(exact,2))
    run(quick,workers=2,runner=fake_match)
    saved=e.read_json(quick/"summary.json")
    self.assertEqual(len(saved["matches"]),2*e.QUICK_COUNT)
    self.assertTrue(all(r["games"]==12 for r in saved["finals"]))
    self.assertTrue(all(r["rate"]==saved["meta"]["baseline_rates"][str(r["team"])] for r in saved["finals"]))
    # Standard quick remains the original single-trial subset.
    self.assertEqual(len(e.quick_plan(exact)),e.QUICK_COUNT)

  def test_character_profile_search_click_and_keyboard(self):
    from unittest.mock import Mock
    from smash_demo.client.app.scenes.keyboard import handle_keydown
    q,f=self.plan()
    session=RankingSession(self.root)
    session.summary=e.summarize({"mode":"precise","date":"2026-12-21T12:00:00","fingerprint":session.code},
                                [fake_match(j) for j in q+f])
    app=SimpleNamespace(state="ranking",ranking=session)
    session.set_tab("roles")
    session.role_phase="qualifier"
    # Clicking the actual character row and searching a partial name share the detail.
    session.page=next(i//9 for i,r in enumerate(session.summary["qualifier_roles"]["main"]) if r["character"]=="Grim Reaper")
    action,box,_=next(c for c in session.controls() if c[0]=="character:main:Grim Reaper")
    x,y,w,h=box
    session.click(x+10,y+10,app)
    self.assertEqual((session.character,session.character_role,session.role_phase),("Grim Reaper","main","qualifier"))
    profile=session.profile()
    self.assertEqual(sum(r["games"] for r in profile["opponents"]["main"]),profile["overview"]["games"])
    self.assertEqual(len(profile["builds"]),len(e.GROUPS["Grim Reaper"]))
    self.assertTrue(all(session.summary["teams"][r["team"]][0]=="Grim Reaper" for r in profile["builds"]))
    session.activate("search",app)
    # Input WASD characters, whitespace and case-insensitive partial search.
    pg=SimpleNamespace(K_ESCAPE=1,K_BACKSPACE=2,K_RETURN=3,K_KP_ENTER=4,K_LEFT=5,K_RIGHT=6,
                       K_UP=7,K_DOWN=8,K_TAB=9,KMOD_CTRL=64)
    with patch("smash_demo.client.app.scenes.keyboard._ensure_key_config"):
      for char in "GRIM re":
        handle_keydown(app,SimpleNamespace(key=99,mod=0,unicode=char),pg,Mock(),Mock(),True)
      self.assertEqual(session.search_matches(),["Grim Reaper"])
      handle_keydown(app,SimpleNamespace(key=pg.K_RETURN,mod=0,unicode=""),pg,Mock(),Mock(),True)
    self.assertEqual((session.character,session.character_role,session.role_phase),("Grim Reaper","main","qualifier"))
    self.assertEqual(session.profile(),profile)
    session.activate("character_role",app)
    self.assertEqual(session.character_role,"sub")
    self.assertTrue(all("Grim Reaper" in session.summary["teams"][r["team"]][1:] for r in session.profile()["builds"]))
    session.activate("character_view:builds",app)
    self.assertGreater(session.pages,1)
    team=session.character_rows()[0]["team"]
    session.activate("character_team:"+str(team),app)
    self.assertEqual((session.tab,session.detail_team),("analytics",team))
    self.assertEqual(session.role_phase,"qualifier")
    session.activate("detail_back",app)
    self.assertEqual((session.tab,session.character,session.character_view),("roles","Grim Reaper","builds"))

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
    self.assertEqual(len(data["matches"]),e.TOTALS["precise"])
    self.assertEqual(len(data["finals"]),e.FINALIST_COUNT)
    self.assertEqual(len(data["qualifiers"]),len(e.TEAMS))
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
    self.assertEqual(len(reopened.summary["matches"]),e.QUICK_COUNT)
    self.assertEqual(len(reopened.history),2)
    self.assertEqual(reopened.summary["qualifiers"],[])
    baseline=reopened.summary["meta"]["baseline_rates"]
    self.assertEqual(len(baseline),e.FINALIST_COUNT)
    for row in reopened.summary["finals"]:
      self.assertAlmostEqual(row["rate"],baseline[str(row["team"])])
    reopened.select(folder.name)
    self.assertEqual(len(reopened.summary["qualifiers"]),len(e.TEAMS))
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
    session.set_tab("roles")
    session.activate("character:main:"+e.MAINS[0],app)
    for role in ("main","sub"):
      session.character_role=role
      for view in ("opponents","builds","allies","stats"):
        session.character_view=view
        draw_ranking(pg,screen,None,app,assets,None)
    session.activate("search",app)
    session.search_edit("sp")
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
