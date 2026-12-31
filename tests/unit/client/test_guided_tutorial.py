"""Exercise the selectable curriculum with real 60 Hz local simulation."""
import random
import unittest
from types import SimpleNamespace

import pygame

from smash_demo.client.app.state import ClientAppState
from smash_demo.client.app.local_match import step_local_match
from smash_demo.client.app.tutorial import (
    LESSONS, advance_tutorial, course_allows_skill, next_course_step,
    prepare_tutorial_tick, retry_course_step, selection_indices, setup_attempt, teaching_last_page,
    start_course, start_tutorial, tutorial_confirm, haste_practice_in_range,
    HASTE_PRACTICE_MIN, HASTE_PRACTICE_MAX,
)
from smash_demo.client.app.tutorial_guides import DIFFICULTY, exercise_count
from smash_demo.shared.rules import CHARACTERS
from smash_demo.client.input.controller import ControllerManager, KEYBOARD_DEVICE
from smash_demo.client.presentation.theme import load_assets
from smash_demo.client.presentation.ui.tutorial import draw_tutorial


class GuidedTutorialTests(unittest.TestCase):
  @classmethod
  def setUpClass(cls):
    pygame.init()

  def make_app(self, kind, character=None, variant=0):
    app = ClientAppState()
    assets = SimpleNamespace(p1_img=None, p2_img=None, ball_img=None, smash_ball_img=None)
    start_tutorial(app, assets, pygame)
    t = app.tutorial
    t.index = LESSONS.index((kind, character))
    t.category = "character" if character else "basic"
    start_course(app, assets, pygame)
    t.variant = variant
    setup_attempt(app, assets, pygame)
    return app, assets

  def test_all_characters_have_independent_complete_courses(self):
    self.assertEqual(set(DIFFICULTY), set(CHARACTERS))
    self.assertEqual([LESSONS[i] for i in selection_indices("character")],
                     [("main", c) for c in CHARACTERS])
    for character in CHARACTERS:
      app, assets = self.make_app("main", character)
      t = app.tutorial
      count = sum(exercise_count(kind, character) for kind in ("main", "sub"))
      for _ in range(count):
        self.assertEqual(LESSONS[t.index][1], character)
        next_course_step(app, assets, pygame)
      self.assertTrue(t.complete)
      tutorial_confirm(app, assets, pygame)
      self.assertEqual(app.state, "tutorial_select")
      self.assertEqual(LESSONS[t.index], ("main", character))

  def test_retry_restores_same_exercise_and_disables_unrelated_slots(self):
    app, assets = self.make_app("main", "Power", 1)
    t = app.tutorial
    self.assertTrue(course_allows_skill(t, 2))
    self.assertFalse(course_allows_skill(t, 3))
    app.p1.hp = 0
    advance_tutorial(app, assets, pygame, 1/60)
    self.assertEqual(t.retry_count, 1)
    self.assertEqual(t.variant, 1)
    self.assertGreater(app.p1.hp, 0)
    self.assertEqual(t.mode, "active")
    retry_course_step(app, assets, pygame)
    self.assertEqual(t.retry_count, 2)

  def test_real_physics_every_character_exercise_and_basic_drill(self):
    state = random.getstate()
    try:
      for kind, character in LESSONS:
        for variant in range(exercise_count(kind, character)):
          with self.subTest(kind=kind, character=character, variant=variant):
            random.seed(13)
            app, assets = self.make_app(kind, character, variant)
            self.play_exercise(app, assets, kind, character)
            self.assertEqual(app.tutorial.mode, "success")
    finally:
      random.setstate(state)

  def test_guided_render_all_exercises_and_devices(self):
    assets = load_assets(pygame, 12, 10)
    controller = ControllerManager()
    for kind, character in LESSONS:
      for variant in range(exercise_count(kind, character)):
        app, _ = self.make_app(kind, character, variant)
        screen = pygame.Surface((app.geometry.width, app.geometry.height))
        for device in (KEYBOARD_DEVICE, 42):
          controller.assignments[0] = device
          for mode in ("intro", "active", "success"):
            app.tutorial.mode = mode
            for page in (range(teaching_last_page(app.tutorial)+1) if mode=="intro" else (0,)):
              app.tutorial.teaching_page = page
              draw_tutorial(pygame, screen, app.geometry, app, assets, controller)

  def tick(self, app, assets, seconds, move=(0,0), stop_at_success=False):
    for _ in range(round(seconds*60)):
      if stop_at_success and app.tutorial.mode=="success":
        break
      if app.tutorial.mode=="active":
        prepare_tutorial_tick(app)
        step_local_match(app,pygame,1/60,[move,(0,0)],None)
      advance_tutorial(app,assets,pygame,1/60)

  def ready_haste_serve(self):
    app,assets=self.make_app("main","Haste",1)
    t,p,b=app.tutorial,app.p1,app.ball
    self.tick(app,assets,20)
    self.assertEqual(t.retry_count,0)
    self.assertFalse(t.comparison_no_ball)
    self.assertGreater(b.x-p.x,500)
    p.use_skill(2,b)
    self.tick(app,assets,1/60)
    self.assertEqual(t.serve_gate,"haste_ready")
    self.assertEqual(b.y,p.haste_rift[1])
    self.tick(app,assets,.5,(0,-1))
    for _ in range(360):
      if not t.serve_gate:
        break
      self.tick(app,assets,1/60)
    self.assertEqual(t.phase,2)
    self.assertEqual(p.slot_cooldowns[2],0)
    self.assertFalse(t.serve_gate)
    self.assertGreater(b.x-p.haste_rift[0],500)
    return app,assets

  def test_haste_moving_serve_and_actual_castle_damage_held_until_confirmed(self):
    for distance in (HASTE_PRACTICE_MAX,HASTE_PRACTICE_MIN+6):
      with self.subTest(distance=distance):
        app,assets=self.ready_haste_serve()
        t,p,b,q=app.tutorial,app.p1,app.ball,app.p2
        initial_hp=q.hp
        flight_start=b.x
        ticks=0
        while b.x-p.haste_rift[0]>distance and ticks<600:
          self.tick(app,assets,1/60)
          ticks+=1
        self.assertGreater(ticks,60)
        self.assertLess(b.x,flight_start)
        self.assertLess(b.vx,0)
        self.assertTrue(haste_practice_in_range(app))
        self.assertTrue(course_allows_skill(t,2))
        p.use_skill(2,b)
        for _ in range(20):
          self.tick(app,assets,1/60)
          if t.phase==4:
            break
        self.assertEqual(t.phase,4)
        self.assertEqual(t.mode,"active")
        self.assertGreater(b.haste_boost,0)
        self.assertGreater(b.vx,0)
        self.assertEqual(q.hp,initial_hp)
        contact_x=b.x
        self.tick(app,assets,.25)
        self.assertEqual(t.mode,"active")
        self.assertGreater(b.x,contact_x)
        self.tick(app,assets,8,stop_at_success=True)
        self.assertEqual(t.mode,"success")
        self.assertLess(q.hp,initial_hp)
        self.assertGreater(b.castle_damage_cooldowns[q.pid],0)
        self.assertTrue(b.damage_popups)
        frozen=(b.x,b.y,q.hp,tuple(b.damage_popups))
        self.tick(app,assets,12)
        self.assertEqual(t.mode,"success")
        self.assertTrue(t.success_ready)
        self.assertEqual(frozen,(b.x,b.y,q.hp,tuple(b.damage_popups)))
        tutorial_confirm(app,assets,pygame)
        self.assertEqual(LESSONS[t.index],("sub","Haste"))
        self.assertEqual(t.mode,"intro")

  def test_haste_early_and_late_recast_give_specific_retry(self):
    for early in (True,False):
      app,assets=self.ready_haste_serve()
      if early:
        app.p1.use_skill(2,app.ball)
      self.tick(app,assets,5)
      self.assertEqual(app.tutorial.retry_count,1)
      self.assertEqual(app.tutorial.retry_reason,"haste_early" if early else "haste_late")
      self.assertEqual(app.tutorial.serve_gate,"haste_ready")

  def test_bomb_can_wait_in_blast_range_and_recast(self):
    from smash_demo.shared.rules.skills import FIXED_COOLDOWNS, BOOOM_REMOTE_DELAY
    app,assets=self.make_app("main","Booom",1)
    t,p,b=app.tutorial,app.p1,app.ball
    x=b.x
    self.tick(app,assets,20)
    self.assertEqual(b.x,x)
    p.use_skill(2,b)
    self.tick(app,assets,3)
    self.assertEqual(t.serve_gate,"detonate")
    self.assertLessEqual(p.slot_cooldowns[2],FIXED_COOLDOWNS[2]-BOOOM_REMOTE_DELAY)
    x=b.x
    self.tick(app,assets,20)
    self.assertEqual(b.x,x)
    self.assertIs(b,app.ball)
    p.use_skill(2,b)
    self.tick(app,assets,.5,stop_at_success=True)
    self.assertEqual(t.mode,"success")
    self.assertIsNotNone(b.booom_blast)

  def test_understanding_smash_can_wait_without_consuming_buff(self):
    for kind,char in (("smash",None),("sub","Haste")):
      with self.subTest(char=char):
        app,assets=self.make_app(kind,char)
        t,p,b=app.tutorial,app.p1,app.ball
        if char:
          p.use_skill(0,b)
        for _ in range(180):
          self.tick(app,assets,1/60)
          if t.serve_gate=="smash":
            break
        self.assertEqual(t.serve_gate,"smash")
        before=(b.x,b.y,b.elapsed,p.haste_mag_timer)
        self.assertEqual(b.last_touch_pid,p.pid)
        self.tick(app,assets,15)
        self.assertEqual(before,(b.x,b.y,b.elapsed,p.haste_mag_timer))
        self.assertFalse(t.retry_count)
        p.use_skill(3,b)
        self.tick(app,assets,6,stop_at_success=True)
        self.assertEqual(t.mode,"success")

  def play_exercise(self, app, assets, kind, character):
    t = app.tutorial
    dt = 1/60
    for _ in range(60*75):
      if t.mode == "success" or t.retry_count:
        return
      p, b, enemy = app.p1, app.ball, app.p2
      move = (0, 0)
      slot = 2 if kind == "main" else 0
      use = False
      if kind == "move":
        move = ((0,-1), (0,1), (1,0))[min(t.phase, 2)]
      elif kind == "subs":
        slot = t.phase
        use = p.slot_cooldowns[slot] <= 0
        if t.phase:
          move = (1,0)
      elif kind == "smash":
        slot, use = 3, t.phase == 1
      elif character == "Haste" and kind == "main":
        if t.phase == 0:
          use = True
        elif t.phase == 1:
          move = (0,-1)
        elif t.phase == 2:
          use = p.slot_cooldowns[2] <= 0 and (not t.variant or haste_practice_in_range(app))
      elif character == "Haste" and kind == "sub":
        slot = 0 if t.phase == 0 else 3
        use = t.phase == 0 or (t.phase == 1 and b.last_touch_pid == p.pid)
      elif character == "Speed" and kind == "sub":
        use = t.phase == 0 and abs(b.x-p.x) < 105
        move = (0,1) if use else (0,0)
      elif character == "Speed" or kind == "match":
        use = character == "Speed" and t.phase == 0
        if abs(p.y-b.y) > 5:
          move = (0,1 if p.y<b.y else -1)
      elif character == "Booom" and kind == "main":
        from smash_demo.shared.rules.skills import FIXED_COOLDOWNS, BOOOM_REMOTE_DELAY
        use = t.phase == 0 or (t.serve_gate == "detonate"
                               and p.slot_cooldowns[2] <= FIXED_COOLDOWNS[2]-BOOOM_REMOTE_DELAY)
      elif character == "Power":
        use = p.slot_cooldowns[slot] <= 0 and (t.serve_gate == "power" or b.last_touch_pid == p.pid or abs(b.x-p.x)<100)
      elif character and course_allows_skill(t, slot):
        use = p.slot_cooldowns[slot] <= 0
      if use:
        p.move_input = move
        p.use_skill(slot, b)
      prepare_tutorial_tick(app)
      step_local_match(app, pygame, dt, [move,(0,0)], None)
      advance_tutorial(app, assets, pygame, dt)


if __name__ == "__main__":
  unittest.main()
