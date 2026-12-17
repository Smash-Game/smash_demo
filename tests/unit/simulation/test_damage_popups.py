"""ダメージポップアップ・シールド処理・オンラインSnapshotの確認。"""
import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import main
from smash_demo.client.presentation.hud_renderer import _damage_popup_opacity, _damage_popup_scale, draw_damage_popups
from smash_demo.server import snapshot as server_snapshot
from smash_demo.shared.simulation.ball_boundaries import resolve_horizontal_boundary


def player(pid):
  return main.Player(pid, 200 if pid == 1 else 1000, 300,
                     main.BLUE if pid == 1 else main.RED, {}, [], None)


class DamagePopupTests(unittest.TestCase):
  def test_defense_above_attack_does_not_reduce_ball_base_damage(self):
    attacker = player(1)
    defender = player(2)
    ball = main.Ball(None)
    with patch.object(type(defender), 'current_def', new_callable=unittest.mock.PropertyMock,
                      return_value=attacker.current_atk + 20):
      ball._damage_castle(defender, attacker)
    self.assertEqual(defender.hp, main.MAX_HP - ball.base_damage)

  def test_smash_alone_keeps_damage_number_color(self):
    import pygame
    pygame.font.init()
    font = Mock(wraps=pygame.font.Font(None, 48))
    ball = SimpleNamespace(damage_popups=[[1060, 350, 70, 0.2]])
    with patch('smash_demo.client.presentation.hud_renderer._damage_number_font', return_value=font):
      draw_damage_popups(Mock(), ball, None, pygame_mod=pygame, skill_popups=[('smash',)])
    self.assertEqual(font.render.call_args_list[0].args[2], main.damage_popup_style(70)[1])

  def test_damage_effects_do_not_change_popup_position(self):
    import pygame
    pygame.font.init()
    styles = ((False, ()), (True, ()), (False, ('power',)),
              (False, ('booom',)), (False, ('drinker',)),
              (False, ('smash',)), (True, ('power', 'booom', 'drinker', 'smash')))
    for popup_x in (140, 1060):
      for popup_y in (240, 400):
        positions = []
        for haste, skills in styles:
          with self.subTest(x=popup_x, y=popup_y, haste=haste, skills=skills):
            screen = Mock()
            ball = SimpleNamespace(damage_popups=[[popup_x, popup_y, 70, 0.2]])
            draw_damage_popups(screen, ball, None, pygame_mod=pygame,
                               haste_popups=[haste], skill_popups=[skills])
            positions.append(screen.blit.call_args.args[1].center)
        self.assertTrue(all(position == positions[0] for position in positions))
        self.assertEqual(positions[0], (popup_x, popup_y - 31))

  def test_own_smash_deals_smash_damage_to_either_castle(self):
    for side in (1, 2):
      for doubles in (False, True):
        with self.subTest(side=side, doubles=doubles):
          left, right = player(1), player(2)
          target = left if side == 1 else right
          target.doubles = doubles
          ball = main.Ball(None)
          ball.activate_smash(target.pid, mag=10)
          ball.x = ball.geometry.field_left if side == 1 else ball.geometry.field_right
          resolve_horizontal_boundary(ball, (left, right), left, right)
          expected = 82 if doubles else 65
          self.assertEqual(target.hp, main.MAX_HP - expected)
          self.assertEqual(ball.damage_popups[0][2], expected)
          self.assertFalse(ball.is_smashed)

  def test_own_smash_damage_is_absorbed_by_shield(self):
    left, right = player(1), player(2)
    left.hp = 90
    left.add_shield(20, 7)
    ball = main.Ball(None)
    ball.activate_smash(left.pid)
    ball.x = ball.geometry.field_left
    resolve_horizontal_boundary(ball, (left, right), left, right)
    self.assertEqual(left.hp, 45)
    self.assertEqual(ball.damage_popups[0][2], 45)

  def test_own_goal_without_smash_keeps_normal_damage(self):
    left, right = player(1), player(2)
    ball = main.Ball(None)
    ball.last_touch_pid = left.pid
    ball.x = ball.geometry.field_left
    resolve_horizontal_boundary(ball, (left, right), left, right)
    self.assertEqual(left.hp, main.MAX_HP - 30)

  def test_ball_damage_growth_combines_with_attack_before_smash(self):
    attacker, defender = player(1), player(2)
    ball = main.Ball(None)
    ball.speed_hit_credit = 200 / main.BALL_SPEED_PER_HIT
    ball.activate_smash(attacker.pid)
    ball._damage_castle(defender, attacker)
    self.assertEqual(ball.base_damage, 22)
    self.assertEqual(attacker.current_atk, 20)
    self.assertEqual(defender.hp, main.MAX_HP - 68)

  def test_base_smash_and_power_sub_follow_new_formula(self):
    attacker = main.Player(1, 200, 300, main.BLUE, {}, [], None,
                           fixed_team=['Power', 'Speed', 'Giant'])
    defender = player(2)
    ball = main.Ball(None)
    self.assertEqual((attacker.current_atk, defender.current_def, attacker.current_mag), (20, 10, 10))
    ball.activate_smash(attacker.pid, attacker.current_mag)
    ball._damage_castle(defender, attacker)
    self.assertEqual(main.MAX_HP - defender.hp, 65)
    attacker.use_skill(0, ball)
    self.assertEqual(attacker.current_atk, 29)
    defender.hp = main.MAX_HP
    ball.castle_damage_cooldowns[defender.pid] = 0
    ball._damage_castle(defender, attacker)
    self.assertEqual(main.MAX_HP - defender.hp, 79)

  def test_ball_base_damage_is_reconstructed_from_snapshot(self):
    attacker, defender = player(1), player(2)
    ball = main.Ball(None)
    ball.speed_hit_credit = 200 / main.BALL_SPEED_PER_HIT
    state = {"players": [server_snapshot.player_state(attacker), server_snapshot.player_state(defender)],
             "ball": server_snapshot.ball_state(ball)}
    client_ball = main.Ball(None)
    main.apply_online_snapshot((attacker, defender), client_ball, state)
    self.assertEqual(client_ball.base_damage, 22)

  def test_popup_uses_damage_after_shield_and_expires(self):
    attacker, defender = player(1), player(2)
    defender.hp = 80
    defender.add_shield(10, 2)
    ball = main.Ball(None)
    ball.y = 300
    ball._damage_castle(defender, attacker)
    self.assertEqual(defender.hp, 60)
    self.assertEqual(ball.damage_popups, [[main.FIELD_RIGHT - 80, 300, 20, 0.0]])
    ball.advance_damage_popups(0.5)
    self.assertAlmostEqual(ball.damage_popups[0][3], 0.5)
    ball.advance_damage_popups(0.5)
    self.assertEqual(ball.damage_popups, [])

  def test_fully_blocked_damage_has_no_popup(self):
    attacker, defender = player(1), player(2)
    defender.hp = 80
    defender.add_shield(40, 2)
    ball = main.Ball(None)
    ball._damage_castle(defender, attacker)
    self.assertEqual(defender.hp, 80)
    self.assertEqual(ball.damage_popups, [])

  def test_overkill_shows_attack_damage_not_remaining_hp(self):
    attacker, defender = player(1), player(2)
    defender.hp = 5
    ball = main.Ball(None)
    ball._damage_castle(defender, attacker)
    self.assertEqual(defender.hp, 0)
    self.assertEqual(ball.damage_popups[0][2], 30)

  def test_size_and_colors_change_with_damage(self):
    sizes_and_colors = [main.damage_popup_style(damage) for damage in (20, 40, 70, 120)]
    self.assertEqual(sorted(size for size, _ in sizes_and_colors), [size for size, _ in sizes_and_colors])
    self.assertEqual(len({color for _, color in sizes_and_colors}), 4)

  def test_damage_numbers_start_larger_and_settle_to_the_same_size(self):
    small, _ = main.damage_popup_style(20)
    large, _ = main.damage_popup_style(120)
    self.assertGreater(_damage_popup_scale(large, 0), _damage_popup_scale(small, 0))
    for initial in (small, large):
      self.assertEqual(_damage_popup_scale(initial, 0), initial)
      self.assertLess(_damage_popup_scale(initial, 0.27), initial)
      self.assertGreater(_damage_popup_scale(initial, 0.32), 0.60)
      self.assertEqual(_damage_popup_scale(initial, 0.55), 0.60)
      self.assertEqual(_damage_popup_scale(initial, 0.8), 0.60)

  def test_damage_number_fades_after_reaching_final_size(self):
    self.assertEqual(_damage_popup_opacity(0), 1)
    self.assertEqual(_damage_popup_opacity(0.55), 1)
    self.assertGreater(_damage_popup_opacity(0.8), 0)
    self.assertLess(_damage_popup_opacity(0.8), 1)
    self.assertEqual(_damage_popup_opacity(1), 0)

  def test_server_snapshot_carries_popup_without_creating_duplicates(self):
    attacker, defender = player(1), player(2)
    ball = main.Ball(None)
    ball._damage_castle(defender, attacker)
    state = json.loads(json.dumps({"players": [server_snapshot.player_state(attacker), server_snapshot.player_state(defender)],
                                   "ball": server_snapshot.ball_state(ball)}))
    client_ball = main.Ball(None)
    for _ in range(2):
      main.apply_online_snapshot((attacker, defender), client_ball, state)
    self.assertEqual(len(client_ball.damage_popups), 1)
    self.assertEqual(client_ball.damage_popups[0][2], 30)


if __name__ == "__main__":
  unittest.main()
