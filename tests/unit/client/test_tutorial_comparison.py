"""Exercise both comparison passes using real player, ball and skill rules."""
import unittest
from types import SimpleNamespace

import pygame

from smash_demo.client.app.local_match import step_local_match
from smash_demo.client.app.state import ClientAppState
from smash_demo.client.app.tutorial import LESSONS, prepare_tutorial_tick, setup_lesson, start_tutorial, tutorial_confirm
from smash_demo.client.app.tutorial_comparison import advance_comparison, comparison_use_skill, setup_comparison_round
from smash_demo.client.app.scenes.controller import handle_controller_inputs
from smash_demo.client.input.controller import ControllerManager
from smash_demo.client.presentation.theme import load_assets
from smash_demo.client.presentation.ui.tutorial import draw_tutorial


class TutorialComparisonTests(unittest.TestCase):
  @classmethod
  def setUpClass(cls):
    pygame.init()

  def setUp(self):
    self.app = ClientAppState()
    self.assets = SimpleNamespace(p1_img=None, p2_img=None, ball_img=None, smash_ball_img=None)
    start_tutorial(self.app, self.assets, pygame)

  def run_pass(self):
    app = self.app
    for _ in range(1400):
      t, c, p, ball = app.tutorial, app.tutorial.comparison, app.p1, app.ball
      if t.mode == "comparison_transition":
        tutorial_confirm(app, self.assets, pygame)
        continue
      if t.mode != "comparison_active":
        break
      move = (0.0, 0.0)
      target_slot = 2 if c.kind == "main" else 0
      if c.profile == "castle" and c.phase == 0:
        move = (1.0, 0.0) if ball.last_touch_pid != p.pid else (0.0, 0.0)
        if ball.last_touch_pid == p.pid:
          if c.round == 1 and not c.used:
            comparison_use_skill(app, p, target_slot)
          if c.character == "Haste" and c.kind == "sub" and p.sp > 0:
            comparison_use_skill(app, p, 3)
      elif c.profile == "castle" and c.phase == 1:
        if c.round == 1 and not c.used:
          comparison_use_skill(app, p, target_slot)
      elif c.profile == "aura":
        if c.round == 1 and not c.used:
          comparison_use_skill(app, p, target_slot)
        move = (1.0, 0.0) if ball.last_touch_pid != p.pid else (0.0, 0.0)
      elif c.profile == "movement":
        move = (1.0, 0.0)
        if c.round == 1 and not c.used and (c.kind == "main" or p.move_input[0] > 0):
          comparison_use_skill(app, p, target_slot)
      elif c.profile == "warp":
        if c.round == 1 and not c.used:
          comparison_use_skill(app, p, target_slot)
        if c.phase == 0:
          move = (1.0, 0.0)
        elif c.round == 0:
          move = (-1.0, 0.0)
        elif p.slot_cooldowns[2] <= 0 and not c.returned:
          comparison_use_skill(app, p, target_slot)
      elif c.round == 1 and not c.used:
        comparison_use_skill(app, p, target_slot)
      prepare_tutorial_tick(app)
      step_local_match(app, pygame, 1 / 60, [move, (0.0, 0.0)], None)
      advance_comparison(app, 1 / 60)
    return app.tutorial.mode

  def test_each_character_compares_real_outcomes_then_enters_practice(self):
    ui_assets = load_assets(pygame, 12, 10)
    screen = pygame.Surface((self.app.geometry.width, self.app.geometry.height))
    controllers = ControllerManager()
    for kind, character in (lesson for lesson in LESSONS if lesson[1] is not None):
      with self.subTest(kind=kind, character=character):
        t = self.app.tutorial
        t.category = "character"
        t.index = LESSONS.index((kind, character))
        setup_lesson(self.app, self.assets, pygame)
        tutorial_confirm(self.app, self.assets, pygame)
        self.assertEqual(t.mode, "comparison_ready")
        draw_tutorial(pygame, screen, self.app.geometry, self.app, ui_assets, controllers)
        first_start = (self.app.p1.x, self.app.p1.y, self.app.ball.x, self.app.ball.y,
                       self.app.ball.vx, self.app.ball.vy, self.app.p1.hp, self.app.p1.stamina)
        tutorial_confirm(self.app, self.assets, pygame)
        self.assertEqual(t.mode, "comparison_active")
        self.assertEqual(self.run_pass(), "comparison_between")
        self.assertTrue(t.comparison.baseline)
        draw_tutorial(pygame, screen, self.app.geometry, self.app, ui_assets, controllers)
        tutorial_confirm(self.app, self.assets, pygame)
        second_start = (self.app.p1.x, self.app.p1.y, self.app.ball.x, self.app.ball.y,
                        self.app.ball.vx, self.app.ball.vy, self.app.p1.hp, self.app.p1.stamina)
        self.assertEqual(first_start, second_start)
        self.assertEqual(t.mode, "comparison_ready")
        tutorial_confirm(self.app, self.assets, pygame)
        self.assertEqual(self.run_pass(), "comparison_result")
        draw_tutorial(pygame, screen, self.app.geometry, self.app, ui_assets, controllers)
        self.assertEqual(len(t.comparison.baseline), len(t.comparison.enhanced))
        base = dict(t.comparison.baseline)
        active = dict(t.comparison.enhanced)
        if character == "Power":
          self.assertGreater(active["城へのダメージ"], base["城へのダメージ"])
          if kind == "main":
            self.assertGreater(active["相手のST消費"], base["相手のST消費"])
        elif character == "Haste" and kind == "sub":
          self.assertGreater(active["城へのダメージ"], base["城へのダメージ"])
        elif character == "Haste":
          self.assertGreater(active["戻るまでの時間（秒）"], base["戻るまでの時間（秒）"])
          self.assertGreater(active["戻った距離"], 0)
        elif character == "Booom" and kind == "main":
          self.assertGreater(active["城へのダメージ"], base["城へのダメージ"])
          self.assertEqual((base["爆発の発生"], active["爆発の発生"]), (0, 1))
        elif character == "Booom" and kind == "sub":
          self.assertGreater(active["相手の回復待ち（秒）"], base["相手の回復待ち（秒）"])
        elif character == "Giant" and kind == "main":
          self.assertGreater(active["オーラ半径"], base["オーラ半径"])
        elif character == "Giant":
          self.assertGreater(active["2秒後のST"], base["2秒後のST"])
        elif character == "Rainbless" and kind == "main":
          self.assertGreater(active["2秒後のHP"], base["2秒後のHP"])
        elif character == "Rainbless":
          self.assertGreater(active["着弾後のHP"], base["着弾後のHP"])
        elif character == "Speed":
          self.assertLess(active["移動時間（秒）"], base["移動時間（秒）"])
        elif character == "Drinker" and kind == "main":
          self.assertGreater(active["シールド"], base["シールド"])
        elif character == "Drinker":
          self.assertGreater(active["HP"], base["HP"])
          self.assertGreater(active["ST"], base["ST"])
        tutorial_confirm(self.app, self.assets, pygame)
        self.assertEqual(t.mode, "active")
        self.assertFalse(t.comparison_no_ball)

  def test_controller_cannot_use_skill_in_baseline_but_can_in_active_pass(self):
    t = self.app.tutorial
    t.index = LESSONS.index(("main", "Power"))
    t.category = "character"
    setup_lesson(self.app, self.assets, pygame)
    tutorial_confirm(self.app, self.assets, pygame)
    tutorial_confirm(self.app, self.assets, pygame)
    controllers = ControllerManager()
    controllers.assignments[0] = 42
    data = {"stick": (0, 0), "vertical_edge": 0, "vertical_repeated": False,
            "horizontal_edge": 0, "options_edge": False, "confirm_edge": False,
            "skill_edges": [False, False, True, False], "binding_edges": [False] * 12}
    data["binding_edges"][2] = True
    handle_controller_inputs(self.app, {42: data}, [], controllers, self.assets, pygame, False)
    self.assertEqual(self.app.p1.power_timer, 0)
    self.assertFalse(t.comparison.used)
    setup_comparison_round(self.app, self.assets, pygame, 1)
    tutorial_confirm(self.app, self.assets, pygame)
    handle_controller_inputs(self.app, {42: data}, [], controllers, self.assets, pygame, False)
    self.assertGreater(self.app.p1.power_timer, 0)
    self.assertTrue(t.comparison.used)

  def test_late_shield_cannot_be_counted_and_retries_same_pass(self):
    t = self.app.tutorial
    t.index = LESSONS.index(("sub", "Rainbless"))
    t.category = "character"
    setup_lesson(self.app, self.assets, pygame)
    tutorial_confirm(self.app, self.assets, pygame)
    tutorial_confirm(self.app, self.assets, pygame)
    self.assertEqual(self.run_pass(), "comparison_between")
    tutorial_confirm(self.app, self.assets, pygame)
    tutorial_confirm(self.app, self.assets, pygame)
    start = (self.app.ball.x, self.app.ball.y, self.app.ball.vx, self.app.p1.hp)
    for _ in range(180):
      step_local_match(self.app, pygame, 1 / 60, [(0, 0), (0, 0)], None)
      advance_comparison(self.app, 1 / 60)
      if t.mode != "comparison_active":
        break
    self.assertEqual(t.mode, "comparison_failed")
    tutorial_confirm(self.app, self.assets, pygame)
    self.assertEqual(t.comparison.round, 1)
    self.assertEqual((self.app.ball.x, self.app.ball.y, self.app.ball.vx, self.app.p1.hp), start)


if __name__ == "__main__":
  unittest.main()
