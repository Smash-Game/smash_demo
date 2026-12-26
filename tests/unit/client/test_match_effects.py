"""Presentation conditions for the smash-ball effect."""
import math
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

from smash_demo.client.presentation.effects import (
    DamageSkillTracker, DissolveOriginTracker, HasteVisualTracker, HitImpactTracker, WindSpinTracker, WindTrailTracker, draw_alcohol_bubbles, draw_ball_energy, draw_contact_sparks, draw_gem_core, draw_gem_light,
    draw_haste_ball_energy, draw_slime_aura, draw_slime_player, draw_slime_surface,
    draw_smash_lightning, draw_spark_burst, draw_spin_wake, draw_environment_reflections,
    environment_light_sources, ball_reflection_sources, gem_light_color, NEUTRAL_GEM_LIGHT, GemActivityTracker,
    impact_style,
)
from smash_demo.client.presentation.hud_renderer import (
    _draw_smash_card, _skill_display_state, _slot_skill_label, _skill_motif, _draw_skill_motif, gauge_effect_colors, smash_charge_progress,
)
from smash_demo.client.presentation.field_renderer import (
    _castle_light_sources, _draw_ball, _draw_castles, _draw_haste_effects,
    draw_miko_blessings, draw_power_ball_effect, draw_special_effect,
)
from smash_demo.shared.rules import (
    HASTE_WARP_RIFT_CLOSE_DURATION, HASTE_WARP_RIFT_CLOSED_HOLD_DURATION,
    HASTE_WARP_RIFT_FADE_DURATION,
    HASTE_WARP_TRAIL_DURATION,
)
from smash_demo.shared.rules import MAX_SP


class SmashEffectTests(unittest.TestCase):
  def test_grim_main_card_displays_smash_recharge_progress(self):
    player = SimpleNamespace(fixed_team=('Power', 'Speed', 'Grim Reaper'),
                             is_broken=False, grim_active=False, grim_smashes_remaining=2)
    ball = SimpleNamespace(game_level=1)
    self.assertEqual(_skill_display_state(player, ball, 2, 'Grim Reaper', 0), ('SM 0/2', 0.0))
    player.grim_smashes_remaining = 1
    self.assertEqual(_skill_display_state(player, ball, 2, 'Grim Reaper', 0), ('SM 1/2', 0.5))
    player.grim_smashes_remaining = 0
    player.grim_active = True
    self.assertEqual(_skill_display_state(player, ball, 2, 'Grim Reaper', 0), ('ACTIVE', 1.0))
    player.grim_active = False
    self.assertEqual(_skill_display_state(player, ball, 2, 'Grim Reaper', 0), ('READY', 1.0))

  def test_blessing_card_glyphs_have_no_frame_or_glow_when_cooling(self):
    import pygame
    pygame.font.init()
    for skill in ('MikoPower', 'MikoGuard', 'MikoHeal'):
      with self.subTest(skill=skill):
        motif = _skill_motif(pygame, skill)
        pixels = [motif.get_at((x, y)) for y in range(64) for x in range(64)
                  if motif.get_at((x, y)).a > 0]
        self.assertTrue(pixels)
        self.assertTrue(all(pixel.r == pixel.g == pixel.b for pixel in pixels))
        for point in ((7, 7), (56, 7), (7, 56), (56, 56)):
          self.assertEqual(motif.get_at(point).a, 0)
        screen = pygame.Surface((180, 140), pygame.SRCALPHA)
        with patch('smash_demo.client.presentation.hud_renderer._draw_motif_emission') as emission:
          _draw_skill_motif(pygame, screen, 10, 10, 150, 110, skill, (245, 195, 215),
                            1.0, False, True, glow_opacity=1)
        emission.assert_not_called()
        self.assertGreater(pygame.mask.from_surface(screen, 1).count(), 0)

  def test_miko_active_blessing_is_visible_and_next_blessing_is_distinct(self):
    import pygame
    pygame.font.init()
    player = SimpleNamespace(miko_timers=[0, 0, 0], miko_next=1, radius=26, scale=1)
    self.assertEqual(_slot_skill_label(player, 2, 'Shrine Maiden', 0, False, use_jp=False), 'Shrine Maiden')
    self.assertEqual(_slot_skill_label(player, 2, 'Shrine Maiden', 0, False, use_jp=True), 'Shrine Maiden')
    self.assertEqual(_slot_skill_label(player, 0, 'Shrine Maiden', 0, False), 'Shrine Maiden')
    surfaces = []
    for index in range(3):
      player.miko_timers = [8 if n == index else 0 for n in range(3)]
      screen = pygame.Surface((220, 220))
      draw_miko_blessings(pygame, screen, player, (110, 100), 1.0)
      surfaces.append(pygame.image.tobytes(screen, 'RGB'))
      self.assertEqual(player.miko_timers[index], 8)
    self.assertEqual(len(set(surfaces)), 3)
    screen = pygame.Surface((220, 220))
    player.miko_timers = [0, 0, 0]
    draw_miko_blessings(pygame, screen, player, (110, 100), 1.0)
    self.assertNotIn(pygame.image.tobytes(screen, 'RGB'), surfaces)

  def test_main_cooldown_gauges_use_character_duration(self):
    for skill, cooldown in (('Giant', 16), ('Power', 14)):
      with self.subTest(skill=skill):
        player = SimpleNamespace(fixed_team=('Speed', 'Haste', skill),
                                 booom_flinch_timer=0, is_broken=False)
        remaining = cooldown / 2
        state, progress = _skill_display_state(player, None, 2, skill, remaining)
        self.assertEqual(state, f'{remaining:.1f}s')
        self.assertEqual(progress, 0.5)

  def test_haste_second_stage_shows_sealed_only_for_own_smash(self):
    player = SimpleNamespace(pid=1, fixed_team=('Power', 'Speed', 'Haste'),
                             haste_rift=[100, 100], booom_flinch_timer=0, is_broken=False)
    ball = SimpleNamespace(smash_owner=1)
    self.assertEqual(_skill_display_state(player, ball, 2, 'Haste', 0)[0], 'SEALED')
    self.assertNotEqual(_skill_display_state(player, ball, 2, 'Haste', 2)[0], 'SEALED')
    ball.smash_owner = 2
    self.assertEqual(_skill_display_state(player, ball, 2, 'Haste', 0)[0], 'READY')
    player.haste_rift = None
    ball.smash_owner = 1
    self.assertEqual(_skill_display_state(player, ball, 2, 'Haste', 0)[0], 'READY')

  def test_smash_card_shows_sealed_for_own_haste_slash_and_boost(self):
    player = SimpleNamespace(pid=1, sp=MAX_SP, haste_slash=[100, 100, 0.1, False])
    ball = SimpleNamespace(is_smashed=False, haste_boost=0, last_touch_pid=None,
                           haste_distance=0, scale=1)
    self.assertEqual(_skill_display_state(player, ball, 3, 'Smash Ball', 0)[0], 'SEALED')
    player.haste_slash = None
    ball.haste_boost, ball.last_touch_pid = 1, 1
    self.assertEqual(_skill_display_state(player, ball, 3, 'Smash Ball', 0)[0], 'SEALED')
    ball.last_touch_pid = 2
    self.assertEqual(_skill_display_state(player, ball, 3, 'Smash Ball', 0)[0], 'READY')

  def test_alcohol_bubbles_increase_with_level_and_are_reproducible(self):
    pg, screen = MagicMock(), MagicMock()
    player = SimpleNamespace(pid=1, alcohol=0, radius=26, core_radius=0, scale=1)
    draw_alcohol_bubbles(pg, screen, player, (100, 120), 1)
    pg.Surface.assert_not_called()
    player.alcohol = 25
    draw_alcohol_bubbles(pg, screen, player, (100, 120), 1)
    low_count = pg.draw.circle.call_count
    self.assertGreater(low_count, 0)
    pg.draw.circle.reset_mock()
    player.alcohol = 100
    draw_alcohol_bubbles(pg, screen, player, (100, 120), 1)
    high_calls = list(pg.draw.circle.call_args_list)
    self.assertGreater(len(high_calls), low_count * 4)
    pg.draw.circle.reset_mock()
    draw_alcohol_bubbles(pg, screen, player, (100, 120), 1)
    self.assertEqual(pg.draw.circle.call_args_list, high_calls)

  def test_dissolve_origins_follow_then_stay_put_and_reset(self):
    tracker = DissolveOriginTracker()
    for key, style in ((('player', 'Power'), 'Power'), (('player', 'Rainbless'), 'Rainbless'),
                       (('ball', 'Power'), 'Power')):
      with self.subTest(style=key):
        self.assertIsNone(tracker.update(key, 2, style, (10, 20)))
        self.assertEqual(tracker.update(key, 0.7, style, (30, 40)), (30, 40))
        self.assertEqual(tracker.update(key, 0.55, style, (50, 60)), (50, 60))
        self.assertEqual(tracker.update(key, 0.35, style, (65, 75)), (65, 75))
        self.assertEqual(tracker.update(key, 0.2, style, (80, 90)), (65, 75))
        self.assertIsNone(tracker.update(key, 0, style, (80, 90)))
        self.assertEqual(tracker.update(key, 0.4, style, (100, 110)), (100, 110))

  def test_fading_power_and_rain_use_the_detached_origin(self):
    pg = MagicMock()
    for skill, timer in (('Power', 'power_timer'), ('Rainbless', 'heal_timer')):
      with self.subTest(skill=skill):
        screen = MagicMock()
        player = SimpleNamespace(pid=1, fixed_team=('Speed', 'Giant', skill),
                                 power_timer=0, heal_timer=0, radius=26, scale=1, x=200, y=250)
        setattr(player, timer, 0.4)
        draw_special_effect(pg, screen, player, 1, dissolve_origin=(100, 100))
        first_position = screen.blit.call_args_list[0].args[1]
        ring_position = screen.blit.call_args_list[-1].args[1]
        player.x, player.y = 400, 450
        screen.reset_mock()
        draw_special_effect(pg, screen, player, 1, dissolve_origin=(100, 100))
        self.assertEqual(screen.blit.call_args_list[0].args[1], first_position)
        if skill == 'Power':
          new_ring_position = screen.blit.call_args_list[-1].args[1]
          self.assertEqual((new_ring_position[0] - ring_position[0],
                            new_ring_position[1] - ring_position[1]), (200, 200))

  def test_fading_ball_flames_use_the_detached_origin(self):
    pg, screen = MagicMock(), MagicMock()
    ball = SimpleNamespace(x=200, y=250, radius=32)
    players = [SimpleNamespace(power_timer=0.4, basic_power_timer=0)]
    draw_power_ball_effect(pg, screen, ball, players, 1, dissolve_origin=(100, 100))
    first_position = screen.blit.call_args_list[0].args[1]
    ring_position = screen.blit.call_args_list[-1].args[1]
    ball.x, ball.y = 400, 450
    screen.reset_mock()
    draw_power_ball_effect(pg, screen, ball, players, 1, dissolve_origin=(100, 100))
    self.assertEqual(screen.blit.call_args_list[0].args[1], first_position)
    new_ring_position = screen.blit.call_args_list[-1].args[1]
    self.assertEqual((new_ring_position[0] - ring_position[0],
                      new_ring_position[1] - ring_position[1]), (200, 200))

  def test_elemental_effects_fade_smoothly_near_the_end(self):
    from smash_demo.client.presentation.effects import visual_effect_fade
    for style in ('Power', 'Rainbless', 'Speed', 'Giant', 'Haste', 'Booom', 'Drinker'):
      self.assertEqual(visual_effect_fade(0, style), 0)
      self.assertEqual(visual_effect_fade(2, style), 1)
      self.assertGreater(visual_effect_fade(0.1, style), 0)
      self.assertLess(visual_effect_fade(0.1, style), 1)
    self.assertEqual(visual_effect_fade(0.1, 'HasteSlash'), 1)
    self.assertGreater(visual_effect_fade(0.025, 'HasteSlash'), 0)
    self.assertLess(visual_effect_fade(0.025, 'HasteSlash'), 1)

  def test_skill_display_state_distinguishes_ready_charge_and_restrictions(self):
    player = SimpleNamespace(fixed_team=('Power', 'Speed', 'Drinker'), sp=20,
                             drinker_bottles=0, drinker_charge=0,
                             has_basic_uses=lambda index: index != 0,
                             is_broken=False, booom_flinch_timer=0)
    ball = SimpleNamespace(is_smashed=False, booom_owner=None)
    self.assertEqual(_skill_display_state(player, ball, 0, 'Power', 0)[0], 'OUT')
    self.assertEqual(_skill_display_state(player, ball, 1, 'Speed', 4)[0], '4.0s')
    self.assertEqual(_skill_display_state(player, ball, 2, 'Drinker', 0)[0], 'CHARGE')
    self.assertEqual(_skill_display_state(player, ball, 3, 'Smash Ball', 0), ('CHARGE', 0.4))
    player.sp = MAX_SP
    self.assertEqual(_skill_display_state(player, ball, 3, 'Smash Ball', 0)[0], 'READY')
    ball.is_smashed = True
    self.assertEqual(_skill_display_state(player, ball, 3, 'Smash Ball', 0)[0], 'ACTIVE')
    player.is_broken = True
    self.assertEqual(_skill_display_state(player, ball, 2, 'Booom', 0, True)[0], 'BREAK')

  def test_smash_inner_light_is_brighter_and_wider(self):
    from smash_demo.client.presentation.effects import _ball_inner_light
    pg = MagicMock()
    _ball_inner_light.cache_clear()
    self.addCleanup(_ball_inner_light.cache_clear)
    color = (190, 105, 245)
    _ball_inner_light(pg, 32, color)
    normal = pg.image.frombuffer.call_args.args[0]
    _ball_inner_light(pg, 32, color, True)
    strong = pg.image.frombuffer.call_args.args[0]
    for x, y in ((32, 32), (43, 32)):
      offset = (y * 64 + x) * 4
      self.assertGreater(strong[offset + 3], normal[offset + 3])
      self.assertEqual(strong[offset:offset + 3], bytes(color))
    self.assertEqual(strong[3], 0)

  def test_smash_keeps_normal_ball_material_and_external_reflections(self):
    ball = SimpleNamespace(x=100, y=120, radius=20, img=None, is_smashed=False,
                           haste_strength=lambda: 0, booom_owner=None, booom_blast=None)
    lights = [(0, 0, 10, (255, 0, 0), 0.5)]
    with patch('smash_demo.client.presentation.field_renderer.draw_slime_ball') as material, \
         patch('smash_demo.client.presentation.field_renderer.draw_smash_lightning') as lightning, \
         patch('smash_demo.client.presentation.field_renderer.draw_ball_energy'), \
         patch('smash_demo.client.presentation.field_renderer.draw_haste_ball_energy'), \
         patch('smash_demo.client.presentation.field_renderer.draw_power_ball_effect'), \
         patch('smash_demo.client.presentation.field_renderer.draw_spin_wake'):
      pg, screen = MagicMock(), MagicMock()
      _draw_ball(pg, screen, ball, [], 1, lights)
      lightning.assert_not_called()
      ball.is_smashed = True
      _draw_ball(pg, screen, ball, [], 1, lights)
      self.assertEqual(material.call_count, 2)
      self.assertEqual(material.call_args.args[-1], lights)
      lightning.assert_called_once()
      ball.img = MagicMock()
      _draw_ball(pg, screen, ball, [], 1, lights)
      self.assertEqual(material.call_count, 2)
      ball.img.get_rect.assert_called_once_with(center=(100, 120))

  def test_ball_receives_player_and_external_lights_without_its_own_light(self):
    from smash_demo.client.presentation.theme import SKILL_COLORS
    player = SimpleNamespace(pid=1, is_broken=False, core_radius=15,
                             fixed_team=("Speed", "Giant", "Power"))
    ball_light = (100, 100, 32, (245, 247, 255), 0.18)
    blast_light = (200, 100, 30, (255, 160, 65), 0.8)
    quiet = ball_reflection_sources([ball_light, blast_light], [player], [(40, 60)], {1: 0})
    active = ball_reflection_sources([ball_light, blast_light], [player], [(40, 60)], {1: 1})
    self.assertNotIn(ball_light, quiet)
    self.assertEqual(quiet[0], blast_light)
    self.assertEqual(quiet[1][:4], (40, 60, 15, SKILL_COLORS["Power"]))
    self.assertGreater(active[1][4], quiet[1][4])
    player.is_broken = True
    self.assertEqual(ball_reflection_sources([ball_light], [player], [(40, 60)], {}), [])

  def test_castles_draw_with_actual_client_state(self):
    from smash_demo.client.app.state import ClientAppState
    state = ClientAppState()
    state.p1 = SimpleNamespace(fixed_team=("Power", "Rainbless", "Speed"))
    state.p2 = SimpleNamespace(fixed_team=("Power", "Rainbless", "Giant"))
    geom = SimpleNamespace(field_left=20, field_right=820, field_top=30, field_height=101)
    pygame = MagicMock()
    _draw_castles(pygame, MagicMock(), geom, state)
    self.assertEqual(pygame.draw.rect.call_count, 6)

  def test_castles_use_main_skill_colors_and_doubles_seats(self):
    from smash_demo.client.presentation.theme import SKILL_COLORS
    pygame, screen = MagicMock(), MagicMock()
    geom = SimpleNamespace(field_left=20, field_right=820, field_top=30, field_height=101)
    def player(skill):
      return SimpleNamespace(fixed_team=("sub1", "sub2", skill))
    state = SimpleNamespace(p1=player("Power"), p2=player("Haste"),
                            extra_players=[player("Speed"), player("Giant")],
                            doubles_mode=True, online_mode=False)
    _draw_castles(pygame, screen, geom, state)
    calls = pygame.draw.rect.call_args_list[2::3]
    self.assertEqual([call.args[1] for call in calls], [
        tuple(round(c * 0.7) for c in SKILL_COLORS[skill])
        for skill in ("Power", "Speed", "Haste", "Giant")])
    self.assertEqual([call.args[2] for call in calls], [
        (9, 30, 4, 50), (9, 80, 4, 51),
        (827, 30, 4, 50), (827, 80, 4, 51)])
    lights = _castle_light_sources(geom, state)
    self.assertEqual([light[3] for light in lights], [
        SKILL_COLORS['Power'], SKILL_COLORS['Speed'],
        SKILL_COLORS['Haste'], SKILL_COLORS['Giant']])
    self.assertEqual([light[1] for light in lights], [55, 105.5, 55, 105.5])
    pygame.draw.rect.reset_mock()
    state.doubles_mode = False
    state.p1.fixed_team = None
    _draw_castles(pygame, screen, geom, state)
    self.assertEqual([call.args[1] for call in pygame.draw.rect.call_args_list[2::3]],
                     [tuple(round(c * 0.7) for c in color)
                      for color in (NEUTRAL_GEM_LIGHT, SKILL_COLORS["Haste"])])

  def test_power_sub_does_not_draw_player_flames(self):
    pygame, screen = MagicMock(), MagicMock()
    player = SimpleNamespace(fixed_team=('Power', 'Giant', 'Speed'), power_timer=0,
                             basic_power_timer=0, speed_timer=0,
                             radius=26, scale=1, x=200, y=250)
    draw_special_effect(pygame, screen, player, 1)
    pygame.Surface.assert_not_called()
    player.basic_power_timer = 1
    draw_special_effect(pygame, screen, player, 1)
    pygame.Surface.assert_not_called()
    pygame.draw.ellipse.assert_not_called()

  def test_sub_skill_adds_a_brief_light_but_main_skill_does_not(self):
    from smash_demo.client.presentation.theme import SKILL_COLORS
    player = SimpleNamespace(pid=1, is_broken=False, fixed_team=("Power", "Speed", "Giant"),
                             radius=26, slot_cooldowns=[0, 0, 0], basic_uses=[3, 3])
    tracker = GemActivityTracker()
    tracker.update([player], 0)
    player.slot_cooldowns[2] = 5
    tracker.update([player], 0.1)
    self.assertEqual(tracker.sub_light_sources([player], [(100, 100)], 0.1), [])
    player.slot_cooldowns[:2] = [1, 1]
    player.basic_uses[0] -= 1
    tracker.update([player], 1)
    light = tracker.sub_light_sources([player], [(100, 100)], 1)[0]
    self.assertEqual(light[3], SKILL_COLORS["Power"])
    self.assertLess(tracker.sub_light_sources([player], [(100, 100)], 1.3)[0][4], light[4])
    self.assertEqual(tracker.sub_light_sources([player], [(100, 100)], 1.7), [])
    player.slot_cooldowns[:2] = [0, 0]
    tracker.update([player], 2)
    player.slot_cooldowns[:2] = [1, 1]
    tracker.update([player], 3)
    self.assertEqual(tracker.sub_light_sources([player], [(100, 100)], 3)[0][3], SKILL_COLORS["Speed"])

  def test_gem_activity_flashes_on_skill_and_smash_then_fades(self):
    player = SimpleNamespace(pid=1, is_broken=False, skill_cooldown=0,
                             slot_cooldowns=[0, 0, 0], sp=50, drinker_bottles=3)
    tracker = GemActivityTracker()
    self.assertEqual(tracker.update([player], 0)[1], 0)
    player.slot_cooldowns[2] = 5
    self.assertEqual(tracker.update([player], 1)[1], 1)
    player.slot_cooldowns[2] = 4.8
    self.assertLess(tracker.update([player], 1.3)[1], 1)
    self.assertEqual(tracker.update([player], 1.8)[1], 0)
    player.sp = 0
    self.assertEqual(tracker.update([player], 2)[1], 1)
    player.is_broken = True
    self.assertEqual(tracker.update([player], 2.1)[1], 0)

  def test_gem_activity_sustains_for_buffs_and_tracks_bottle_use(self):
    player = SimpleNamespace(pid=1, is_broken=False, power_timer=2,
                             slot_cooldowns=[0, 0, 0], drinker_bottles=3)
    tracker = GemActivityTracker()
    self.assertAlmostEqual(tracker.update([player], 0)[1], 0.60)
    player.power_timer = 0
    player.drinker_bottles = 2
    self.assertEqual(tracker.update([player], 1)[1], 1)

  def test_orb_internal_light_expands_when_skill_activates(self):
    from smash_demo.client.presentation.effects import _orb_pixels
    color = (255, 85, 85)
    quiet = _orb_pixels(color, True, 64, 0)
    active = _orb_pixels(color, True, 64, 1)
    offset = (38 * 64 + 44) * 4
    self.assertGreater(active[offset], quiet[offset])
    self.assertEqual(quiet[3], active[3])

  def test_activation_strengthens_core_halo_without_alpha_overflow(self):
    player = SimpleNamespace(pid=1, is_broken=False, fixed_team=None,
                             radius=50, core_radius=15)
    with patch('smash_demo.client.presentation.effects._gem_halo') as halo, \
         patch('smash_demo.client.presentation.effects._scattered_light') as scattered:
      draw_gem_light(MagicMock(), MagicMock(), player, (100, 100), 0, 0)
      quiet_radius, quiet_intensity = halo.call_args.args[1], halo.call_args.args[3]
      draw_gem_light(MagicMock(), MagicMock(), player, (100, 100), 0, 1)
      self.assertGreater(halo.call_args.args[1], quiet_radius)
      self.assertGreater(halo.call_args.args[3], quiet_intensity)
      self.assertEqual(scattered.return_value.set_alpha.call_args.args[0], 255)

  def test_gem_light_follows_main_skill_not_player_number(self):
    from smash_demo.client.presentation.theme import SKILL_COLORS
    left = SimpleNamespace(pid=1, color=(70, 150, 255), fixed_team=("Speed", "Giant", "Power"))
    right = SimpleNamespace(pid=2, color=(255, 85, 85), fixed_team=("Giant", "Speed", "Power"))
    self.assertEqual(gem_light_color(left), SKILL_COLORS["Power"])
    self.assertEqual(gem_light_color(left), gem_light_color(right))
    right.fixed_team = ("Power", "Speed", "Haste")
    self.assertEqual(gem_light_color(right), SKILL_COLORS["Haste"])
    right.fixed_team = None
    self.assertEqual(gem_light_color(right), NEUTRAL_GEM_LIGHT)

  def test_environment_light_uses_ball_state_and_active_skill(self):
    ball = SimpleNamespace(x=200, y=80, radius=20, is_smashed=False,
                           haste_strength=lambda: 0, booom_owner=None, booom_blast=None)
    player = SimpleNamespace(pid=1, fixed_team=(None, None, "Power"), is_broken=False,
                             radius=26, power_timer=1, basic_power_timer=0)
    sources = environment_light_sources(ball, [player])
    self.assertEqual(sources[0][3], (255, 140, 55))
    self.assertEqual(len(sources), 1)
    ball.is_smashed = True
    ball.booom_blast = (100, 120, 40, 0.2)
    self.assertEqual(environment_light_sources(ball, [player])[0][3], (190, 105, 245))
    self.assertEqual(len(environment_light_sources(ball, [player])), 2)
    player.is_broken = True
    self.assertEqual(len(environment_light_sources(ball, [player])), 2)

  def test_light_sources_respond_to_normal_ball_smash_and_skill_effects(self):
    ball = SimpleNamespace(x=100, y=100, radius=20, is_smashed=False,
                           haste_strength=lambda: 0, booom_owner=None, booom_blast=None)
    player = SimpleNamespace(pid=1, fixed_team=None, is_broken=False,
                             radius=26, power_timer=0, basic_power_timer=0)
    normal = environment_light_sources(ball, [player])
    ball.is_smashed = True
    smashed = environment_light_sources(ball, [player])
    self.assertGreater(smashed[0][4], normal[0][4])
    player.speed_timer = 2
    player.haste_slash = (70, 80, 0.3, False)
    active = environment_light_sources(ball, [player])
    self.assertEqual(len(active), 2)
    self.assertEqual(active[1][:2], (70, 80))
    player.speed_timer = 0.05
    self.assertEqual(environment_light_sources(ball, [player]), active)

  def test_surface_light_falls_off_and_tracks_strongest_source(self):
    from smash_demo.client.presentation.effects import _received_light
    sources = [(0, 0, 10, (255, 60, 40), 0.8),
               (200, 0, 10, (100, 80, 255), 1.0)]
    color, near = _received_light((0, 0), sources)
    self.assertEqual(color, (255, 60, 40))
    self.assertGreater(near, _received_light((75, 0), sources)[1])
    self.assertEqual(_received_light((600, 0), sources)[1], 0)

  def test_environment_reflection_fades_with_distance_and_tracks_direction(self):
    pygame, screen = MagicMock(), MagicMock()
    player = SimpleNamespace(radius=26, is_broken=False)
    with patch("smash_demo.client.presentation.effects._environment_reflection") as texture:
      source = (80, 0, 10, (255, 100, 50), 0.8)
      draw_environment_reflections(pygame, screen, player, (0, 0), [source])
      rotated = pygame.transform.rotate.return_value
      near_alpha = rotated.set_alpha.call_args.args[0]
      self.assertEqual(pygame.transform.rotate.call_args.args[1], 0)
      draw_environment_reflections(pygame, screen, player, (0, 0), [(0, 120, 10, source[3], 0.8)])
      self.assertLess(rotated.set_alpha.call_args.args[0], near_alpha)
      self.assertEqual(pygame.transform.rotate.call_args.args[1], -90)
      texture.reset_mock()
      draw_environment_reflections(pygame, screen, player, (0, 0), [(500, 0, 10, source[3], 0.8)])
      texture.assert_not_called()
      player.is_broken = True
      draw_environment_reflections(pygame, screen, player, (0, 0), [source])
      texture.assert_not_called()

  def test_slime_aura_retains_actual_radius_and_animates_with_time(self):
    pygame = MagicMock()
    pygame.SRCALPHA = 1
    screen = MagicMock()
    player = SimpleNamespace(radius=26, color=(70, 150, 255), is_broken=False, pid=1)
    draw_slime_aura(pygame, screen, player, (200, 250), 0.0)
    self.assertEqual(pygame.transform.smoothscale.call_args.args[1], (54, 54))
    self.assertEqual(pygame.draw.circle.call_args_list[0].args[3], 26)
    draw_slime_surface(pygame, screen, player, (200, 250), 0.0)
    early_bubble = pygame.draw.circle.call_args_list[2].args[2]
    self.assertEqual(screen.blit.call_count, 2)
    pygame.draw.circle.reset_mock()
    draw_slime_surface(pygame, screen, player, (200, 250), 1.0)
    self.assertNotEqual(early_bubble, pygame.draw.circle.call_args_list[1].args[2])

  def test_slime_surface_is_drawn_over_the_gem(self):
    with patch("smash_demo.client.presentation.effects.draw_gem_spill") as spill, \
         patch("smash_demo.client.presentation.effects.draw_slime_aura") as body, \
         patch("smash_demo.client.presentation.effects.draw_gem_light") as light, \
         patch("smash_demo.client.presentation.effects.draw_gem_core") as core, \
         patch("smash_demo.client.presentation.effects.draw_slime_surface") as surface:
      calls = MagicMock()
      calls.attach_mock(spill, "spill")
      calls.attach_mock(body, "body")
      calls.attach_mock(light, "light")
      calls.attach_mock(core, "core")
      calls.attach_mock(surface, "surface")
      draw_slime_player(None, None, SimpleNamespace(img=True, is_broken=True), (100, 100), 1.0)
    self.assertEqual([call[0] for call in calls.mock_calls], ["spill", "body", "light", "core", "surface"])

  def test_gem_light_is_bounded_by_aura_and_disabled_during_break(self):
    pygame = MagicMock()
    screen = MagicMock()
    player = SimpleNamespace(radius=26, core_radius=15, color=(70, 150, 255),
                             is_broken=False, pid=1)
    with patch("smash_demo.client.presentation.effects._gem_halo") as halo, \
         patch("smash_demo.client.presentation.effects._scattered_light") as scattered:
      draw_gem_light(pygame, screen, player, (200, 250), 0.0)
      self.assertLess(halo.call_args.args[1], player.radius)
      self.assertEqual(scattered.call_args.args[1:3], (26, 15))
      scattered.return_value.set_alpha.assert_called_once_with(round(165 + 9 * math.sin(1)))
      player.radius = 78
      draw_gem_light(pygame, screen, player, (200, 250), 0.0)
      self.assertEqual(halo.call_args.args[1], 26)
      self.assertEqual(scattered.call_args.args[1:3], (78, 15))
      player.is_broken = True
      halo.reset_mock()
      scattered.reset_mock()
      draw_gem_light(pygame, screen, player, (200, 250), 0.0)
      halo.assert_not_called()
      scattered.assert_not_called()

  def test_gem_halo_fades_from_center_to_edge(self):
    from smash_demo.client.presentation.effects import _gem_halo
    pygame = MagicMock()
    _gem_halo.cache_clear()
    self.addCleanup(_gem_halo.cache_clear)
    _gem_halo(pygame, 25, (70, 150, 255), 8)
    pixels = pygame.image.frombuffer.call_args.args[0]
    def alpha(x, y):
      return pixels[(y * 96 + x) * 4 + 3]
    self.assertGreater(alpha(48, 48), alpha(72, 48))
    self.assertGreater(alpha(72, 48), alpha(94, 48))
    self.assertEqual(alpha(0, 0), 0)

  def test_slime_texture_is_reproducible_and_transparent(self):
    from smash_demo.client.presentation.effects import _slime_pixels
    matter = _slime_pixels(32)
    self.assertEqual(matter, _slime_pixels(32))
    self.assertEqual(matter[3], 0)
    center = (16 * 32 + 16) * 4
    self.assertEqual(matter[center], matter[center + 1])
    self.assertEqual(matter[center + 1], matter[center + 2])
    self.assertLess(matter[center], 32)
    center_alpha = matter[center + 3]
    self.assertGreater(center_alpha, 0)
    self.assertLess(center_alpha, 128)

  def test_scattered_light_uses_core_color_and_falls_off_with_distance(self):
    from smash_demo.client.presentation.effects import _scattered_light_pixels
    blue = _scattered_light_pixels((70, 150, 255), 0.58, 96)
    red = _scattered_light_pixels((255, 85, 85), 0.58, 96)
    giant = _scattered_light_pixels((70, 150, 255), 0.19, 96)
    center = (48 * 96 + 48) * 4
    outer = (48 * 96 + 82) * 4
    self.assertGreater(blue[center + 2], blue[center])
    self.assertGreater(red[center], red[center + 2])
    self.assertGreater(blue[center + 3], blue[outer + 3])
    self.assertGreater(blue[outer + 3], giant[outer + 3])

  def test_orb_is_round_and_brighter_when_active(self):
    from smash_demo.client.presentation.effects import _orb_pixels
    blue = _orb_pixels((70, 150, 255), True, 32)
    broken = _orb_pixels((70, 150, 255), False, 32)
    self.assertEqual(blue[3], 0)
    center = (16 * 32 + 16) * 4
    self.assertGreater(blue[center + 3], 180)
    self.assertLess(blue[center + 3], 240)
    self.assertGreater(sum(blue[center:center + 3]), sum(broken[center:center + 3]))

  def test_giant_changes_aura_radius_without_enlarging_the_gem(self):
    pygame = MagicMock()
    player = SimpleNamespace(core_radius=15, radius=26, color=(70, 150, 255),
                             is_broken=False, pid=1, img=None)
    with patch("smash_demo.client.presentation.effects._gem_body") as gem:
      draw_gem_core(pygame, MagicMock(), player, (200, 250), 0.0)
      player.radius = 78
      draw_gem_core(pygame, MagicMock(), player, (200, 250), 0.0)
    self.assertEqual([call.args[1] for call in gem.call_args_list], [15, 15])

  def test_gem_core_preserves_images_and_marks_break_state(self):
    pygame = MagicMock()
    screen = MagicMock()
    player = SimpleNamespace(core_radius=15, color=(70, 150, 255),
                             is_broken=False, pid=1, img=None)
    draw_gem_core(pygame, screen, player, (200, 250), 0.0)
    pygame.image.frombuffer.assert_called_once()
    pygame.draw.circle.assert_not_called()
    player.is_broken = True
    pygame.draw.circle.reset_mock()
    draw_gem_core(pygame, screen, player, (200, 250), 0.0)
    pygame.draw.circle.assert_not_called()
    player.img = MagicMock()
    pygame.draw.polygon.reset_mock()
    screen.reset_mock()
    draw_gem_core(pygame, screen, player, (200, 250), 0.0)
    screen.blit.assert_called_once()
    pygame.draw.polygon.assert_not_called()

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
    pygame.draw.ellipse.assert_not_called()
    self.assertGreater(pygame.draw.circle.call_count, 0)
    pygame.draw.circle.reset_mock()
    pygame.draw.ellipse.reset_mock()
    draw_power_ball_effect(pygame, screen, ball, [left, right], 1.0, foreground=True)
    pygame.draw.ellipse.assert_not_called()
    pygame.draw.circle.assert_not_called()
    left.power_timer = 1
    draw_power_ball_effect(pygame, screen, ball, [left, right], 1.0)
    self.assertGreater(pygame.draw.ellipse.call_count, 0)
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

  def test_speed_wind_lingers_at_end_position_then_expires(self):
    tracker = WindTrailTracker()
    player = SimpleNamespace(pid=1, fixed_team=('Power', 'Giant', 'Speed'),
                             speed_timer=1.4, scale=1, radius=26, vx=20, vy=0)
    tracker.update([player], [(100, 100)], 0)
    player.speed_timer = 1.2
    player.vx = -20
    tracker.update([player], [(120, 120)], 0.2)
    self.assertEqual(tracker.dissipating[1][1:3], [120, 120])
    self.assertEqual(tracker.dissipating[1][4:6], [20, 0])
    player.speed_timer = 1.0
    tracker.update([player], [(140, 140)], 0.4)
    self.assertEqual(tracker.dissipating[1][1:3], [140, 140])
    self.assertTrue(tracker.dissipating[1][7])
    player.speed_timer = 0.6
    tracker.update([player], [(150, 150)], 0.8)
    self.assertEqual(tracker.dissipating[1][1:3], [140, 140])
    player.speed_timer = 0
    tracker.update([player], [(160, 160)], 1.4)
    self.assertEqual(tracker.dissipating[1][1:3], [140, 140])
    tracker.update([player], [(150, 150)], 2.0)
    self.assertIn(1, tracker.dissipating)
    tracker.update([player], [(150, 150)], 2.4)
    self.assertNotIn(1, tracker.dissipating)

  def test_fading_speed_draws_no_second_aura_over_the_unfolding_wind(self):
    pygame, screen = MagicMock(), MagicMock()
    player = SimpleNamespace(pid=1, fixed_team=('Power', 'Giant', 'Speed'),
                             speed_timer=0.5, vx=100, vy=0, radius=26, scale=1, x=200, y=250)
    tail = [0, 100, 100, 52, 0, 100]
    draw_special_effect(pygame, screen, player, 1, tail)
    screen.blit.assert_not_called()

  def test_wind_strands_share_the_same_draw_origin(self):
    from smash_demo.client.presentation.effects import _draw_wind_release
    pygame, screen = MagicMock(), MagicMock()
    _draw_wind_release(pygame, screen, (100, 200), 52, 0.4, elapsed=1)
    self.assertEqual(screen.blit.call_count, 4)
    self.assertEqual(len({call.args[1] for call in screen.blit.call_args_list}), 1)

  def test_wind_strands_keep_circulating_and_fade_at_different_times(self):
    from smash_demo.client.presentation.effects import _wind_release_paths, _wind_strand_progress
    ring = _wind_release_paths(52, 0, (2, 0), elapsed=1)
    rotating = _wind_release_paths(52, 0, (2, 0), elapsed=1.1)
    streams = _wind_release_paths(52, 0.8, (2, 0), elapsed=1)
    self.assertEqual(len(ring), 4)
    self.assertNotEqual(ring[0][0], rotating[0][0])
    self.assertAlmostEqual(ring[0][0][0], math.cos(1.5) * 38)
    self.assertAlmostEqual(ring[0][0][1], math.sin(1.5) * 26 * 0.58)
    for before, after in zip(ring, _wind_release_paths(52, 0.7, (2, 0), elapsed=1)):
      self.assertGreater(math.dist(after[0], after[-1]), math.dist(before[0], before[-1]))
    self.assertNotEqual(streams[0], streams[2])
    self.assertNotEqual(streams[1], streams[3])
    self.assertGreater(sum(p[0] for line in streams for p in line), 0)
    self.assertLess(sum(p[1] for line in streams for p in line), 0)
    self.assertGreater(sum(p[0] for line in streams for p in line) / 64, 52 * 1.1)
    self.assertLess(sum(p[1] for line in streams for p in line) / 64, -52 * 0.85)
    centers = [(sum(x for x, _ in line) / len(line), sum(y for _, y in line) / len(line))
               for line in streams]
    self.assertGreater(max(x for x, _ in centers) - min(x for x, _ in centers), 52 * 0.15)
    self.assertGreater(max(y for _, y in centers) - min(y for _, y in centers), 52 * 0.15)
    streams_later = _wind_release_paths(52, 0.8, (2, 0), elapsed=1.1)
    self.assertNotEqual(streams[3], streams_later[3])
    self.assertEqual(_wind_strand_progress(0.9, 0), 1)
    self.assertLess(_wind_strand_progress(0.9, 1), 1)
    self.assertEqual(_wind_strand_progress(0.9, 2), 1)
    self.assertLess(_wind_strand_progress(0.9, 3), 1)

    pulled = _wind_release_paths(52, 0.65, (2, 0), elapsed=4)
    pulled_later = _wind_release_paths(52, 0.75, (2, 0), elapsed=4.235)
    for before, after in zip(pulled, pulled_later):
      a = (before[-1][0] - before[0][0], before[-1][1] - before[0][1])
      b = (after[-1][0] - after[0][0], after[-1][1] - after[0][1])
      self.assertGreater((a[0] * b[0] + a[1] * b[1]) / (math.hypot(*a) * math.hypot(*b)), 0.995)

    opening = _wind_release_paths(52, 0.2, (2, 0), elapsed=1)
    opening_later = _wind_release_paths(52, 0.2, (2, 0), elapsed=1.1)
    self.assertNotEqual(opening[0][0], opening_later[0][0])
    earlier = _wind_release_paths(52, 0.1, (2, 0), elapsed=1)
    self.assertNotEqual(earlier[0], ring[0])
    self.assertEqual(earlier[3], ring[3])

  def test_wind_fades_from_the_leading_tip(self):
    from smash_demo.client.presentation.effects import _wind_tip_fade
    self.assertAlmostEqual(_wind_tip_fade(0, 0), 1)
    self.assertGreater(_wind_tip_fade(0.4, 0.2), _wind_tip_fade(0.4, 0.9))
    self.assertGreater(_wind_tip_fade(0.4, 0.5), _wind_tip_fade(0.7, 0.5))
    self.assertEqual(_wind_tip_fade(1, 0.5), 0)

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

  def test_speed_spin_tracks_contact_through_expiry_and_castle_impact(self):
    tracker = WindSpinTracker()
    geom = SimpleNamespace(field_left=60, field_right=1140)
    player = SimpleNamespace(pid=1, x=200, y=350, radius=26, scale=1,
                             speed_timer=1, dash_timer=0)
    ball = SimpleNamespace(x=240, y=350, radius=32, curve_rate=0,
                           last_touch_pid=1, damage_popups=[], geometry=geom)
    tracker.update(ball, [player])
    player.speed_timer = 0
    ball.x, ball.curve_rate = 350, 0.5
    tracker.update(ball, [player])
    self.assertTrue(tracker.wind_spin)
    ball.x, ball.curve_rate = 1108, 0
    ball.damage_popups = [[1060, 350, 30, 0]]
    tracker.update(ball, [player])
    self.assertFalse(tracker.wind_spin)
    self.assertEqual(tracker.popup_flags, [True])
    ball.damage_popups[0][3] = 0.3
    tracker.update(ball, [player])
    self.assertEqual(tracker.popup_flags, [True])
    ball.damage_popups.append([1060, 350, 25, 0])
    tracker.update(ball, [player])
    self.assertEqual(tracker.popup_flags, [True, False])

  def test_haste_visual_lingers_after_boost_until_contact_and_marks_hit(self):
    tracker = HasteVisualTracker()
    player = SimpleNamespace(haste_smash_sealed=True)
    ball = SimpleNamespace(x=500, y=350, radius=32, haste_boost=0.8,
                           damage_popups=[],
                           geometry=SimpleNamespace(field_left=60, field_right=1140))
    tracker.update(ball, [player])
    self.assertTrue(tracker.active)
    ball.haste_boost = 0
    tracker.update(ball, [player])
    self.assertTrue(tracker.active)
    ball.x = 1108
    ball.damage_popups = [[1060, 350, 30, 0]]
    player.haste_smash_sealed = False
    tracker.update(ball, [player])
    self.assertFalse(tracker.active)
    self.assertEqual(tracker.popup_flags, [True])
    ball.damage_popups[0][3] = 0.2
    tracker.update(ball, [player])
    self.assertEqual(tracker.popup_flags, [True])

  def test_haste_visual_not_started_by_missed_slash(self):
    tracker = HasteVisualTracker()
    player = SimpleNamespace(haste_smash_sealed=True)
    ball = SimpleNamespace(x=500, y=350, radius=32, haste_boost=0,
                           damage_popups=[],
                           geometry=SimpleNamespace(field_left=60, field_right=1140))
    tracker.update(ball, [player])
    self.assertFalse(tracker.active)

  def test_damage_accents_track_attacker_and_survive_smash_reset(self):
    tracker = DamageSkillTracker()
    left = SimpleNamespace(pid=1, side=1, power_timer=3, basic_power_timer=0, alcohol=20)
    right = SimpleNamespace(pid=2, side=2, power_timer=0, basic_power_timer=0, alcohol=0)
    ball = SimpleNamespace(x=900, y=350, radius=32, last_touch_pid=1,
                           is_smashed=True, booom_blast=None, damage_popups=[],
                           geometry=SimpleNamespace(center_x=600, field_left=60, field_right=1140))
    tracker.update(ball, [left, right])
    ball.x, ball.is_smashed = 1108, False
    ball.damage_popups = [[1060, 350, 70, 0]]
    tracker.update(ball, [left, right])
    self.assertEqual(tracker.popup_styles, [frozenset(('power', 'drinker', 'smash'))])
    left.power_timer, left.alcohol = 0, 0
    ball.damage_popups[0][3] = 0.3
    tracker.update(ball, [left, right])
    self.assertEqual(tracker.popup_styles, [frozenset(('power', 'drinker', 'smash'))])

  def test_booom_and_normal_damage_at_same_castle_are_distinguished(self):
    tracker = DamageSkillTracker()
    left = SimpleNamespace(pid=1, side=1, power_timer=0, basic_power_timer=0, alcohol=0)
    right = SimpleNamespace(pid=2, side=2, power_timer=0, basic_power_timer=0, alcohol=0)
    from smash_demo.shared.rules.skills import BOOOM_BLAST_DURATION
    ball = SimpleNamespace(x=1108, y=350, radius=32, last_touch_pid=1,
                           is_smashed=False, booom_blast=[1108, 350, 100, BOOOM_BLAST_DURATION],
                           damage_popups=[[1060, 350, 15, 0], [1060, 350, 30, 0]],
                           geometry=SimpleNamespace(center_x=600, field_left=60, field_right=1140))
    tracker.update(ball, [left, right])
    self.assertEqual(tracker.popup_styles, [frozenset(('booom',)), frozenset()])

  def test_wind_spin_requires_speed_assistance(self):
    tracker = WindSpinTracker()
    player = SimpleNamespace(pid=1, x=200, y=350, radius=26, scale=1,
                             speed_timer=0, dash_timer=0)
    ball = SimpleNamespace(x=240, y=350, radius=32, curve_rate=0,
                           last_touch_pid=1, damage_popups=[],
                           geometry=SimpleNamespace(field_left=60, field_right=1140))
    tracker.update(ball, [player])
    ball.x, ball.curve_rate = 350, 0.5
    tracker.update(ball, [player])
    self.assertFalse(tracker.wind_spin)
    player.speed_timer = 1
    tracker.update(ball, [player])
    self.assertFalse(tracker.wind_spin)

  def test_wind_spin_has_green_rotating_arcs(self):
    pygame = MagicMock()
    pygame.SRCALPHA = 1
    ball = SimpleNamespace(curve_rate=0.5, spin_elapsed=0.4, radius=32, x=0, y=0)
    draw_spin_wake(pygame, MagicMock(), ball, 1.0, wind=True)
    self.assertEqual(pygame.draw.line.call_args_list[0].args[1][:3], (105, 245, 165))

  def test_wind_trail_records_and_expires_actual_positions(self):
    tracker = WindSpinTracker()
    player = SimpleNamespace(pid=1, x=200, y=350, radius=26, scale=1,
                             speed_timer=1, dash_timer=0)
    ball = SimpleNamespace(x=240, y=350, radius=32, curve_rate=0.5,
                           last_touch_pid=1, damage_popups=[],
                           geometry=SimpleNamespace(field_left=60, field_right=1140))
    tracker.update(ball, [player], 1.0)
    ball.x, ball.y = 270, 360
    tracker.update(ball, [player], 1.1)
    self.assertEqual([(p[0], p[1]) for p in tracker.trail], [(240, 350), (270, 360)])
    ball.curve_rate = 0
    tracker.update(ball, [player], 1.7)
    self.assertEqual(tracker.trail, [])


if __name__ == "__main__":
  unittest.main()
