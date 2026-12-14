"""Observation steps lock 1P movement without stopping the exercise."""
from collections import defaultdict
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import pygame

from smash_demo.client.app.local_match import step_local_match
from smash_demo.client.app.scenes.keyboard import handle_keydown
from smash_demo.client.app.state import ClientAppState
from smash_demo.client.app.tutorial import LESSONS, observe_tutorial, setup_lesson, start_tutorial, tutorial_confirm
from smash_demo.client.app.tutorial_comparison import advance_comparison, comparison_use_skill, setup_comparison_round
from smash_demo.client.input.controller import ControllerManager


class TutorialMovementLockTests(unittest.TestCase):
  @classmethod
  def setUpClass(cls):
    pygame.init()

  def setUp(self):
    self.app = ClientAppState()
    self.assets = SimpleNamespace(p1_img=None, p2_img=None, ball_img=None, smash_ball_img=None)
    self.controls = ControllerManager()
    start_tutorial(self.app, self.assets, pygame)

  def select(self, kind, character=None):
    self.app.tutorial.index = LESSONS.index((kind, character))
    setup_lesson(self.app, self.assets, pygame)
    tutorial_confirm(self.app, self.assets, pygame)

  def test_keyboard_stick_and_mouse_cannot_move_during_castle_observation(self):
    for device in ("keyboard", "stick", "mouse"):
      with self.subTest(device=device):
        self.select("defend")
        p, ball = self.app.p1, self.app.ball
        start = (p.x, p.y)
        ball_start = ball.x
        pressed = defaultdict(int, {pygame.K_d: 1} if device == "keyboard" else {})
        stick = (1.0, 0.0) if device == "stick" else (0.0, 0.0)
        mouse = (p.x + 200, p.y + 100) if device == "mouse" else None
        with patch.object(pygame.key, "get_pressed", return_value=pressed):
          for _ in range(10):
            step_local_match(self.app, pygame, 1 / 60, [stick, (0, 0)], mouse, self.controls)
        self.assertEqual((p.x, p.y), start)
        self.assertLess(ball.x, ball_start)

  def test_recovery_comparison_locks_movement_but_skill_still_works(self):
    self.select("main", "Rainbless")
    setup_comparison_round(self.app, self.assets, pygame, 1)
    tutorial_confirm(self.app, self.assets, pygame)
    p = self.app.p1
    start = (p.x, p.y)
    key = self.app.key_config.keyboard_skill_keys[2]
    handle_keydown(self.app, SimpleNamespace(key=key), pygame, self.assets, self.controls, False)
    self.assertGreater(p.heal_timer, 0)
    self.assertTrue(self.app.tutorial.comparison.used)
    with patch.object(pygame.key, "get_pressed", return_value=defaultdict(int, {pygame.K_d: 1})):
      for _ in range(10):
        step_local_match(self.app, pygame, 1 / 60, [(1, 0), (0, 0)], None, self.controls)
    self.assertEqual((p.x, p.y), start)

  def test_movement_lessons_and_regular_matches_remain_controllable(self):
    self.select("move")
    start = self.app.p1.x
    step_local_match(self.app, pygame, 0.05, [(1, 0), (0, 0)], None, self.controls)
    self.assertGreater(self.app.p1.x, start)
    self.select("main", "Speed")
    tutorial_confirm(self.app, self.assets, pygame)  # comparison ready -> active
    start = self.app.p1.x
    step_local_match(self.app, pygame, 0.05, [(1, 0), (0, 0)], None, self.controls)
    self.assertGreater(self.app.p1.x, start)
    self.app.tutorial = None
    start = self.app.p1.x
    step_local_match(self.app, pygame, 0.05, [(1, 0), (0, 0)], None, self.controls)
    self.assertGreater(self.app.p1.x, start)

  def test_success_does_not_interrupt_an_active_dash(self):
    self.select("hit")
    p = self.app.p1
    self.app.tutorial.mode = "success"
    p.dash_timer, p.dash_direction = 0.18, (1.0, 0.0)
    start = (p.x, p.y)
    step_local_match(self.app, pygame, 0.05, [(1, 0), (0, 0)], None, self.controls)
    self.assertGreater(p.x, start[0])
    self.assertGreater(p.vx, 0)
    self.assertGreater(p.dash_timer, 0)

  def test_basic_sub_skill_success_does_not_stop_its_dash(self):
    self.select("subs")
    p, ball, t = self.app.p1, self.app.ball, self.app.tutorial
    p.use_skill(0, ball)
    observe_tutorial(self.app)
    p.slot_cooldowns[0] = p.slot_cooldowns[1] = 0
    p.move_input = (1.0, 0.0)
    p.use_skill(1, ball)
    observe_tutorial(self.app)
    self.assertEqual(t.mode, "success")
    start = p.x
    step_local_match(self.app, pygame, 0.05, [(1, 0), (0, 0)], None, self.controls)
    self.assertGreater(p.x, start)
    self.assertGreater(p.dash_timer, 0)

  def test_speed_comparison_lets_dash_finish_before_result(self):
    self.select("sub", "Speed")
    setup_comparison_round(self.app, self.assets, pygame, 1)
    tutorial_confirm(self.app, self.assets, pygame)
    p, t = self.app.p1, self.app.tutorial
    p.move_input = (1.0, 0.0)
    comparison_use_skill(self.app, p, 0)
    self.assertGreater(p.dash_timer, 0)
    saw_marker_during_dash = False
    for _ in range(30):
      step_local_match(self.app, pygame, 1 / 60, [(1, 0), (0, 0)], None, self.controls)
      advance_comparison(self.app, 1 / 60)
      if t.comparison.phase == 1 and p.dash_timer > 0:
        saw_marker_during_dash = True
        self.assertEqual(t.mode, "comparison_active")
      if t.mode == "comparison_result":
        break
    self.assertTrue(saw_marker_during_dash)
    self.assertEqual(t.mode, "comparison_result")
    self.assertEqual(p.dash_timer, 0)

  def test_smash_practice_allows_movement_in_both_ball_directions(self):
    self.select("smash")
    p, ball, t = self.app.p1, self.app.ball, self.app.tutorial
    t.phase = 1
    ball.last_touch_pid = p.pid
    ball.vx, ball.vy = ball.normal_speed, 0
    start = p.x
    step_local_match(self.app, pygame, 0.05, [(1, 0), (0, 0)], None, self.controls)
    self.assertGreater(p.x, start)
    start = p.x
    ball.vx = -abs(ball.vx)
    step_local_match(self.app, pygame, 0.05, [(1, 0), (0, 0)], None, self.controls)
    self.assertGreater(p.x, start)

  def test_break_lesson_allows_slow_movement_and_normal_movement_after(self):
    self.select("break")
    p, t = self.app.p1, self.app.tutorial
    p.stamina, p.break_timer, t.phase = 0, 1.5, 1
    start = p.x
    step_local_match(self.app, pygame, 0.05, [(1, 0), (0, 0)], None, self.controls)
    broken_distance = p.x - start
    self.assertGreater(broken_distance, 0)
    p.break_timer, p.stamina = 0, 50
    start = p.x
    step_local_match(self.app, pygame, 0.05, [(1, 0), (0, 0)], None, self.controls)
    normal_distance = p.x - start
    self.assertGreater(normal_distance, broken_distance * 5)


if __name__ == "__main__":
  unittest.main()
