"""Grim Reaperの表示専用エフェクト。"""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pygame

from smash_demo.client.presentation.effects import (
    GrimVisualTracker, draw_grim_blood_link, draw_grim_effects,
)
from smash_demo.client.presentation.hud_renderer import _draw_motif_emission, _draw_player_hud
from smash_demo.server.match.match_manager import make_match


class GrimEffectsTests(unittest.TestCase):
  def test_hud_shows_blood_level_without_point_total(self):
    players, ball = make_match((['Power', 'Speed', 'Grim Reaper'],
                                ['Power', 'Speed', 'Giant']))
    player = players[0]
    player.blood_points = 27.5
    pg = SimpleNamespace(Rect=pygame.Rect, draw=SimpleNamespace(rect=Mock()))
    assets = SimpleNamespace(font_s=Mock(), font_m=Mock())
    app = SimpleNamespace(doubles_mode=False, online_client=None, extra_players=[],
                          ball=ball, match_elapsed=0)
    with patch('smash_demo.client.presentation.hud_renderer._draw_hud_frame'), \
         patch('smash_demo.client.presentation.hud_renderer.draw_health_bar', return_value=player.hp), \
         patch('smash_demo.client.presentation.hud_renderer._draw_readable_gauge_text'):
      _draw_player_hud(pg, Mock(), player, 60, False, app, assets)
    labels = [call.args[0] for call in assets.font_s.render.call_args_list]
    self.assertIn('SP: 0/50  BLOOD LV 1', labels)
    self.assertTrue(all('17.5' not in label and '(18)' not in label for label in labels))

  def test_stamina_gauge_never_exceeds_its_frame(self):
    (player, _), ball = make_match()
    player.stamina = player.max_stamina + 20
    pg = SimpleNamespace(Rect=pygame.Rect, draw=SimpleNamespace(rect=Mock()))
    assets = SimpleNamespace(font_s=Mock(), font_m=Mock())
    app = SimpleNamespace(doubles_mode=False, online_client=None, extra_players=[],
                          ball=ball, match_elapsed=0)
    with patch('smash_demo.client.presentation.hud_renderer._draw_hud_frame'), \
         patch('smash_demo.client.presentation.hud_renderer.draw_health_bar', return_value=player.hp), \
         patch('smash_demo.client.presentation.hud_renderer._draw_readable_gauge_text'):
      _draw_player_hud(pg, Mock(), player, 60, False, app, assets)
    fills = [call.args[2] for call in pg.draw.rect.call_args_list
             if call.args[1] == (30, 205, 230)]
    self.assertEqual(fills[0][2], 260)

  def test_point_and_level_pulses_follow_observed_state(self):
    tracker = GrimVisualTracker()
    player = SimpleNamespace(pid=1, blood_points=19.2)
    tracker.update([player], 0)
    self.assertEqual(tracker.pulse(player, 0), (0.0, False))
    player.blood_points = 20.1
    tracker.update([player], 1)
    self.assertEqual(tracker.pulse(player, 1), (1.0, True))
    self.assertEqual(tracker.pulse(player, 2), (0.0, False))

  def test_sub_healing_pulse_requires_observed_hp_gain_during_buff(self):
    tracker = GrimVisualTracker()
    player = SimpleNamespace(pid=1, blood_points=0.0, hp=50.0, grim_sub_timer=2.0)
    tracker.update([player], 0)
    player.hp = 55.0
    tracker.update([player], 1)
    self.assertEqual(tracker.heal_pulse(player, 1), 1.0)
    self.assertEqual(tracker.heal_pulse(player, 2), 0.0)
    player.grim_sub_timer = 0.0
    player.hp = 60.0
    tracker.update([player], 3)
    self.assertEqual(tracker.heal_pulse(player, 3), 0.0)

  def test_game_level_increase_triggers_level_effect_without_healing_link(self):
    tracker = GrimVisualTracker()
    ball = SimpleNamespace(game_level=1)
    player = SimpleNamespace(pid=1, blood_points=0.0, grim_active=False, match_ball=ball,
                             fixed_team=('Power', 'Speed', 'Grim Reaper'))
    tracker.update([player], 0)
    ball.game_level = 2
    tracker.update([player], 1)
    self.assertEqual(tracker.pulse(player, 1), (0.0, False))
    ball.game_level = 3
    tracker.update([player], 2)
    self.assertEqual(tracker.pulse(player, 2), (1.0, True))
    self.assertEqual(tracker.link_pulse(player, 2), 0.0)

  def test_self_action_points_do_not_imply_opponent_damage(self):
    tracker = GrimVisualTracker()
    player = SimpleNamespace(pid=1, side=1, hp=100, blood_points=0.0)
    enemy = SimpleNamespace(pid=2, side=2, hp=100, blood_points=0.0)
    tracker.update([player, enemy], 0)
    player.blood_points = 3
    tracker.update([player, enemy], 1)
    self.assertGreater(tracker.pulse(player, 1)[0], 0)
    self.assertEqual(tracker.link_pulse(player, 1), 0.0)
    player.blood_points = 4
    enemy.hp -= 1
    tracker.update([player, enemy], 2)
    self.assertEqual(tracker.link_pulse(player, 2), 1.0)

  def test_main_sub_and_link_render_without_changing_game_state(self):
    player = SimpleNamespace(pid=1, scale=1.0, radius=26, grim_active=True,
                             grim_sub_timer=2.0, blood_points=20.0)
    original = vars(player).copy()
    screen = pygame.Surface((240, 180), pygame.SRCALPHA)
    draw_grim_effects(pygame, screen, player, (80, 90), 1.0, 0.8, True)
    draw_grim_blood_link(pygame, screen, (180, 90), (80, 90), 1.0, 0.8)
    self.assertGreater(pygame.mask.from_surface(screen, 1).count(), 0)
    self.assertEqual(vars(player), original)
    self.assertGreater(screen.get_at((80, 90)).a, 0)

  def test_main_scythe_emits_dark_red_and_red_flame(self):
    screen = pygame.Surface((180, 140), pygame.SRCALPHA)
    _draw_motif_emission(pygame, screen, (90, 70), 60, 'Grim Reaper',
                         (180, 55, 85), 1.0, 1.0, main_effect=True)
    pixels = [screen.get_at((x, y)) for y in range(140) for x in range(180)
              if screen.get_at((x, y)).a > 0]
    self.assertTrue(any(pixel.r > 100 and pixel.r > 3 * pixel.g for pixel in pixels))
    self.assertTrue(any(pixel.r < 80 and pixel.r > 2 * pixel.g for pixel in pixels))

  def test_main_scythe_flames_grow_with_blood_level(self):
    bounds = []
    for level in (0, 10):
      screen = pygame.Surface((260, 240), pygame.SRCALPHA)
      _draw_motif_emission(pygame, screen, (130, 120), 60, 'Grim Reaper',
                           (180, 55, 85), 1.0, 1.0, main_effect=True, growth=level)
      bounds.append(screen.get_bounding_rect(min_alpha=15))
    self.assertLess(bounds[1].top, bounds[0].top)


if __name__ == '__main__':
  unittest.main()
