"""Presentation conditions for the smash-ball effect."""
import math
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

from smash_demo.client.presentation.effects import (
    HitImpactTracker, WindTrailTracker, draw_ball_energy, draw_contact_sparks, draw_haste_ball_energy,
    draw_smash_lightning, draw_spark_burst, draw_spin_wake,
    impact_style,
)
from smash_demo.client.presentation.hud_renderer import (
    _draw_smash_card, gauge_effect_colors, smash_charge_progress,
)
from smash_demo.client.presentation.field_renderer import (
    _draw_haste_effects, draw_power_ball_effect, draw_special_effect,
)
from smash_demo.shared.rules import (
    HASTE_WARP_RIFT_CLOSE_DURATION, HASTE_WARP_RIFT_CLOSED_HOLD_DURATION,
    HASTE_WARP_RIFT_FADE_DURATION,
    HASTE_WARP_TRAIL_DURATION,
)
from smash_demo.shared.rules import MAX_SP


class SmashEffectTests(unittest.TestCase):
  def test_ball_flames_last_for_buff_and_scale_with_strength(self):
    pygame = MagicMock()
    pygame.SRCALPHA = 1
    screen = MagicMock()
    ball = SimpleNamespace(x=100, y=100, radius=32, vx=100, last_touch_pid=1)
    left = SimpleNamespace(pid=1, side=1, power_timer=0, basic_power_timer=0)
    right = SimpleNamespace(pid=2, side=2, power_timer=0, basic_power_timer=0)
    draw_power_ball_effect(pygame, screen, ball, [left, right], 1.0)
    pygame.Surface.assert_not_called()
    left.basic_power_timer = 1
    draw_power_ball_effect(pygame, screen, ball, [left, right], 1.0)
    weak_size = pygame.Surface.call_args.args[0][0]
    self.assertGreater(pygame.draw.ellipse.call_count, 0)
    self.assertGreater(pygame.draw.circle.call_count, 0)
    pygame.draw.circle.reset_mock()
    pygame.draw.ellipse.reset_mock()
    draw_power_ball_effect(pygame, screen, ball, [left, right], 1.0, foreground=True)
    self.assertGreater(pygame.draw.ellipse.call_count, 0)
    pygame.draw.circle.assert_not_called()
    left.power_timer = 1
    draw_power_ball_effect(pygame, screen, ball, [left, right], 1.0)
    self.assertGreater(pygame.Surface.call_args.args[0][0], weak_size)
    ball.vx = -100
    pygame.Surface.reset_mock()
    draw_power_ball_effect(pygame, screen, ball, [left, right], 1.0)
    self.assertTrue(pygame.Surface.called)
    ball.vx = 0
    pygame.Surface.reset_mock()
    draw_power_ball_effect(pygame, screen, ball, [left, right], 1.0)
    self.assertTrue(pygame.Surface.called)
    left.power_timer = left.basic_power_timer = 0
    pygame.Surface.reset_mock()
    draw_power_ball_effect(pygame, screen, ball, [left, right], 1.0)
    pygame.Surface.assert_not_called()

  def test_ball_flames_include_any_active_player(self):
    pygame = MagicMock()
    pygame.SRCALPHA = 1
    ball = SimpleNamespace(x=100, y=100, radius=32, vx=100, last_touch_pid=3)
    players = [SimpleNamespace(pid=1, side=1, power_timer=0, basic_power_timer=0),
               SimpleNamespace(pid=3, side=1, power_timer=1, basic_power_timer=0)]
    draw_power_ball_effect(pygame, MagicMock(), ball, players, 0)
    self.assertTrue(pygame.Surface.called)
    ball.last_touch_pid = 2
    pygame.Surface.reset_mock()
    draw_power_ball_effect(pygame, MagicMock(), ball, players, 0)
    self.assertTrue(pygame.Surface.called)

  def test_spark_burst_moves_and_fades_over_time(self):
    pygame = MagicMock()
    layer = MagicMock()
    draw_spark_burst(pygame, layer, (100, 100), 50, 0.2, 8, (255, 150, 60))
    early = pygame.draw.line.call_args_list[0].args
    pygame.draw.line.reset_mock()
    draw_spark_burst(pygame, layer, (100, 100), 50, 0.8, 8, (255, 150, 60))
    late = pygame.draw.line.call_args_list[0].args
    self.assertNotEqual(early[2], late[2])
    self.assertGreater(early[1][3], late[1][3])

  def test_power_main_flames_only_while_active(self):
    pygame = MagicMock()
    pygame.SRCALPHA = 1
    screen = MagicMock()
    player = SimpleNamespace(fixed_team=('Speed', 'Giant', 'Power'),
                             power_timer=0, heal_timer=0, speed_timer=0, giant_timer=0,
                             radius=26, scale=1, x=200, y=250)
    draw_special_effect(pygame, screen, player, 1.0)
    pygame.Surface.assert_not_called()
    player.power_timer = 1
    draw_special_effect(pygame, screen, player, 1.0)
    self.assertGreater(pygame.draw.ellipse.call_count, 0)
    self.assertGreater(pygame.draw.circle.call_count, 0)
    pygame.draw.polygon.assert_not_called()
    screen.blit.assert_called_once()

  def test_power_aura_flames_rise(self):
    pygame = MagicMock()
    pygame.SRCALPHA = 1
    player = SimpleNamespace(fixed_team=('Speed', 'Giant', 'Power'),
                             power_timer=1, radius=26, scale=1, x=200, y=250)
    draw_special_effect(pygame, MagicMock(), player, 0.1)
    early = pygame.Rect.call_args_list[0].args
    pygame.Rect.reset_mock()
    draw_special_effect(pygame, MagicMock(), player, 0.2)
    late = pygame.Rect.call_args_list[0].args
    self.assertLess(late[1] + late[3] / 2, early[1] + early[3] / 2)

  def test_wind_trail_tracks_movement_and_expires(self):
    tracker = WindTrailTracker()
    player = SimpleNamespace(pid=1, fixed_team=('Power', 'Giant', 'Speed'),
                             speed_timer=1, scale=1)
    tracker.update([player], [(10, 10)], 0.0)
    tracker.update([player], [(30, 10)], 0.1)
    tracker.update([player], [(30, 30)], 0.2)
    self.assertEqual([(p[1], p[2]) for p in tracker.trails[1]],
                     [(10, 10), (30, 10), (30, 30)])
    player.speed_timer = 0
    tracker.update([player], [(50, 30)], 1.0)
    self.assertEqual(tracker.trails[1], [])

  def test_wind_trail_does_not_bridge_inactive_or_teleported_positions(self):
    tracker = WindTrailTracker()
    player = SimpleNamespace(pid=1, fixed_team=('Power', 'Giant', 'Speed'),
                             speed_timer=1, scale=1)
    tracker.update([player], [(0, 0)], 0.0)
    tracker.update([player], [(20, 0)], 0.1)
    player.speed_timer = 0
    tracker.update([player], [(20, 0)], 0.15)
    player.speed_timer = 1
    tracker.update([player], [(40, 0)], 0.2)
    self.assertEqual(len(tracker.trails[1]), 1)
    tracker.update([player], [(500, 0)], 0.3)
    self.assertEqual(len(tracker.trails[1]), 1)

  def test_speed_main_draws_wind_only_while_active(self):
    pygame = MagicMock()
    pygame.SRCALPHA = 1
    screen = MagicMock()
    player = SimpleNamespace(fixed_team=('Power', 'Giant', 'Speed'),
                             power_timer=0, heal_timer=0, speed_timer=0, giant_timer=0,
                             radius=26, scale=1, vx=0, vy=0, pid=1, x=200, y=250)
    draw_special_effect(pygame, screen, player, 1.0)
    pygame.Surface.assert_not_called()
    player.speed_timer = 1
    draw_special_effect(pygame, screen, player, 1.0)
    self.assertGreater(pygame.draw.lines.call_count, 0)
    screen.blit.assert_called_once()

  def test_haste_warp_draws_closing_rifts_at_both_ends(self):
    pygame = MagicMock()
    pygame.SRCALPHA = 1
    screen = MagicMock()
    geom = SimpleNamespace(width=1200, height=720)
    player = SimpleNamespace(haste_warp_trail=[300, 250, 200, 250,
                                              HASTE_WARP_RIFT_FADE_DURATION +
                                              HASTE_WARP_RIFT_CLOSED_HOLD_DURATION +
                                              HASTE_WARP_RIFT_CLOSE_DURATION * 0.5],
                             haste_rift=None, haste_slash=None, scale=1, core_radius=15)
    with patch('smash_demo.client.presentation.field_renderer._draw_haste_rift') as draw_rift:
      _draw_haste_effects(pygame, screen, geom, player, 1.0)
    self.assertEqual(draw_rift.call_count, 2)
    self.assertEqual(draw_rift.call_args_list[0].args[2:4], (300, 250))
    self.assertEqual(draw_rift.call_args_list[1].args[2:4], (200, 250))
    self.assertAlmostEqual(draw_rift.call_args_list[0].args[6], 0.25)
    self.assertEqual(draw_rift.call_args_list[0].args[7], 1.0)
    player.haste_warp_trail[4] = (HASTE_WARP_RIFT_FADE_DURATION +
                                  HASTE_WARP_RIFT_CLOSED_HOLD_DURATION * 0.5)
    with patch('smash_demo.client.presentation.field_renderer._draw_haste_rift') as draw_rift:
      _draw_haste_effects(pygame, screen, geom, player, 1.0)
    self.assertEqual(draw_rift.call_args_list[0].args[6:], (0.02, 1.0))
    player.haste_warp_trail[4] = HASTE_WARP_RIFT_FADE_DURATION * 0.5
    with patch('smash_demo.client.presentation.field_renderer._draw_haste_rift') as draw_rift:
      _draw_haste_effects(pygame, screen, geom, player, 1.0)
    self.assertEqual(draw_rift.call_args_list[0].args[6:], (0.02, 0.5))
    player.haste_warp_trail[4] = HASTE_WARP_TRAIL_DURATION - 0.05
    with patch('smash_demo.client.presentation.field_renderer._draw_haste_rift') as draw_rift:
      _draw_haste_effects(pygame, screen, geom, player, 1.0)
    self.assertEqual(draw_rift.call_args_list[0].args[6:], (1.0, 1.0))

  def test_haste_ball_effect_only_when_boosted(self):
    pygame = MagicMock()
    pygame.SRCALPHA = 1
    screen = MagicMock()
    ball = SimpleNamespace(haste_strength=lambda: 0)
    draw_haste_ball_energy(pygame, screen, ball, 1.0)
    pygame.Surface.assert_not_called()
    ball = SimpleNamespace(haste_strength=lambda: 0.5, haste_boost=0.7,
                           radius=32, x=100, y=100)
    draw_haste_ball_energy(pygame, screen, ball, 1.0)
    self.assertTrue(screen.blit.called)

  def test_gauge_highlights_follow_active_and_observed_effects(self):
    player = SimpleNamespace(heal_timer=0, shield_amount=0, giant_timer=0, speed_timer=0)
    self.assertEqual(gauge_effect_colors(player, False, False), (None, None))
    self.assertIsNotNone(gauge_effect_colors(player, True, False)[0])
    player.shield_amount = 10
    self.assertIsNotNone(gauge_effect_colors(player, False, False)[0])
    player.speed_timer = 1
    self.assertIsNotNone(gauge_effect_colors(player, False, False)[1])
    player.speed_timer = 0
    self.assertIsNotNone(gauge_effect_colors(player, False, True)[1])

  def test_smash_charge_progress_resets_until_maximum_stock(self):
    self.assertEqual(smash_charge_progress(0, 2), 0)
    self.assertEqual(smash_charge_progress(MAX_SP * 0.5, 2), 0.5)
    self.assertEqual(smash_charge_progress(MAX_SP, 2), 0)
    self.assertEqual(smash_charge_progress(MAX_SP * 1.5, 2), 0.5)
    self.assertEqual(smash_charge_progress(MAX_SP * 2, 2), 1)
    self.assertEqual(smash_charge_progress(MAX_SP, 1), 1)

  def test_smash_card_energy_bands_appear_when_ready(self):
    pygame = MagicMock()
    pygame.SRCALPHA = 1
    screen = MagicMock()
    _draw_smash_card(pygame, screen, 0, 0, 110, 85, False, 0, 1.0)
    pygame.draw.lines.assert_not_called()
    _draw_smash_card(pygame, screen, 0, 0, 110, 85, True, 0, 1.0)
    self.assertGreater(pygame.draw.lines.call_count, 0)

  def test_hit_flash_requires_hit_and_uses_observed_stamina_loss(self):
    tracker = HitImpactTracker()
    ball = SimpleNamespace(x=50, y=0, radius=32, last_touch_pid=1)
    player = SimpleNamespace(pid=1, stamina=50, hit_cooldown_timer=0,
                             radius=26, scale=1)
    tracker.update(ball, [player], [(0, 0)], 0.0)
    player.stamina = 49
    tracker.update(ball, [player], [(0, 0)], 0.1)
    self.assertEqual(tracker.flashes, [])
    player.stamina = 36
    player.hit_cooldown_timer = 0.18
    tracker.update(ball, [player], [(0, 0)], 0.2)
    self.assertEqual(len(tracker.flashes), 1)
    self.assertEqual(tracker.flashes[0][2], 13)
    tracker.update(ball, [player], [(0, 0)], 0.5)
    self.assertEqual(tracker.flashes, [])

  def test_hit_flash_does_not_appear_when_ball_is_far_away(self):
    tracker = HitImpactTracker()
    ball = SimpleNamespace(x=500, y=0, radius=32, last_touch_pid=1)
    player = SimpleNamespace(pid=1, stamina=50, hit_cooldown_timer=0,
                             radius=26, scale=1)
    tracker.update(ball, [player], [(0, 0)], 0.0)
    player.stamina = 40
    player.hit_cooldown_timer = 0.18
    tracker.update(ball, [player], [(0, 0)], 0.1)
    self.assertEqual(tracker.flashes, [])

  def test_normal_ball_has_no_added_energy(self):
    pygame = MagicMock()
    screen = MagicMock()
    ball = SimpleNamespace(is_smashed=False)
    draw_ball_energy(pygame, screen, ball, 1.0)
    draw_smash_lightning(pygame, screen, ball, 1.0)
    pygame.Surface.assert_not_called()
    screen.blit.assert_not_called()

  def test_lightning_extends_beyond_ball(self):
    pygame = MagicMock()
    pygame.SRCALPHA = 1
    screen = MagicMock()
    ball = SimpleNamespace(is_smashed=True, x=100, y=100, radius=32)
    draw_smash_lightning(pygame, screen, ball, 1.0)
    margin = round(ball.radius * 2.2)
    paths = [call.args[3] for call in pygame.draw.lines.call_args_list]
    self.assertTrue(any(math.hypot(x - margin, y - margin) > ball.radius
                        for path in paths for x, y in path))
    screen.blit.assert_called_once()

  def test_contact_sparks_require_sliding_contact(self):
    pygame = MagicMock()
    pygame.SRCALPHA = 1
    screen = MagicMock()
    ball = SimpleNamespace(x=50, y=0, vx=0, vy=0, radius=32, in_aura={1: True})
    player = SimpleNamespace(pid=1, vx=0, vy=0, radius=26, scale=1, is_broken=False)
    draw_contact_sparks(pygame, screen, ball, [player], 1.0, [(0, 0)])
    screen.blit.assert_not_called()
    player.vy = 200
    draw_contact_sparks(pygame, screen, ball, [player], 1.0, [(0, 0)])
    screen.blit.assert_called_once()
    screen.reset_mock()
    draw_contact_sparks(pygame, screen, ball, [player], 1.0, [(-50, 0)])
    screen.blit.assert_not_called()
    ball.in_aura[1] = False
    draw_contact_sparks(pygame, screen, ball, [player], 1.0, [(0, 0)])
    screen.blit.assert_not_called()

  def test_spin_wake_requires_spin(self):
    pygame = MagicMock()
    screen = MagicMock()
    ball = SimpleNamespace(curve_rate=0)
    draw_spin_wake(pygame, screen, ball, 1.0)
    pygame.Surface.assert_not_called()

  def test_impact_style_scales_with_damage(self):
    weak_color, weak_radius, weak_rays = impact_style(20)
    strong_color, strong_radius, strong_rays = impact_style(100)
    self.assertNotEqual(weak_color, strong_color)
    self.assertGreater(strong_radius, weak_radius)
    self.assertGreater(strong_rays, weak_rays)

  def test_faster_sliding_produces_more_sparks(self):
    pygame = MagicMock()
    pygame.SRCALPHA = 1
    ball = SimpleNamespace(x=50, y=0, vx=0, vy=0, radius=32, in_aura={1: True})
    player = SimpleNamespace(pid=1, vx=0, vy=80, radius=26, scale=1, is_broken=False)
    draw_contact_sparks(pygame, MagicMock(), ball, [player], 1.0, [(0, 0)])
    weak_count = pygame.draw.line.call_count
    pygame.draw.line.reset_mock()
    player.vy = 500
    draw_contact_sparks(pygame, MagicMock(), ball, [player], 1.0, [(0, 0)])
    self.assertGreater(pygame.draw.line.call_count, weak_count)

  def test_spin_arcs_follow_direction_and_strength(self):
    pygame = MagicMock()
    pygame.SRCALPHA = 1
    screen = MagicMock()
    ball = SimpleNamespace(curve_rate=0.2, spin_elapsed=0.4, radius=32, x=0, y=0)
    draw_spin_wake(pygame, screen, ball, 1.0)
    weak = pygame.draw.line.call_args_list[0].args[2:4]
    pygame.draw.line.reset_mock()
    ball.curve_rate = 0.8
    draw_spin_wake(pygame, screen, ball, 1.0)
    strong = pygame.draw.line.call_args_list[0].args[2:4]
    self.assertNotEqual(weak, strong)
    pygame.draw.line.reset_mock()
    ball.curve_rate = -0.8
    draw_spin_wake(pygame, screen, ball, 1.0)
    reverse = pygame.draw.line.call_args_list[0].args[2:4]
    self.assertNotEqual(strong, reverse)


if __name__ == "__main__":
  unittest.main()
