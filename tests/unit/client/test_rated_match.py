import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import pygame

from smash_demo.client.app import rated_match
from smash_demo.client.app.mastery_store import MasteryStore
from smash_demo.client.app.mypage import filtered_characters, handle_mypage, snapshot
from smash_demo.client.app.state import ClientAppState


class RatedMatchTests(unittest.TestCase):
  def setUp(self):
    self.tmp = tempfile.TemporaryDirectory()
    self.store = MasteryStore(Path(self.tmp.name) / 'data.sqlite3')
    self.store.create_profile('Tester')
    self.app = SimpleNamespace(mastery_store=self.store, teams=[['Power', 'Speed', 'Haste']],
                               cpu_team=['Giant', 'Booom', 'Drinker'], cpu_level=5,
                               match_elapsed=0, ball=SimpleNamespace(game_level=5),
                               p1=SimpleNamespace(hp=100, max_hp=100, stamina=50, current_atk=20, current_def=10, current_mag=10),
                               p2=SimpleNamespace(hp=100, max_hp=100, stamina=50, current_atk=20, current_def=10, current_mag=10, is_broken=False),
                               replay_root=Path(self.tmp.name) / 'replays')

  def tearDown(self):
    recorder = getattr(self.app, 'replay_recorder', None)
    if recorder:
      recorder.finish(False)
      recorder.thread.join(timeout=3)
    self.store.close()
    self.tmp.cleanup()

  def test_start_win_and_rematch(self):
    self.assertTrue(rated_match.start(self.app))
    self.assertEqual(self.store.pending_match()['character'], 'haste')
    self.app.match_elapsed = 60
    self.app.rating_active_time = 45
    self.assertTrue(rated_match.finish(self.app, True))
    self.assertEqual(self.app.rating_result['gross'], 2400)
    self.assertEqual(self.store.profile()['thanks'], 45)
    self.assertTrue(rated_match.skip_animation(self.app))
    self.assertFalse(rated_match.skip_animation(self.app))
    self.assertEqual(self.store.profile()['total'], 2400)
    self.app.replay_recorder.thread.join(timeout=3)
    self.assertTrue(rated_match.start(self.app))
    self.assertEqual(self.store.pending_match()['points_before'], '2400')

  def test_recover_treats_pending_as_abandoned(self):
    self.assertTrue(rated_match.start(self.app))
    self.assertTrue(rated_match.recover(self.app))
    self.assertIsNone(self.store.pending_match())
    self.assertEqual(self.store.history()[0]['outcome'], 'abandoned')
    self.assertEqual(self.store.profile()['thanks'], 0)

  def test_idle_ticks_are_excluded_until_input(self):
    self.assertTrue(rated_match.start(self.app))
    rated_match.tick_activity(self.app, 31, False)
    self.assertEqual(self.app.rating_active_time, 0)
    rated_match.tick_activity(self.app, 1, True)
    self.assertEqual(self.app.rating_active_time, 1)

  def test_mypage_uses_saved_profile_and_stable_ranking(self):
    self.assertTrue(rated_match.start(self.app))
    self.app.match_elapsed = 10
    self.app.rating_active_time = 10
    self.assertTrue(rated_match.finish(self.app, True))
    page = ClientAppState(mastery_store=self.store, state='mypage')
    page.mypage_cache = snapshot(self.store)
    self.assertEqual(page.mypage_cache['characters'][0]['id'], 'haste')
    handle_mypage(page, 'confirm')
    self.assertEqual(page.mypage_tab, 1)
    self.assertIsNotNone(page.mypage_detail)
    handle_mypage(page, 'back')
    handle_mypage(page, 'back')
    self.assertEqual(page.state, 'title')

  def test_mastery_search_and_sorts_use_saved_results(self):
    self.assertTrue(rated_match.start(self.app))
    self.app.match_elapsed = 10
    self.app.rating_active_time = 10
    self.assertTrue(rated_match.finish(self.app, True))
    page = ClientAppState(mastery_store=self.store, state='mypage', mypage_tab=1)
    page.mypage_cache = snapshot(self.store)
    self.assertEqual(filtered_characters(page)[0]['id'], 'haste')
    page.mypage_sort = 1
    self.assertEqual(filtered_characters(page)[-1]['id'], 'haste')
    page.mypage_sort = 2
    self.assertEqual(filtered_characters(page)[0]['id'], 'haste')
    page.mypage_search = 'has'
    self.assertEqual([c['id'] for c in filtered_characters(page)], ['haste'])

  def test_mypage_draws_all_tabs(self):
    from smash_demo.client.presentation.ui.mypage import draw_mypage
    pygame.font.init()
    font = pygame.font.Font(None, 24)
    assets = SimpleNamespace(font_l=font, font_m=font, font_s=font, use_jp=False)
    self.assertTrue(rated_match.start(self.app))
    self.app.match_elapsed = self.app.rating_active_time = 10
    self.assertTrue(rated_match.finish(self.app, True))
    page = ClientAppState(mastery_store=self.store, state='mypage')
    page.mypage_cache = snapshot(self.store)
    surface = pygame.Surface((page.geometry.width, page.geometry.height))
    for tab in range(8):
      page.mypage_tab = tab
      draw_mypage(pygame, surface, page.geometry, page, assets, None)

  def test_menu_to_real_local_match_settlement(self):
    from smash_demo.client.app.local_match import step_local_match
    from smash_demo.client.app.scenes.actions import menu_confirm, start_after_setup
    from smash_demo.client.input import KeyConfig
    assets = SimpleNamespace(p1_img=None, p2_img=None, ball_img=None, smash_ball_img=None)
    app = ClientAppState(state='title', mastery_store=self.store)
    app.replay_root = Path(self.tmp.name) / 'flow-replays'
    app.key_config = KeyConfig(pygame)
    app.menu_cursor = 0
    menu_confirm(app, assets, pygame)
    self.assertEqual(app.menu_stage, 'local')
    app.cpu_level = 5
    app.rating_levels[1] = 5
    app.state = 'setup'
    start_after_setup(app, pygame, assets)
    self.assertEqual(app.state, 'playing')
    app.p2.hp = 0
    class Keys:
      def __getitem__(self, key):
        return False
    with patch.object(pygame.key, 'get_pressed', return_value=Keys()):
      step_local_match(app, pygame, 1/60, [(0, 0), (0, 0)], None)
    self.assertEqual(app.state, 'gameover')
    self.assertEqual(app.rating_result['gross'], 2000)
    self.assertEqual(self.store.character(app.teams[0][2])['points'], 2000)
    app.replay_recorder.thread.join(timeout=5)
    self.assertIsNone(app.replay_recorder.failed)
    from smash_demo.client.presentation.ui.system_overlays import _draw_gameover
    pygame.font.init()
    font = pygame.font.Font(None, 24)
    assets.font_s = assets.font_m = assets.font_l = font
    assets.use_jp = False
    screen = pygame.Surface((app.geometry.width, app.geometry.height))
    _draw_gameover(pygame, screen, app.geometry, app, assets, None)

  def test_rating_local_setup_resolves_random_again_on_each_match(self):
    from smash_demo.client.app.scenes.actions import confirm_panel, menu_confirm, start_after_setup
    from smash_demo.client.app.state import RANDOM_PICK, menu_choices
    from smash_demo.client.input import KeyConfig
    assets = SimpleNamespace(p1_img=None, p2_img=None, ball_img=None, smash_ball_img=None)
    app = ClientAppState(state='title', mastery_store=self.store)
    app.replay_root = Path(self.tmp.name) / 'random-replays'
    app.key_config = KeyConfig(pygame)
    self.assertEqual(menu_choices(app, True)[0], 'レーティングモード')
    menu_confirm(app, assets, pygame)
    self.assertEqual((app.menu_stage, app.levels), ('local', [0, 3]))
    app.menu_cursor = 0
    menu_confirm(app, assets, pygame)
    self.assertEqual(app.levels, [0, 3])
    app.menu_cursor = 1
    menu_confirm(app, assets, pygame)
    self.assertEqual(app.picker, 'level')
    app.menu_cursor = 4
    menu_confirm(app, assets, pygame)
    self.assertEqual(app.levels, [0, 5])
    app.rating_teams = [[RANDOM_PICK] * 3, ['Power', RANDOM_PICK, RANDOM_PICK]]
    app.menu_cursor = 2
    menu_confirm(app, assets, pygame)
    self.assertEqual(app.state, 'setup')
    confirm_panel(app, 0, pygame, assets)
    with patch('smash_demo.client.app.state.random.sample', side_effect=lambda pool, count: pool[:count]):
      confirm_panel(app, 1, pygame, assets)
    first = (tuple(app.p1.fixed_team), tuple(app.p2.fixed_team))
    from smash_demo.shared.simulation.cpu_ex.player import ExPlayer
    self.assertIsInstance(app.p2, ExPlayer)
    self.assertEqual(app.rating_teams, [[RANDOM_PICK] * 3, ['Power', RANDOM_PICK, RANDOM_PICK]])
    self.assertEqual(len(set(first[0])), 3)
    self.assertEqual(len(set(first[1])), 3)
    self.assertEqual(self.store.pending_match()['cpu_fixed_count'], 1)
    app.match_elapsed = app.rating_active_time = 100
    self.assertTrue(rated_match.finish(app, True))
    self.assertEqual(app.rating_result['gross'], 1800)
    app.replay_recorder.thread.join(timeout=5)
    with patch('smash_demo.client.app.state.random.sample', side_effect=lambda pool, count: pool[-count:] if count else []):
      start_after_setup(app, pygame, assets)
    self.assertNotEqual(tuple(app.p1.fixed_team), first[0])
    self.assertEqual(app.rating_teams[1], ['Power', RANDOM_PICK, RANDOM_PICK])
    self.assertEqual(self.store.pending_match()['cpu_fixed_count'], 1)
    rated_match.finish(app, False, abandoned=True)
    app.replay_recorder.thread.join(timeout=5)

  def test_failed_result_save_retries_with_actual_rating_winner(self):
    from smash_demo.client.app.local_match import step_local_match
    from smash_demo.client.app.scenes.actions import activate_gameover_choice, menu_confirm, start_after_setup
    from smash_demo.client.input import KeyConfig
    assets = SimpleNamespace(p1_img=None, p2_img=None, ball_img=None, smash_ball_img=None)
    app = ClientAppState(state='title', mastery_store=self.store)
    app.replay_root = Path(self.tmp.name) / 'retry-replays'
    app.key_config = KeyConfig(pygame)
    menu_confirm(app, assets, pygame)
    start_after_setup(app, pygame, assets)
    match_id = app.rating_match_id
    app.p2.hp = 0
    class Keys:
      def __getitem__(self, key):
        return False
    with patch.object(pygame.key, 'get_pressed', return_value=Keys()), \
         patch.object(self.store, 'finish_match', side_effect=OSError('temporary failure')):
      step_local_match(app, pygame, 1/60, [(0, 0), (0, 0)], None)
    self.assertEqual(app.state, 'gameover')
    self.assertTrue(app.rating_won)
    self.assertEqual(app.rating_match_id, match_id)
    app.gameover_selection = 4
    activate_gameover_choice(app, assets, pygame)
    self.assertTrue(app.rating_result['won'])
    self.assertEqual(self.store.history()[0]['outcome'], 'win')
    self.assertIsNone(app.rating_match_id)
    app.replay_recorder.thread.join(timeout=5)

  def test_keyboard_confirms_both_rating_team_panels(self):
    from smash_demo.client.app.scenes.actions import menu_confirm
    from smash_demo.client.app.scenes.keyboard import handle_keydown
    from smash_demo.client.input import ControllerManager, KeyConfig
    assets = SimpleNamespace(p1_img=None, p2_img=None, ball_img=None, smash_ball_img=None)
    app = ClientAppState(state='title', mastery_store=self.store)
    app.replay_root = Path(self.tmp.name) / 'keyboard-replays'
    app.key_config = KeyConfig(pygame)
    menu_confirm(app, assets, pygame)
    app.menu_cursor = 2
    menu_confirm(app, assets, pygame)
    controllers = ControllerManager(pygame)
    app.setup_slots = [4, 4]
    key = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)
    handle_keydown(app, key, pygame, assets, controllers, False)
    self.assertEqual((app.setup_ready, app.setup_player), ([True, False], 1))
    handle_keydown(app, key, pygame, assets, controllers, False)
    self.assertEqual(app.state, 'playing')
    self.assertTrue(app.p2.is_cpu)
    self.assertTrue(rated_match.finish(app, False, abandoned=True))
    app.replay_recorder.thread.join(timeout=5)

  def test_controller_confirms_both_rating_team_panels(self):
    from smash_demo.client.app.scenes.actions import menu_confirm
    from smash_demo.client.app.scenes.controller import handle_controller_inputs
    from smash_demo.client.input import ControllerManager, KeyConfig
    assets = SimpleNamespace(p1_img=None, p2_img=None, ball_img=None, smash_ball_img=None)
    app = ClientAppState(state='title', mastery_store=self.store)
    app.replay_root = Path(self.tmp.name) / 'controller-replays'
    app.key_config = KeyConfig(pygame)
    menu_confirm(app, assets, pygame)
    app.menu_cursor = 2
    menu_confirm(app, assets, pygame)
    controllers = ControllerManager()
    controllers.begin_assignment()
    controllers.assign(41)
    app.setup_slots = [4, 4]
    data = dict(stick=(0, 0), vertical_edge=0, vertical_repeated=False,
                horizontal_edge=0, options_edge=False, skill_edges=[False] * 4,
                confirm_edge=True)
    handle_controller_inputs(app, {41: data}, [], controllers, assets, pygame, False)
    self.assertEqual((app.setup_ready, app.setup_player), ([True, False], 1))
    handle_controller_inputs(app, {41: data}, [], controllers, assets, pygame, False)
    self.assertEqual(app.state, 'playing')
    self.assertTrue(app.p2.is_cpu)
    self.assertTrue(rated_match.finish(app, False, abandoned=True))
    app.replay_recorder.thread.join(timeout=5)

  def test_failed_rating_start_keeps_both_setup_panels_editable(self):
    from smash_demo.client.app.scenes.actions import confirm_panel, menu_confirm
    from smash_demo.client.input import KeyConfig
    assets = SimpleNamespace(p1_img=None, p2_img=None, ball_img=None, smash_ball_img=None)
    app = ClientAppState(state='title', mastery_store=self.store)
    app.key_config = KeyConfig(pygame)
    menu_confirm(app, assets, pygame)
    app.menu_cursor = 2
    menu_confirm(app, assets, pygame)
    confirm_panel(app, 0, pygame, assets)
    with patch.object(self.store, 'begin_match', side_effect=OSError('disk unavailable')):
      confirm_panel(app, 1, pygame, assets)
    self.assertEqual(app.state, 'setup')
    self.assertEqual(app.setup_ready, [False, False])
    self.assertFalse(app.p2_is_cpu)
    self.assertIn('disk unavailable', app.rating_error)


if __name__ == '__main__':
  unittest.main()
