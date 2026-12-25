"""Fixed singles EX selection, match lifecycle and delayed controls."""

import random
import unittest
from math import cos,sin
from unittest.mock import patch
from types import SimpleNamespace

import pygame

from smash_demo.client.app.match_factory import create_match_entities
from smash_demo.client.app.scenes.actions import menu_confirm
from smash_demo.client.app.state import ClientAppState, menu_choices
from smash_demo.shared.simulation import Ball
from smash_demo.shared.simulation.player_sim import Player
from smash_demo.shared.simulation.cpu_ex.player import ExPlayer
from smash_demo.shared.simulation.cpu_ex.difficulty import basic_plan, chase_goal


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
    for level, motor, choice, hz in ((1,19,27,9),(2,14,19,13),(3,11,15,17)):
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

  def test_beginner_position_errors_persist_for_a_flight(self):
    errors = []
    for level in (1,2,3):
      self.state.cpu_level = level
      cpu = self.spawn()
      cpu.rng.seed(19)
      b = cpu.perception.observe(self.state.ball,cpu.enemy)
      b.hit_count = 1
      b.x,b.y,b.vx,b.vy = 650,350,500,200
      goal = basic_plan(cpu,cpu.enemy,b,cpu.difficulty)
      error = (cpu.beginner_x_error,cpu.beginner_y_error)
      errors.append(tuple(abs(v) for v in error))
      self.assertEqual(goal,basic_plan(cpu,cpu.enemy,b,cpu.difficulty))
      self.assertEqual(error,(cpu.beginner_x_error,cpu.beginner_y_error))
      b.hit_count = 2
      basic_plan(cpu,cpu.enemy,b,cpu.difficulty)
      self.assertNotEqual(error,(cpu.beginner_x_error,cpu.beginner_y_error))
    for axis in (0,1):
      self.assertGreater(errors[0][axis],errors[1][axis])
      self.assertGreater(errors[1][axis],errors[2][axis])

  def test_beginner_near_ball_tracks_latest_position(self):
    for level in (1,2,3):
      with self.subTest(level=level):
        self.state.cpu_level=level
        cpu=self.spawn()
        cpu.x,cpu.y=870,350
        ball=self.state.ball
        ball.x,ball.y=810,350
        cpu.rng.seed(9)
        view=cpu.perception.observe(ball,cpu.enemy)
        self.assertEqual(view.vx,0)
        goal=chase_goal(cpu,view,cpu.difficulty)
        self.assertAlmostEqual(goal[0],ball.x-cpu.difficulty.overrun*.20*cpu.scale)
        cpu.observation=view
        cpu.beginner_chase_active=True
        cpu._cpu_get_move(ball)
        # A changed ball position changes the next steering target, even
        # within the old follow-through duration. No fixed point to chase.
        cpu.frame+=cpu.difficulty.decision
        view.x+=12
        view.y+=10
        cpu._cpu_get_move(ball)
        self.assertAlmostEqual(cpu.target[0],goal[0]+12)
        self.assertAlmostEqual(cpu.target[1],goal[1]+10)
        # If the ball passes behind, stop commanding the old chase.
        view.x=cpu.x+100
        self.assertEqual(cpu._cpu_get_move(ball),(0.,0.))
        self.assertEqual(cpu.target,(cpu.x,cpu.y))

  def test_beginner_steering_brakes_and_reverses_gradually(self):
    for level in (1,2,3):
      self.state.cpu_level=level
      cpu=self.spawn()
      cpu.beginner_chase_active=True
      cpu.beginner_motion=(-1.,0.)
      first,_=cpu.steer_beginner_input(1.,0.,1/60)
      self.assertLess(first,0.)
      for _ in range(2*cpu.difficulty.follow_ticks):
        final,_=cpu.steer_beginner_input(1.,0.,1/60)
      self.assertGreater(final,0.5)
      cpu.beginner_motion=(-1.,0.)
      first,_=cpu.steer_beginner_input(0.,0.,1/60)
      self.assertLess(first,0.)
      for _ in range(4*cpu.difficulty.follow_ticks):
        final,_=cpu.steer_beginner_input(0.,0.,1/60)
      self.assertLess(abs(final),.03)

  def test_beginner_moves_toward_stationary_near_ball_before_normal_delay(self):
    for level in (1,2,3):
      self.state.cpu_level=level
      cpu=self.spawn()
      cpu.x,cpu.y=870,350
      cpu.target=(cpu.x,cpu.y)
      cpu.rng.seed(9)
      ball=self.state.ball
      ball.x,ball.y=810,350
      initial=cpu.x
      for _ in range(cpu.difficulty.chase_motor+1):
        cpu.update(1/60,None,ball)
      self.assertLess(cpu.x,initial)
      self.assertLess(cpu.target[0],ball.x)

  def test_beginner_return_accuracy_increases_by_level(self):
    returns = []
    for level in (1,2,3):
      hits = 0
      for seed in range(72):
        rng = random.Random(seed+1000)
        team = ["Giant","Speed","Power"]
        enemy = Player(1,200,350,None,{},[],None,False,team)
        cpu = ExPlayer(2,1000,350,None,{},[],None,True,team,
                       enemy=enemy,seed=seed,level=level)
        ball = Ball(None)
        ball.x,ball.y = rng.uniform(490,720),rng.uniform(172,528)
        ball.elapsed = rng.choice([0,30,60,100])
        angle = rng.uniform(-.48,.48)
        ball.vx,ball.vy = cos(angle)*ball.normal_speed,sin(angle)*ball.normal_speed
        ball.last_touch_pid = enemy.pid
        for _ in range(240):
          cpu.update(1/60,None,ball)
          ball.update(1/60,enemy,cpu)
          if ball.hit_count:
            hits += 1
            break
          if cpu.hp < cpu.max_hp:
            break
      returns.append(hits)
    self.assertTrue(0 < returns[0] < returns[1] < returns[2] < 72,returns)

  def test_beginner_smash_spends_stock_even_on_blocked_lane(self):
    for level in (1,2):
      with self.subTest(level=level):
        self.state.cpu_level=level
        cpu=self.spawn()
        ball=self.state.ball
        cpu.sp=50
        ball.x,ball.y,ball.vx,ball.vy=450,350,-500,0
        cpu.observation=cpu.perception.observe(ball,cpu.enemy)
        cpu.observation.vx=-500
        with patch("smash_demo.shared.simulation.cpu_ex.timing.smash_lane", return_value=False):
          for _ in range(cpu.choice):
            cpu._think(1/60,ball)
          self.assertFalse(ball.is_smashed)
          cpu._think(1/60,ball)
        self.assertTrue(ball.is_smashed)
        self.assertEqual(cpu.sp,0)

  def test_level_three_holds_an_obviously_blocked_smash(self):
    self.state.cpu_level=3
    cpu=self.spawn()
    ball=self.state.ball
    cpu.sp=50
    ball.x,ball.y,ball.vx,ball.vy=450,350,-500,0
    cpu.observation=cpu.perception.observe(ball,cpu.enemy)
    cpu.observation.vx=-500
    for _ in range(cpu.choice+cpu.difficulty.decision):
      cpu._think(1/60,ball)
    self.assertEqual(cpu.sp,50)
    self.assertFalse(ball.is_smashed)
    ball.y=cpu.observation.y=220
    for _ in range(cpu.choice+cpu.difficulty.decision+1):
      cpu._think(1/60,ball)
    self.assertTrue(ball.is_smashed)
    self.assertEqual(cpu.sp,0)

  def test_beginner_does_not_recenter_after_return(self):
    for level in (1,2,3):
      self.state.cpu_level=level
      cpu=self.spawn()
      cpu.x,cpu.y=1060,500
      b=cpu.perception.observe(self.state.ball,cpu.enemy)
      b.x,b.y,b.vx,b.hit_count=600,200,-500,1
      dx,dy=basic_plan(cpu,cpu.enemy,b,cpu.difficulty)
      self.assertEqual(dx,0)
      self.assertEqual(dy,0 if level<3 else -35)
      goal=(cpu.x+dx,cpu.y+dy)
      # The ball moving to the opponent does not induce repeated recentering.
      cpu.x,cpu.y=goal
      b.x,b.y=400,300
      self.assertEqual(basic_plan(cpu,cpu.enemy,b,cpu.difficulty),(0,0))

  def test_beginner_does_not_smash_toward_own_castle(self):
    for level in (1,2,3):
      self.state.cpu_level=level
      cpu=self.spawn()
      ball=self.state.ball
      cpu.sp=50
      ball.x,ball.vx=450,500
      cpu.observation=cpu.perception.observe(ball,cpu.enemy)
      cpu.observation.vx=500
      for _ in range(cpu.choice+1):
        cpu._think(1/60,ball)
      self.assertFalse(ball.is_smashed)
      self.assertEqual(cpu.sp,50)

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
