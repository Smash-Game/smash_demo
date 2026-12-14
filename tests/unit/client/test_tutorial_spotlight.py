"""Tutorial films reveal the actual HUD/field regions without altering play state."""
import unittest
from types import SimpleNamespace

import pygame

from smash_demo.client.app.state import ClientAppState
from smash_demo.client.app.tutorial import LESSONS, setup_lesson, start_tutorial, tutorial_confirm
from smash_demo.client.app.tutorial_comparison import setup_comparison_round
from smash_demo.client.presentation.theme import single_hud_panel_bounds, single_skill_card_bounds
from smash_demo.client.presentation.ui.tutorial import draw_tutorial_spotlight, tutorial_focus_bounds


class TutorialSpotlightTests(unittest.TestCase):
  @classmethod
  def setUpClass(cls):
    pygame.init()

  def setUp(self):
    self.app = ClientAppState()
    self.assets = SimpleNamespace(p1_img=None, p2_img=None, ball_img=None, smash_ball_img=None)
    start_tutorial(self.app, self.assets, pygame)

  def test_recovery_comparison_reveals_hp_and_skill_but_dims_rest(self):
    self.app.tutorial.index = LESSONS.index(("main", "Rainbless"))
    setup_lesson(self.app, self.assets, pygame)
    tutorial_confirm(self.app, self.assets, pygame)
    setup_comparison_round(self.app, self.assets, pygame, 1)
    t, geom = self.app.tutorial, self.app.geometry
    screen = pygame.Surface((geom.width, geom.height))
    screen.fill((200, 180, 160))
    hp = pygame.Rect(single_hud_panel_bounds(geom, 1))
    card = pygame.Rect(single_skill_card_bounds(geom, 2))
    before = (self.app.p1.hp, self.app.ball.x, t.mode)
    draw_tutorial_spotlight(pygame, screen, geom, t)
    self.assertEqual(screen.get_at((hp.centerx, hp.top + 16))[:3], (200, 180, 160))
    self.assertEqual(screen.get_at(card.center)[:3], (200, 180, 160))
    self.assertLess(screen.get_at((geom.center_x, geom.center_y_int)).r, 200)
    self.assertEqual((self.app.p1.hp, self.app.ball.x, t.mode), before)

  def test_move_focus_only_reveals_field_and_goal_focus_reveals_enemy_hp(self):
    t, geom = self.app.tutorial, self.app.geometry
    t.index, t.mode = LESSONS.index(("move", None)), "active"
    screen = pygame.Surface((geom.width, geom.height))
    screen.fill((200, 180, 160))
    draw_tutorial_spotlight(pygame, screen, geom, t)
    self.assertEqual(screen.get_at((geom.center_x, geom.center_y_int))[:3], (200, 180, 160))
    self.assertLess(screen.get_at((geom.field_left + 80, 22)).r, 200)
    t.index = LESSONS.index(("goal", None))
    rects = [pygame.Rect(bounds) for bounds in tutorial_focus_bounds(geom, t)]
    target_hp = pygame.Rect(single_hud_panel_bounds(geom, 2))
    self.assertTrue(any(rect.collidepoint(target_hp.centerx, target_hp.top + 16) for rect in rects))


if __name__ == "__main__":
  unittest.main()
