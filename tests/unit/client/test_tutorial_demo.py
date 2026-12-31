import random
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import pygame

from smash_demo.client.app.state import ClientAppState
from smash_demo.client.app.tutorial import LESSONS, start_tutorial, start_course, setup_attempt, tutorial_confirm, next_course_step, advance_tutorial, teaching_last_page
from smash_demo.client.app.tutorial_demo import build_demo, build_teaching_page
from smash_demo.client.app.tutorial_guides import exercise_count, preparation_pages
from smash_demo.client.input.controller import ControllerManager, KEYBOARD_DEVICE
from smash_demo.client.app.scenes.keyboard import handle_keydown
from smash_demo.client.app.scenes.controller import handle_controller_inputs
from smash_demo.client.presentation.theme import load_assets
from smash_demo.client.presentation.ui.tutorial import draw_tutorial
from smash_demo.client.presentation.ui import tutorial_demo as demo_ui
from smash_demo.client.app import runner


class TutorialDemoTests(unittest.TestCase):
  @classmethod
  def setUpClass(cls):
    pygame.init()

  def app_for(self, kind, character, variant):
    app = ClientAppState()
    assets = SimpleNamespace(p1_img=None,p2_img=None,ball_img=None,smash_ball_img=None)
    start_tutorial(app,assets,pygame)
    app.tutorial.index=LESSONS.index((kind,character))
    start_course(app,assets,pygame)
    app.tutorial.variant=variant
    setup_attempt(app,assets,pygame,intro=True)
    return app,assets

  def test_every_demo_is_real_distinct_and_isolated(self):
    for kind,character in LESSONS:
      for variant in range(exercise_count(kind,character)):
        with self.subTest(kind=kind,character=character,variant=variant):
          app,assets=self.app_for(kind,character,variant)
          p,b=app.p1,app.ball
          before=(p.hp,p.stamina,p.x,b.x,b.elapsed,tuple(p.slot_cooldowns))
          rng=random.getstate()
          demo=build_demo(app,assets,pygame)
          self.assertEqual(random.getstate(),rng)
          self.assertEqual((p.hp,p.stamina,p.x,b.x,b.elapsed,tuple(p.slot_cooldowns)),before)
          left,right=demo.frames
          self.assertIsNot(left.scene.ball,right.scene.ball)
          self.assertIsNot(left.scene.ball,b)
          self.assertEqual(left.scene.p1.fixed_team,p.fixed_team)
          self.assertEqual(left.scene.p2.fixed_team,app.p2.fixed_team)
          self.assertEqual([m.name for m in left.metrics],[m.name for m in right.metrics])
          self.assertNotEqual([m.value for m in left.metrics],[m.value for m in right.metrics])
          for _ in range(teaching_last_page(app.tutorial)+1):
            tutorial_confirm(app,assets,pygame)
          self.assertEqual(app.tutorial.mode,"active")
          self.assertIsNone(app.tutorial.comparison)
          self.assertIs(app.ball,b)

  def test_examples_explain_specific_effects(self):
    for kind,char,v,metric,relation in [
      ("main","Power",0,0,"less"),("main","Giant",1,2,"more"),
      ("main","Haste",1,0,"more"),("main","Speed",0,0,"more"),
      ("sub","Rainbless",0,2,"more"),("smash",None,0,0,"more"),
      ("main","Poisoner",1,0,"less"),("main","Grim Reaper",1,0,"more")]:
      with self.subTest(kind=kind,char=char,v=v):
        app,assets=self.app_for(kind,char,v)
        left,right=build_demo(app,assets,pygame).frames
        if relation=="more":
          self.assertGreater(right.metrics[metric].value,left.metrics[metric].value)
        else:
          self.assertLess(right.metrics[metric].value,left.metrics[metric].value)

  def test_render_comparison_and_review_without_reset(self):
    app,_=self.app_for("main","Giant",1)
    assets=load_assets(pygame,12,10)
    controller=ControllerManager()
    controller.assignments[0]=KEYBOARD_DEVICE
    screen=pygame.Surface((1200,720))
    for jp in (False,True):
      assets.use_jp=jp
      draw_tutorial(pygame,screen,app.geometry,app,assets,controller)
      self.assertIsNotNone(app.tutorial.demo_render)
      self.assertNotEqual(pygame.image.tobytes(app.tutorial.demo_render[1][0],"RGB"),
                          pygame.image.tobytes(app.tutorial.demo_render[1][1],"RGB"))
    tutorial_confirm(app,assets,pygame)
    app.p1.stamina=9
    app.tutorial.mode="review"
    draw_tutorial(pygame,screen,app.geometry,app,assets,controller)
    tutorial_confirm(app,assets,pygame)
    self.assertEqual(app.p1.stamina,9)
    self.assertEqual(app.tutorial.mode,"active")

  def test_all_crops_are_valid_with_real_hud_and_matching_scale(self):
    for kind,character in LESSONS:
      for variant in range(exercise_count(kind,character)):
        with self.subTest(kind=kind,char=character,v=variant):
          app,assets=self.app_for(kind,character,variant)
          demo=build_demo(app,assets,pygame)
          field=demo_ui._field_crops(demo,kind,character,variant)
          details=demo_ui._detail_crops(app.geometry,kind,character,variant)
          full=pygame.Rect(0,0,app.geometry.width,app.geometry.height)
          raw=pygame.Surface(full.size)
          for crop in field + details:
            rect=pygame.Rect(crop.bounds)
            self.assertGreater(rect.width*rect.height,0)
            self.assertTrue(full.contains(rect))
            if crop.before:
              self.assertTrue(all(f.before_impact is not None for f in demo.frames))
            resized,placed=demo_ui._fit(pygame,raw,crop,pygame.Rect(0,0,420,210))
            self.assertLessEqual(abs(resized.get_width()-rect.width*resized.get_height()/rect.height),
                                 1+rect.width/rect.height)
            self.assertTrue(pygame.Rect(0,0,420,210).contains(placed))

  def test_damage_popups_are_drawn_inside_closeups(self):
    assets=load_assets(pygame,12,10)
    controller=ControllerManager()
    for kind,char,variant in [("main","Power",1),("main","Poisoner",1),("lose",None,0)]:
      with self.subTest(kind=kind,char=char):
        app,_=self.app_for(kind,char,variant)
        demo=build_demo(app,assets,pygame)
        right=demo.frames[1]
        crops=demo_ui._field_crops(demo,kind,char,variant)
        if char=="Poisoner":
          self.assertEqual(len(crops),2)
        else:
          metric=next(m for m in right.metrics if m.name[1]=="Impact damage")
          self.assertEqual(metric.value,sum(p[2] for p in right.scene.ball.damage_popups))
        actual=demo_ui._raw_capture(pygame,right,assets,controller)
        with patch.object(demo_ui,"draw_damage_popups"):
          hidden=demo_ui._raw_capture(pygame,right,assets,controller)
        for crop in crops:
          self.assertNotEqual(pygame.image.tobytes(actual.subsurface(crop.bounds),"RGB"),
                              pygame.image.tobytes(hidden.subsurface(crop.bounds),"RGB"))

  def test_rainbless_shield_has_actual_before_and_after_states(self):
    app,assets=self.app_for("sub","Rainbless",0)
    left,right=build_demo(app,assets,pygame).frames
    self.assertEqual(left.before_impact.p1.shield_amount,0)
    self.assertGreater(right.before_impact.p1.shield_amount,right.scene.p1.shield_amount)
    self.assertGreater(right.before_impact.p1.hp,right.scene.p1.hp)
    self.assertIsNot(right.before_impact.ball,right.scene.ball)
    before,after=demo_ui._detail_crops(app.geometry,"sub","Rainbless",0)
    self.assertTrue(before.before)
    self.assertFalse(after.before)
    self.assertEqual(before.bounds,after.bounds)

  def test_live_damage_popups_do_not_cover_comparison(self):
    app,assets=self.app_for("main","Power",1)
    assets=load_assets(pygame,12,10)
    with patch.object(runner,"draw_damage_popups") as draw:
      for mode in ("intro","review"):
        app.tutorial.mode=mode
        runner._draw_match_damage_popups(pygame,None,app.geometry,app,assets)
      draw.assert_not_called()
      app.tutorial.mode="active"
      runner._draw_match_damage_popups(pygame,None,app.geometry,app,assets)
      self.assertEqual(draw.call_count,1)
      app.tutorial=None
      runner._draw_match_damage_popups(pygame,None,app.geometry,app,assets)
      self.assertEqual(draw.call_count,2)

  def test_preparation_photos_are_real_and_independent(self):
    from smash_demo.client.presentation.hud_renderer import _slot_motif
    assets=load_assets(pygame,12,10)
    controller=ControllerManager()
    screen=pygame.Surface((1200,720))
    for kind,char in LESSONS:
      for variant in range(exercise_count(kind,char)):
        app,_=self.app_for(kind,char,variant)
        t=app.tutorial
        before=(app.p1.hp,app.p1.x,app.ball.x,tuple(app.p1.slot_cooldowns))
        rng=random.getstate()
        for page_num,page_id in enumerate(preparation_pages(kind,char,variant)):
          with self.subTest(kind=kind,char=char,v=variant,page=page_id):
            page=build_teaching_page(app,assets,pygame,page_id)
            self.assertEqual(random.getstate(),rng)
            self.assertEqual(before,(app.p1.hp,app.p1.x,app.ball.x,tuple(app.p1.slot_cooldowns)))
            self.assertEqual(len({id(f.scene.ball) for f in page.frames}),len(page.frames))
            for f in page.frames:
              self.assertIsNot(f.scene.ball,app.ball)
            if page_id=="haste_card":
              p=[f.scene.p1 for f in page.frames]
              self.assertIsNone(p[0].haste_rift)
              self.assertIsNotNone(p[1].haste_rift)
              self.assertGreater(p[1].slot_cooldowns[2],0)
              self.assertEqual(_slot_motif(p[2],2,"Haste",p[2].slot_cooldowns[2]),"HasteSlash")
            if page_id=="haste_slash":
              b=[f.scene.ball for f in page.frames]
              self.assertLess(b[0].vx,0)
              self.assertGreater(b[1].haste_boost,0)
              self.assertGreater(b[1].vx,0)
              self.assertGreater(b[2].x,b[1].x)
              self.assertLess(page.frames[2].scene.p2.hp,page.frames[0].scene.p2.hp)
              self.assertTrue(b[2].damage_popups)
              self.assertTrue(all(f.arrow is None for f in page.frames))
            t.teaching_page=page_num
            for jp in (True,False):
              assets.use_jp=jp
              for device in (KEYBOARD_DEVICE,42):
                controller.assignments[0]=device
                draw_tutorial(pygame,screen,app.geometry,app,assets,controller)

  def test_page_navigation_and_review_do_not_start_or_reset_practice(self):
    app,assets=self.app_for("main","Haste",1)
    t=app.tutorial
    controller=ControllerManager()
    controller.assignments[0]=KEYBOARD_DEVICE
    ball=app.ball
    def key(k): handle_keydown(app,SimpleNamespace(key=k),pygame,assets,controller,False)
    self.assertEqual(teaching_last_page(t),2)
    key(pygame.K_RETURN)
    self.assertEqual((t.mode,t.teaching_page),("intro",1))
    key(pygame.K_LEFT)
    self.assertEqual(t.teaching_page,0)
    key(pygame.K_RIGHT)
    key(pygame.K_RETURN)
    self.assertEqual((t.mode,t.teaching_page),("intro",2))
    key(pygame.K_RETURN)
    self.assertEqual(t.mode,"active")
    self.assertIs(app.ball,ball)
    key(pygame.K_F1)
    self.assertEqual((t.mode,t.teaching_page),("review",2))
    key(pygame.K_LEFT)
    self.assertEqual(t.teaching_page,1)
    key(pygame.K_RETURN)
    self.assertEqual(t.mode,"active")
    self.assertIs(app.ball,ball)

  def test_basic_next_chapter_has_own_explanation(self):
    app,assets=self.app_for("move",None,0)
    next_course_step(app,assets,pygame)
    self.assertEqual(LESSONS[app.tutorial.index],("hit",None))
    self.assertEqual(app.tutorial.mode,"intro")

  def test_live_review_input_and_miss_retry(self):
    app,assets=self.app_for("hit",None,0)
    controller=ControllerManager()
    controller.assignments[0]=KEYBOARD_DEVICE
    tutorial_confirm(app,assets,pygame)
    ball=app.ball
    handle_keydown(app,SimpleNamespace(key=pygame.K_F1),pygame,assets,controller,False)
    self.assertEqual(app.tutorial.mode,"review")
    handle_keydown(app,SimpleNamespace(key=pygame.K_RETURN),pygame,assets,controller,False)
    self.assertIs(app.ball,ball)
    self.assertEqual(app.tutorial.mode,"active")
    controller.assignments[0]=42
    data={"stick":(0,0),"vertical_edge":0,"vertical_repeated":False,
          "horizontal_edge":0,"options_edge":True,"confirm_edge":False,"skill_edges":[False]*4}
    handle_controller_inputs(app,{42:data},[],controller,assets,pygame,False)
    self.assertEqual(app.tutorial.mode,"review")
    data["options_edge"]=False
    data["skill_edges"][0]=True
    handle_controller_inputs(app,{42:data},[],controller,assets,pygame,False)
    self.assertEqual(app.tutorial.mode,"active")
    self.assertEqual(app.tutorial.retry_count,1)
    app.ball.castle_damage_cooldowns[app.p1.pid]=.1
    advance_tutorial(app,assets,pygame,1/60)
    self.assertEqual(app.tutorial.retry_reason,"miss")
    self.assertEqual(app.tutorial.retry_count,2)
    self.assertGreater(app.tutorial.serve_delay,1)
