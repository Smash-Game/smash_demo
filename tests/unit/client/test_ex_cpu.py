"""Fixed singles EX selection, match lifecycle and delayed controls."""

import unittest
from types import SimpleNamespace

import pygame

from smash_demo.client.app.match_factory import create_match_entities
from smash_demo.client.app.scenes.actions import menu_confirm
from smash_demo.client.app.state import ClientAppState, menu_choices
from smash_demo.shared.simulation.cpu_ex.player import ExPlayer


class ExTests(unittest.TestCase):
  def setUp(self):
    self.assets = SimpleNamespace(p1_img=None, p2_img=None, ball_img=None, smash_ball_img=None)
    self.state = ClientAppState(fixed_mode=True, p2_is_cpu=True, menu_stage="level", cpu_level=5)
    self.state.cpu_team = ["Giant", "Speed", "Grim Reaper"]

  def spawn(self):
    create_match_entities(pygame, self.state, self.assets)
    return self.state.p2

  def test_select_and_restart(self):
    s = self.state
    for jp in (True, False):
      self.assertEqual(menu_choices(s, jp)[4], "Lv5  ぼけなす" if jp else "Lv5  Bokenasu")
    s.cpu_level = 2
    s.menu_cursor = 4
    menu_confirm(s, self.assets, pygame)
    self.assertEqual((s.cpu_level, s.menu_stage), (5, "cpu_team"))
    cpu = self.spawn()
    self.assertIsInstance(cpu, ExPlayer)
    self.assertIs(cpu.enemy, s.p1)
    self.assertEqual(
      (cpu.current_atk, cpu.current_def, cpu.current_mag, cpu.max_hp), (19, 9, 3, 125)
    )
    cpu.rng.seed(11)
    for _ in range(4):
      cpu.update(1 / 30, None, s.ball)
    self.assertEqual(cpu.frame, 8)
    self.assertEqual(cpu.target, (1000, 350))
    self.assertTrue(cpu.queue)
    for _ in range(30):
      cpu.update(1 / 60, None, s.ball)
    self.assertNotEqual(cpu.x, 1000)
    new = self.spawn()
    self.assertIsNot(cpu.habits, new.habits)
    self.assertFalse(new.queue)
    self.assertEqual(new.frame, 0)

  def test_ex_is_local_fixed_singles_only(self):
    s = self.state
    for field, value in [
      ("fixed_mode", False),
      ("doubles_mode", True),
      ("online_mode", True),
      ("p2_is_cpu", False),
      ("tutorial", object()),
    ]:
      with self.subTest(field=field):
        previous = getattr(s, field)
        setattr(s, field, value)
        if field in ("fixed_mode", "doubles_mode"):
          self.assertEqual(len(menu_choices(s, True)), 4)
        self.assertNotIsInstance(self.spawn(), ExPlayer)
        for player in [s.p1, s.p2, *s.extra_players]:
          self.assertLessEqual(player.cpu_level, 4)
        setattr(s, field, previous)

  def test_fixed_singles_levels(self):
    for level in range(1, 5):
      self.state.cpu_level = level
      cpu = self.spawn()
      if level == 4:
        self.assertNotIsInstance(cpu, ExPlayer)
      else:
        self.assertIsInstance(cpu, ExPlayer)
        self.assertFalse(cpu.allow_spin)
      self.assertEqual(cpu.cpu_level, level)
      cpu.update(1 / 60, None, self.state.ball)

  def test_beginner_profiles_and_stationary_target(self):
    for level, motor, choice, hz in ((1,21,30,8),(2,16,21,12),(3,12,16,16)):
      with self.subTest(level=level):
        self.state.cpu_level = level
        cpu = self.spawn()
        self.assertEqual((cpu.motor,cpu.choice,cpu.perception.PERIOD), (motor,choice,1/hz))
        cpu.update(1/60, None, self.state.ball)
        self.assertIn(motor, cpu.queue)
        self.assertEqual(cpu.habits.hits,-1)
        cpu.target = (cpu.x, cpu.y + 25)
        positions = []
        for _ in range(120):
          cpu.update(1/60,None,self.state.ball,allow_cpu_skills=False)
          positions.append(cpu.y)
        self.assertEqual(positions,sorted(positions))
        self.assertLessEqual(abs(cpu.y-cpu.target[1]),3*cpu.scale)

  def test_beginner_contact_tangent_is_limited(self):
    for level, limit in ((1,.25),(2,.40),(3,.60),(5,1)):
      self.state.cpu_level=level
      cpu=self.spawn()
      cpu.observation=SimpleNamespace(x=cpu.x-20,y=cpu.y,radius=12)
      dx,dy=cpu.limit_contact_input(0,1)
      self.assertAlmostEqual(dx,0)
      self.assertAlmostEqual(dy,limit)

  def test_lower_levels_keep_original_card_and_doubles_cpu(self):
    for level in (1,2,3):
      self.state.cpu_level=level
      for field,value in (("fixed_mode",False),("doubles_mode",True),("tutorial",object())):
        previous=getattr(self.state,field)
        setattr(self.state,field,value)
        self.assertNotIsInstance(self.spawn(),ExPlayer)
        setattr(self.state,field,previous)

  def test_incoming_tracking_and_prepositioning(self):
    cpu = self.spawn()
    ball = self.state.ball
    ball.vx = -500
    cpu.update(1 / 60, None, ball)
    self.assertIn(8, cpu.queue)
    # Internal velocity alone must not tell EX about a turn.
    ball.vx = -500
    for _ in range(3):
      ball.x += 8
      cpu.update(1 / 60, None, ball)
    self.assertIn(12, cpu.queue)
    self.assertNotIn(11, cpu.queue)

  def test_smash_is_delayed_and_spent_once(self):
    cpu = self.spawn()
    ball = self.state.ball
    cpu.sp = 100
    ball.x = 450
    ball.y = 210  # Open lane above the defender.
    ball.vx = -500
    ball.vy = 0
    # Three ticks to measure the velocity, then twelve ticks of input lag.
    for _ in range(15):
      ball.x -= 8
      cpu.update(1 / 60, None, ball)
    self.assertFalse(ball.is_smashed)
    ball.x -= 8
    cpu.update(1 / 60, None, ball)
    self.assertTrue(ball.is_smashed)
    self.assertEqual(cpu.sp, 50)
    for _ in range(12):
      cpu.update(1 / 60, None, ball)
    self.assertEqual(cpu.sp, 50)

  def test_ex_stops_at_near_target_without_reversing(self):
    for dt in (1 / 30, 1 / 60, 1 / 144):
      cpu = self.spawn()
      cpu.target = (cpu.x - 0.8, cpu.y + 0.6)
      for _ in range(10):
        cpu.update(dt, None, self.state.ball, allow_cpu_skills=False)
        self.assertAlmostEqual(cpu.x, cpu.target[0])
        self.assertAlmostEqual(cpu.y, cpu.target[1])

  def test_ex_keeps_full_speed_on_long_approach(self):
    cpu = self.spawn()
    x = cpu.x
    cpu.target = (x - 100, cpu.y)
    cpu.update(1 / 60, None, self.state.ball, allow_cpu_skills=False)
    self.assertAlmostEqual(x - cpu.x, cpu.current_speed / 60)
