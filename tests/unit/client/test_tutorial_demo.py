import random
import unittest
from types import SimpleNamespace

import pygame

from smash_demo.client.app.state import ClientAppState
from smash_demo.client.app.tutorial import LESSONS, start_tutorial, start_course, setup_attempt, tutorial_confirm, next_course_step, advance_tutorial
from smash_demo.client.app.tutorial_demo import build_demo
from smash_demo.client.app.tutorial_guides import exercise_count
from smash_demo.client.input.controller import ControllerManager, KEYBOARD_DEVICE
from smash_demo.client.app.scenes.keyboard import handle_keydown
from smash_demo.client.app.scenes.controller import handle_controller_inputs
from smash_demo.client.presentation.theme import load_assets
from smash_demo.client.presentation.ui.tutorial import draw_tutorial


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
