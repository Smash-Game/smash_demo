"""Tutorial progression uses actual skill outcomes, not just button presses."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import pygame

from smash_demo.client.app.state import ClientAppState
from smash_demo.client.app.tutorial import (
    LESSONS, advance_tutorial, end_tutorial, observe_tutorial, setup_lesson,
    start_tutorial, tutorial_confirm, show_stage_select, recover_practice_health,
    prepare_tutorial_tick, select_tutorial_category,
)
from smash_demo.client.app.local_match import step_local_match
from smash_demo.client.input.controller import ControllerManager, KEYBOARD_DEVICE
from smash_demo.client.app.scenes.keyboard import handle_keydown
from smash_demo.client.app.scenes.controller import handle_controller_inputs
from smash_demo.client.presentation.theme import load_assets
from smash_demo.client.presentation.ui.tutorial import draw_tutorial
from smash_demo.client.presentation.field_renderer import draw_field
from smash_demo.shared.rules import MAX_SP


class TutorialTests(unittest.TestCase):
  @classmethod
  def setUpClass(cls):
    pygame.init()

  def setUp(self):
    self.app = ClientAppState()
    self.assets = SimpleNamespace(p1_img=None, p2_img=None, ball_img=None,
                                  smash_ball_img=None)
    self.original_teams = [team.copy() for team in self.app.teams]
    self.original_modes = (self.app.fixed_mode,self.app.doubles_mode,self.app.p2_is_cpu,self.app.online_mode)
    start_tutorial(self.app, self.assets, pygame)
    setup_lesson(self.app, self.assets, pygame)
    self.app.tutorial.category = "basic"

  def select_lesson(self, kind, character=None):
    self.app.tutorial.index = LESSONS.index((kind, character))
    self.app.tutorial.category = "character" if character else "basic"
    setup_lesson(self.app, self.assets, pygame)
    if character:
      # These tests exercise the existing live-practice objectives directly;
      # comparison passes have their own integration coverage.
      self.app.tutorial.mode = "active"
    else:
      tutorial_confirm(self.app, self.assets, pygame)

  def test_start_and_end_restore_modes(self):
    app = ClientAppState(p2_is_cpu=True, online_mode=True)
    original_modes = (app.fixed_mode, app.doubles_mode, app.p2_is_cpu, app.online_mode)
    start_tutorial(app, self.assets, pygame)
    self.assertEqual(app.state, "tutorial_select")
    self.assertEqual((app.fixed_mode, app.doubles_mode, app.p2_is_cpu, app.online_mode),
                     (True, False, False, False))
    end_tutorial(app)
    self.assertEqual((app.fixed_mode, app.doubles_mode, app.p2_is_cpu, app.online_mode),
                     original_modes)

  def test_basic_objectives_require_real_state_changes(self):
    t = self.app.tutorial
    self.assertEqual(t.mode, "intro")
    tutorial_confirm(self.app, self.assets, pygame)
    observe_tutorial(self.app)
    self.assertFalse(t.cleared_for)
    self.app.p1.y = t.start_position[1] - 80
    observe_tutorial(self.app)
    self.app.p1.y = t.start_position[1] + 80
    observe_tutorial(self.app)
    self.app.p1.x = t.start_position[0] + 110
    observe_tutorial(self.app)
    self.assertEqual(t.successes, 1)
    advance_tutorial(self.app, self.assets, pygame, 1.4)
    self.assertTrue(t.success_ready)
    tutorial_confirm(self.app, self.assets, pygame)
    self.assertEqual(t.mode, "cleared")
    tutorial_confirm(self.app, self.assets, pygame)
    self.assertEqual(LESSONS[t.index], ("hit", None))
    tutorial_confirm(self.app, self.assets, pygame)
    self.app.ball.last_touch_pid = self.app.p1.pid
    self.app.ball.hit_count += 1
    observe_tutorial(self.app)
    self.assertEqual(t.successes, 1)
    self.app.ball.x = self.app.geometry.field_right - self.app.ball.radius
    advance_tutorial(self.app, self.assets, pygame, 1.4)
    self.assertTrue(t.success_ready)
    tutorial_confirm(self.app, self.assets, pygame)
    tutorial_confirm(self.app, self.assets, pygame)
    self.assertEqual(LESSONS[t.index], ("defend", None))
    self.select_lesson("smash")
    self.assertEqual(self.app.p1.sp, MAX_SP)
    self.app.ball.last_touch_pid = self.app.p1.pid
    observe_tutorial(self.app)
    self.app.p1.use_skill(3, self.app.ball)
    observe_tutorial(self.app)
    self.assertFalse(t.cleared_for)
    self.app.ball._damage_castle(self.app.p2, self.app.p1)
    observe_tutorial(self.app)
    self.assertTrue(t.cleared_for)

  def test_every_character_main_and_sub_can_be_completed(self):
    for kind, character in (lesson for lesson in LESSONS if lesson[1] is not None):
      with self.subTest(kind=kind, character=character):
        self.select_lesson(kind, character)
        player, ball, t = self.app.p1, self.app.ball, self.app.tutorial
        slot = 2 if kind == "main" else 0
        if character == "Speed" and kind == "sub":
          player.move_input = (1.0, 0.0)
        player.use_skill(slot, ball)
        observe_tutorial(self.app)
        if kind == "main" and character in ("Haste", "Booom"):
          self.assertEqual(t.phase, 1)
          self.assertFalse(t.cleared_for)
          if character == "Haste":
            player.x += 70
            observe_tutorial(self.app)
            self.assertEqual(t.phase, 2)
          player.slot_cooldowns[2] = 0
          player.use_skill(slot, ball)
          observe_tutorial(self.app)
          if character == "Haste":
            ball.apply_haste_slash(0.8, player.pid)
          else:
            ball.x, ball.y = self.app.p2.x, self.app.p2.y
            ball.detonate_booom((player, self.app.p2))
          observe_tutorial(self.app)
        elif character == "Power" or (kind == "main" and character == "Giant"):
          self.assertFalse(t.cleared_for)
          ball.last_touch_pid = player.pid
          ball.hit_count += 1
          observe_tutorial(self.app)
        elif kind == "main" and character == "Speed":
          self.assertFalse(t.cleared_for)
          player.x += 110
          observe_tutorial(self.app)
          ball.last_touch_pid = player.pid
          ball.hit_count += 1
          observe_tutorial(self.app)
        elif kind == "main" and character == "Rainbless":
          self.assertFalse(t.cleared_for)
          from smash_demo.shared.simulation.player_timers import advance_player_timers
          advance_player_timers(player, 1.0)
          observe_tutorial(self.app)
        elif kind == "sub" and character == "Haste":
          self.assertFalse(t.cleared_for)
          player.use_skill(3, ball)
          observe_tutorial(self.app)
          ball._damage_castle(self.app.p2, player)
          observe_tutorial(self.app)
        elif kind == "sub" and character == "Booom":
          ball.update(0.016, player, self.app.p2)
          observe_tutorial(self.app)
        elif character == "Poisoner":
          if kind == "main":
            ball.update(0.016, player, self.app.p2)
          else:
            ball._damage_castle(self.app.p2, player)
          observe_tutorial(self.app)
        elif kind == "main" and character == "Grim Reaper":
          ball._damage_castle(self.app.p2, player)
          observe_tutorial(self.app)
        elif kind == "sub" and character == "Rainbless":
          self.assertEqual(t.phase, 1)
          ball._damage_castle(player, self.app.p2)
          observe_tutorial(self.app)
        elif character == "Speed" and kind == "sub" or character == "Drinker" and kind == "main":
          ball.last_touch_pid = player.pid
          ball.hit_count += 1
          observe_tutorial(self.app)
        elif character == "Poisoner" and kind == "sub":
          from smash_demo.shared.simulation.abilities.poisoner import poison_attack
          poison_attack(ball, player, self.app.p2)
          observe_tutorial(self.app)
        elif character == "Poisoner" and kind == "main":
          from smash_demo.shared.simulation.abilities.poisoner import emit_poison_gas
          emit_poison_gas(ball, [player], 0)
          observe_tutorial(self.app)
        self.assertTrue(t.cleared_for)

  def test_exit_restores_team_and_modes(self):
    end_tutorial(self.app)
    self.assertEqual(self.app.teams, self.original_teams)
    # Restore the original settings, not a historical default value.
    self.assertEqual((self.app.fixed_mode,self.app.doubles_mode,self.app.p2_is_cpu,self.app.online_mode), self.original_modes)
    self.assertIsNone(self.app.tutorial)

  def test_expired_skill_keeps_live_rally_and_can_be_retried(self):
    self.select_lesson("main", "Power")
    t = self.app.tutorial
    self.assertTrue(self.app.p2.is_cpu)
    self.assertLess(self.app.ball.vx, 0)
    ball = self.app.ball
    t.phase = t.tracked_phase = 1
    advance_tutorial(self.app, self.assets, pygame, 26)
    self.assertEqual(t.mode, "active")
    self.assertEqual(t.feedback, "retry")
    self.assertEqual(t.phase, 0)
    self.assertIs(self.app.ball, ball)

  def test_health_recovers_in_combat_but_not_healing_lessons(self):
    self.select_lesson("main", "Power")
    self.app.p1.hp = 20
    self.app.p2.hp = 20
    recover_practice_health(self.app, 1.0)
    self.assertGreater(self.app.p1.hp, 20)
    self.assertGreater(self.app.p2.hp, 20)
    self.select_lesson("main", "Rainbless")
    initial_hp = self.app.p1.hp
    recover_practice_health(self.app, 1.0)
    self.assertEqual(self.app.p1.hp, initial_hp)

  def test_recovery_objectives_track_current_damage_and_stamina(self):
    for character in ("Rainbless", "Giant", "Drinker"):
      with self.subTest(character=character):
        self.select_lesson("sub", character)
        player, ball, t = self.app.p1, self.app.ball, self.app.tutorial
        if character == "Rainbless":
          player.hp -= 25
        else:
          player.stamina -= 10
        advance_tutorial(self.app, self.assets, pygame, 0.01)
        player.use_skill(0, ball)
        observe_tutorial(self.app)
        if character == "Rainbless":
          self.assertEqual(t.phase, 1)
          ball._damage_castle(player, self.app.p2)
          observe_tutorial(self.app)
        self.assertEqual(t.mode, "success")

  def test_final_match_counts_two_separate_castle_hits(self):
    self.select_lesson("match")
    t = self.app.tutorial
    ball = self.app.ball
    ball._damage_castle(self.app.p2, self.app.p1)
    observe_tutorial(self.app)
    self.assertEqual(t.phase, 1)
    self.assertEqual(t.mode, "active")
    recover_practice_health(self.app, 0.1)
    ball.castle_damage_cooldowns[self.app.p2.pid] = 0
    ball._damage_castle(self.app.p2, self.app.p1)
    observe_tutorial(self.app)
    self.assertEqual(t.mode, "success")

  def test_basic_hit_is_solo_and_needs_only_a_return(self):
    self.select_lesson("hit")
    self.assertTrue(self.app.tutorial.solo)
    self.assertFalse(self.app.p2.is_cpu)
    self.assertGreater(self.app.p2.x, self.app.geometry.width)
    self.app.ball.last_touch_pid = self.app.p1.pid
    self.app.ball.hit_count += 1
    observe_tutorial(self.app)
    self.assertEqual(self.app.tutorial.mode, "success")
    self.assertEqual(self.app.p2.hp, self.app.p2.max_hp)

  def test_own_castle_lesson_shows_real_hp_loss(self):
    self.select_lesson("defend")
    t = self.app.tutorial
    initial_hp = self.app.p1.hp
    for _ in range(180):
      step_local_match(self.app, pygame, 1 / 60, [(0, 0), (0, 0)], None)
      advance_tutorial(self.app, self.assets, pygame, 1 / 60)
      recover_practice_health(self.app, 1 / 60)
      if t.mode == "success":
        break
    self.assertEqual(t.mode, "success")
    self.assertLess(self.app.p1.hp, initial_hp)
    self.assertTrue(t.solo)

  def test_zero_hp_lesson_demonstrates_actual_defeat(self):
    self.select_lesson("lose")
    t = self.app.tutorial
    self.assertEqual(self.app.p1.hp, 20)
    for _ in range(180):
      step_local_match(self.app, pygame, 1 / 60, [(0, 0), (0, 0)], None)
      advance_tutorial(self.app, self.assets, pygame, 1 / 60)
      recover_practice_health(self.app, 1 / 60)
      if t.mode == "success":
        break
    self.assertEqual(t.mode, "success")
    self.assertEqual(self.app.p1.hp, 0)
    from smash_demo.shared.simulation import determine_winner
    self.assertEqual(determine_winner(self.app.p1, self.app.p2), 2)

  def test_enemy_castle_lesson_reaches_actual_victory(self):
    self.select_lesson("goal")
    t, ball = self.app.tutorial, self.app.ball
    ball.y, ball.vy = self.app.p1.y, 0
    for _ in range(900):
      observe_tutorial(self.app)
      move = (1.0, 0.0) if ball.last_touch_pid is None else (0.0, 0.0)
      step_local_match(self.app, pygame, 1 / 60, [move, (0, 0)], None)
      advance_tutorial(self.app, self.assets, pygame, 1 / 60)
      recover_practice_health(self.app, 1 / 60)
      if t.mode == "success":
        break
    self.assertEqual(t.mode, "success")
    self.assertEqual(self.app.p2.hp, 0)
    self.assertTrue(t.show_opponent_hp)

  def test_stamina_sp_and_break_lessons_use_real_contact(self):
    for kind in ("stamina", "sp", "break"):
      with self.subTest(kind=kind):
        self.select_lesson(kind)
        t, player, ball = self.app.tutorial, self.app.p1, self.app.ball
        ball.x = player.x + player.core_radius + ball.radius - 1
        ball.y, ball.vx, ball.vy = player.y, -ball.normal_speed, 0
        step_local_match(self.app, pygame, 1 / 60, [(0, 0), (0, 0)], None)
        advance_tutorial(self.app, self.assets, pygame, 1 / 60)
        if kind == "break":
          self.assertEqual(t.phase, 1)
          self.assertTrue(player.is_broken)
          for _ in range(220):
            prepare_tutorial_tick(self.app)
            step_local_match(self.app, pygame, 1 / 60, [(0, 0), (0, 0)], None)
            advance_tutorial(self.app, self.assets, pygame, 1 / 60)
            if t.mode == "success":
              break
          self.assertFalse(player.is_broken)
        self.assertEqual(t.mode, "success")

  def test_success_waits_for_ball_wall_and_user_confirmation(self):
    self.select_lesson("hit")
    t, ball = self.app.tutorial, self.app.ball
    ball.last_touch_pid = self.app.p1.pid
    ball.hit_count += 1
    ball.x = ball.geometry.field_right - ball.radius - 100
    ball.y = ball.geometry.center_y_int
    ball.vx, ball.vy = ball.normal_speed, 0
    observe_tutorial(self.app)
    tutorial_confirm(self.app, self.assets, pygame)
    self.assertEqual(t.mode, "success")
    for _ in range(180):
      step_local_match(self.app, pygame, 1 / 60, [(0, 0), (0, 0)], None)
      advance_tutorial(self.app, self.assets, pygame, 1 / 60)
      if t.success_ready:
        break
    self.assertTrue(t.success_wall_seen)
    self.assertTrue(t.success_ready)
    advance_tutorial(self.app, self.assets, pygame, 2.0)
    self.assertEqual(t.mode, "success")
    controls = ControllerManager()
    handle_keydown(self.app, SimpleNamespace(key=pygame.K_RETURN), pygame,
                   self.assets, controls, False)
    self.assertEqual(t.mode, "cleared")

  def test_success_can_continue_after_timeout_if_ball_never_reaches_wall(self):
    self.select_lesson("hit")
    t, ball = self.app.tutorial, self.app.ball
    ball.last_touch_pid = self.app.p1.pid
    ball.hit_count += 1
    observe_tutorial(self.app)
    advance_tutorial(self.app, self.assets, pygame, 5.0)
    self.assertFalse(t.success_ready)
    advance_tutorial(self.app, self.assets, pygame, 1.1)
    self.assertTrue(t.success_ready)
    self.assertEqual(t.mode, "success")

  def test_defended_smash_keeps_rally_without_reset(self):
    self.select_lesson("sub", "Haste")
    ball = self.app.ball
    t = self.app.tutorial
    t.phase = 2
    t.target_hp = self.app.p2.hp
    self.app.p1.sp = 0
    ball.smash_owner = None
    observe_tutorial(self.app)
    advance_tutorial(self.app, self.assets, pygame, 0.016)
    self.assertIs(self.app.ball, ball)
    self.assertEqual(t.mode, "active")
    self.assertEqual(self.app.p1.sp, MAX_SP)

  def test_rainbless_shield_absorbs_actual_castle_hit(self):
    self.select_lesson("sub", "Rainbless")
    t, player = self.app.tutorial, self.app.p1
    initial_hp = player.hp
    player.use_skill(0, self.app.ball)
    observe_tutorial(self.app)
    self.assertGreater(player.hp, initial_hp)
    self.assertGreater(player.shield_amount, 0)
    self.assertEqual(t.mode, "active")
    for _ in range(150):
      prepare_tutorial_tick(self.app)
      step_local_match(self.app, pygame, 1 / 60, [(0, 0), (0, 0)], None)
      advance_tutorial(self.app, self.assets, pygame, 1 / 60)
      if t.mode == "success":
        break
    self.assertEqual(t.mode, "success")
    self.assertGreater(t.absorbed, 0)
    self.assertEqual(player.shield_amount, 0)

  def test_live_ball_and_cpu_advance_through_match_loop(self):
    self.select_lesson("main", "Power")
    start_ball = (self.app.ball.x, self.app.ball.y)
    start_opponent = (self.app.p2.x, self.app.p2.y)
    for _ in range(180):
      prepare_tutorial_tick(self.app)
      step_local_match(self.app, pygame, 1 / 60, [(0, 0), (0, 0)], None)
      advance_tutorial(self.app, self.assets, pygame, 1 / 60)
      recover_practice_health(self.app, 1 / 60)
    self.assertNotEqual((self.app.ball.x, self.app.ball.y), start_ball)
    self.assertNotEqual((self.app.p2.x, self.app.p2.y), start_opponent)
    self.assertEqual(self.app.state, "playing")

  def test_tutorial_cpu_moves_and_returns_ball_without_using_skills(self):
    self.select_lesson("match")
    opponent, ball = self.app.p2, self.app.ball
    opponent.cpu_level = 4
    opponent.sp = MAX_SP
    ball.x, ball.y = opponent.x - 150, opponent.y + 100
    ball.vx, ball.vy = ball.normal_speed, 0
    initial_position = (opponent.x, opponent.y)
    with patch.object(opponent, "_cpu_update_skills", wraps=opponent._cpu_update_skills) as use_skills:
      for _ in range(120):
        step_local_match(self.app, pygame, 1 / 60, [(0, 0), (0, 0)], None)
      use_skills.assert_not_called()
    self.assertNotEqual((opponent.x, opponent.y), initial_position)
    self.assertGreater(ball.hit_count, 0)
    self.assertEqual(ball.last_touch_pid, opponent.pid)
    self.assertEqual(opponent.giant_timer, 0)
    self.assertIsNone(ball.smash_owner)

  def test_regular_cpu_still_uses_smash_when_ready(self):
    self.select_lesson("match")
    opponent, ball = self.app.p2, self.app.ball
    opponent.sp = MAX_SP
    self.app.tutorial = None
    with patch.object(opponent, "_cpu_update_skills", wraps=opponent._cpu_update_skills) as use_skills:
      step_local_match(self.app, pygame, 1 / 60, [(0, 0), (0, 0)], None)
      use_skills.assert_called_once()
    self.assertEqual(ball.smash_owner, opponent.pid)

  def test_every_stage_runs_and_draws_with_live_simulation(self):
    assets = load_assets(pygame, 12, 10)
    screen = pygame.Surface((self.app.geometry.width, self.app.geometry.height))
    for index, (kind, character) in enumerate(LESSONS):
      with self.subTest(kind=kind, character=character):
        self.app.tutorial.index = index
        setup_lesson(self.app, self.assets, pygame)
        tutorial_confirm(self.app, self.assets, pygame)
        for _ in range(60):
          prepare_tutorial_tick(self.app)
          step_local_match(self.app, pygame, 1 / 60, [(0, 0), (0, 0)], None)
          advance_tutorial(self.app, self.assets, pygame, 1 / 60)
          recover_practice_health(self.app, 1 / 60)
        draw_field(pygame, screen, self.app.geometry, self.app, assets)

  def test_sub_skills_require_cooldown_and_directional_dash(self):
    self.select_lesson("subs")
    player, ball, t = self.app.p1, self.app.ball, self.app.tutorial
    initial_hp = player.hp
    self.assertLess(initial_hp, player.max_hp)
    recover_practice_health(self.app, 2.0)
    self.assertEqual(player.hp, initial_hp)
    player.use_skill(0, ball)
    observe_tutorial(self.app)
    self.assertEqual(t.phase, 1)
    self.assertGreater(player.hp, initial_hp)
    self.assertGreater(player.shield_amount, 0)
    player.move_input = (1, 0)
    player.use_skill(1, ball)
    observe_tutorial(self.app)
    self.assertFalse(t.cleared_for)
    from smash_demo.shared.simulation.player_timers import advance_player_timers
    advance_player_timers(player, max(player.slot_cooldowns))
    player.use_skill(1, ball)
    observe_tutorial(self.app)
    self.assertTrue(t.cleared_for)

  def test_ball_reaches_castle_in_normal_simulation(self):
    for kind in ("hit", "smash"):
      with self.subTest(kind=kind):
        self.select_lesson(kind)
        t = self.app.tutorial
        self.app.p2.is_cpu = False
        self.app.p2.y = self.app.geometry.field_top + 45
        self.app.ball.y = self.app.p1.y
        self.app.ball.vy = 0
        for _ in range(600):
          observe_tutorial(self.app)
          if kind == "smash" and t.phase == 1 and not self.app.ball.is_smashed:
            self.app.p1.use_skill(3, self.app.ball)
            observe_tutorial(self.app)
          if t.successes:
            break
          move = (1.0, 0.0) if t.phase == 0 else (0.0, 0.0)
          self.app.p1.update(1 / 60, None, self.app.ball, move_override=move)
          self.app.p2.update(1 / 60, None, self.app.ball, move_override=(0, 0))
          self.app.ball.zone_hold_time = [0.0, 0.0]
          self.app.ball.update(1 / 60, self.app.p1, self.app.p2)
          advance_tutorial(self.app, self.assets, pygame, 1 / 60)
        self.assertGreaterEqual(t.successes, 1)
        if kind == "smash":
          self.assertLess(self.app.p2.hp, self.app.p2.max_hp)

  def test_keyboard_and_controller_can_start_and_retry(self):
    controllers = ControllerManager()
    event = SimpleNamespace(key=pygame.K_RETURN)
    handle_keydown(self.app, event, pygame, self.assets, controllers, False)
    self.assertEqual(self.app.tutorial.mode, "active")
    handle_keydown(self.app, SimpleNamespace(key=pygame.K_ESCAPE), pygame,
                   self.assets, controllers, False)
    self.assertEqual(self.app.state, "tutorial_select")
    handle_keydown(self.app, event, pygame, self.assets, controllers, False)
    self.assertEqual(self.app.tutorial.mode, "intro")
    controllers.assignments[0] = 42
    data = {"stick": (0, 0), "vertical_edge": 0, "vertical_repeated": False,
            "horizontal_edge": 0, "options_edge": False, "confirm_edge": True,
            "skill_edges": [False] * 4}
    handle_controller_inputs(self.app, {42: data}, [], controllers, self.assets, pygame, False)
    self.assertEqual(self.app.tutorial.mode, "active")
    self.app.tutorial.mode = "success"
    self.app.tutorial.success_ready = True
    handle_controller_inputs(self.app, {42: data}, [], controllers, self.assets, pygame, False)
    self.assertEqual(self.app.tutorial.mode, "intro")
    self.assertEqual(LESSONS[self.app.tutorial.index], ("hit", None))
    handle_controller_inputs(self.app, {42: data}, [], controllers, self.assets, pygame, False)
    self.assertEqual(self.app.tutorial.mode, "active")

  def test_stage_selection_and_clear_navigation(self):
    controllers = ControllerManager()
    show_stage_select(self.app)
    self.app.tutorial.category = None
    handle_keydown(self.app, SimpleNamespace(key=pygame.K_RIGHT), pygame, self.assets, controllers, False)
    handle_keydown(self.app, SimpleNamespace(key=pygame.K_RETURN), pygame, self.assets, controllers, False)
    self.assertEqual(self.app.tutorial.category, "character")
    self.assertEqual(LESSONS[self.app.tutorial.index], ("main", "Power"))
    handle_keydown(self.app, SimpleNamespace(key=pygame.K_RETURN), pygame, self.assets, controllers, False)
    self.assertEqual(LESSONS[self.app.tutorial.index], ("main", "Power"))
    self.assertEqual(self.app.tutorial.mode, "intro")
    self.app.tutorial.mode = "cleared"
    handle_keydown(self.app, SimpleNamespace(key=pygame.K_RIGHT), pygame, self.assets, controllers, False)
    handle_keydown(self.app, SimpleNamespace(key=pygame.K_RIGHT), pygame, self.assets, controllers, False)
    handle_keydown(self.app, SimpleNamespace(key=pygame.K_RETURN), pygame, self.assets, controllers, False)
    self.assertEqual(self.app.state, "tutorial_select")
    self.assertEqual(LESSONS[self.app.tutorial.index], ("main", "Power"))
    setup_lesson(self.app, self.assets, pygame)
    self.app.tutorial.mode = "cleared"
    tutorial_confirm(self.app, self.assets, pygame)
    self.assertEqual(LESSONS[self.app.tutorial.index], ("sub", "Power"))
    self.assertEqual(self.app.tutorial.mode, "intro")

  def test_category_back_and_completion_stay_within_selected_group(self):
    show_stage_select(self.app)
    select_tutorial_category(self.app, "basic")
    t = self.app.tutorial
    t.index = LESSONS.index(("match", None))
    setup_lesson(self.app, self.assets, pygame)
    t.mode = "cleared"
    tutorial_confirm(self.app, self.assets, pygame)
    self.assertEqual(t.mode, "complete")
    tutorial_confirm(self.app, self.assets, pygame)
    self.assertEqual(self.app.state, "tutorial_select")
    self.assertEqual(t.category, "basic")
    controls = ControllerManager()
    handle_keydown(self.app, SimpleNamespace(key=pygame.K_ESCAPE), pygame,
                   self.assets, controls, False)
    self.assertIsNone(t.category)
    self.assertEqual(self.app.state, "tutorial_select")

  def test_controller_selects_a_stage_and_returns_from_clear(self):
    controllers = ControllerManager()
    controllers.assignments[0] = 42
    show_stage_select(self.app)
    self.app.tutorial.category = None
    data = {"stick": (0, 0), "vertical_edge": 1, "vertical_repeated": False,
            "horizontal_edge": 0, "options_edge": False, "confirm_edge": False,
            "skill_edges": [False] * 4}
    handle_controller_inputs(self.app, {42: data}, [], controllers, self.assets, pygame, False)
    self.assertEqual(self.app.tutorial.category_cursor, 1)
    data["vertical_edge"], data["confirm_edge"] = 0, True
    handle_controller_inputs(self.app, {42: data}, [], controllers, self.assets, pygame, False)
    self.assertEqual(self.app.tutorial.category, "character")
    handle_controller_inputs(self.app, {42: data}, [], controllers, self.assets, pygame, False)
    self.assertEqual(self.app.tutorial.mode, "intro")
    self.app.tutorial.mode = "cleared"
    data["confirm_edge"], data["horizontal_edge"] = False, 1
    handle_controller_inputs(self.app, {42: data}, [], controllers, self.assets, pygame, False)
    self.assertEqual(self.app.tutorial.clear_selection, 1)
    handle_controller_inputs(self.app, {42: data}, [], controllers, self.assets, pygame, False)
    data["horizontal_edge"], data["confirm_edge"] = 0, True
    handle_controller_inputs(self.app, {42: data}, [], controllers, self.assets, pygame, False)
    self.assertEqual(self.app.state, "tutorial_select")

  def test_bomb_effect_runs_before_completion_screen(self):
    self.select_lesson("main", "Booom")
    player, ball, t = self.app.p1, self.app.ball, self.app.tutorial
    player.use_skill(2, ball)
    observe_tutorial(self.app)
    player.slot_cooldowns[2] = 0
    player.use_skill(2, ball)
    observe_tutorial(self.app)
    self.assertEqual(t.mode, "active")
    ball.x, ball.y = self.app.p2.x, self.app.p2.y
    ball.update(1 / 60, player, self.app.p2)
    self.assertIsNotNone(ball.booom_blast)
    observe_tutorial(self.app)
    self.assertEqual(t.mode, "success")
    tutorial_confirm(self.app, self.assets, pygame)
    self.assertEqual(t.mode, "success")
    advance_tutorial(self.app, self.assets, pygame, 1.3)
    self.assertFalse(t.success_ready)
    ball.x = ball.geometry.field_right - ball.radius
    advance_tutorial(self.app, self.assets, pygame, 0.01)
    self.assertTrue(t.success_ready)
    tutorial_confirm(self.app, self.assets, pygame)
    self.assertEqual(t.mode, "cleared")
    self.assertEqual(t.successes, 1)

  def test_objectives_render_for_keyboard_and_controller(self):
    assets = load_assets(pygame, 12, 10)
    screen = pygame.Surface((self.app.geometry.width, self.app.geometry.height))
    controllers = ControllerManager()
    for device in (KEYBOARD_DEVICE, 42):
      controllers.assignments[0] = device
      show_stage_select(self.app)
      self.app.tutorial.category = None
      draw_tutorial(pygame, screen, self.app.geometry, self.app, assets, controllers)
      select_tutorial_category(self.app, "basic")
      draw_tutorial(pygame, screen, self.app.geometry, self.app, assets, controllers)
      select_tutorial_category(self.app, "character")
      draw_tutorial(pygame, screen, self.app.geometry, self.app, assets, controllers)
      self.app.state = "playing"
      for index in range(len(LESSONS)):
        self.app.tutorial.index = index
        for mode in ("intro", "active", "success", "cleared"):
          self.app.tutorial.mode = mode
          draw_tutorial(pygame, screen, self.app.geometry, self.app, assets, controllers)
          if mode == "success":
            self.app.tutorial.success_ready = True
            draw_tutorial(pygame, screen, self.app.geometry, self.app, assets, controllers)
            self.app.tutorial.success_ready = False
      self.app.tutorial.complete = True
      self.app.tutorial.mode = "complete"
      draw_tutorial(pygame, screen, self.app.geometry, self.app, assets, controllers)
      self.app.tutorial.complete = False


if __name__ == "__main__":
  unittest.main()
