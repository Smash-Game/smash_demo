"""Checks the ball-holding penalty and irreversible health cap."""
import json
import unittest

import main
import pygame
from smash_demo.server import snapshot as server_snapshot

main.pygame = pygame


def player(pid, health=None, health_limit=None, shields=None):
  return main.Player(pid, 200 if pid == 1 else 1000, 300,
                     main.BLUE if pid == 1 else main.RED, {}, [], None,
                     health=health, health_limit=health_limit, shields=shields)


class CorrosionTests(unittest.TestCase):
  def test_countdown_before_penalty_and_reset(self):
    left, right = player(1), player(2)
    ball = main.Ball(None)
    ball.x = main.FIELD_LEFT + 100
    ball.advance_zone_corrosion(4.19, left, right)
    self.assertIsNone(main.corrosion_countdown(ball.zone_hold_time[0]))
    ball.advance_zone_corrosion(0.01, left, right)
    self.assertEqual(main.corrosion_countdown(ball.zone_hold_time[0]), 3)
    ball.advance_zone_corrosion(0.6, left, right)
    self.assertEqual(main.corrosion_countdown(ball.zone_hold_time[0]), 2)
    ball.advance_zone_corrosion(0.6, left, right)
    self.assertEqual(main.corrosion_countdown(ball.zone_hold_time[0]), 1)
    ball.x = main.CENTER_X
    ball.advance_zone_corrosion(0.01, left, right)
    self.assertIsNone(main.corrosion_countdown(ball.zone_hold_time[0]))
    self.assertEqual(left.max_hp, main.MAX_HP)
    self.assertIsNone(main.corrosion_countdown(main.CORROSION_HOLD_SECONDS))

  def test_threshold_continuous_loss_and_warning(self):
    left, right = player(1), player(2)
    ball = main.Ball(None)
    ball.x = main.FIELD_LEFT + 100
    ball.advance_zone_corrosion(5.99, left, right)
    self.assertEqual(left.max_hp, main.MAX_HP)
    ball.advance_zone_corrosion(0.01, left, right)
    self.assertAlmostEqual(left.max_hp, 100.0)
    self.assertAlmostEqual(left.hp, 100.0)
    self.assertGreater(left.corrosion_flash, 0)
    ball.advance_zone_corrosion(1.0, left, right)
    self.assertAlmostEqual(left.max_hp, 92.0)
    self.assertEqual(right.max_hp, main.MAX_HP)

  def test_leaving_zone_resets_hold_not_corrosion(self):
    left, right = player(1), player(2)
    ball = main.Ball(None)
    ball.x = main.FIELD_LEFT + 100
    ball.advance_zone_corrosion(6.0, left, right)
    ball.x = main.CENTER_X
    ball.advance_zone_corrosion(0.1, left, right)
    ball.x = main.FIELD_LEFT + 100
    ball.advance_zone_corrosion(5.9, left, right)
    self.assertEqual(left.max_hp, 100)
    ball.advance_zone_corrosion(0.1, left, right)
    self.assertEqual(left.max_hp, 80)

  def test_opposing_zone_penalizes_only_that_side(self):
    left, right = player(1), player(2)
    ball = main.Ball(None)
    ball.x = main.FIELD_RIGHT - 100
    ball.advance_zone_corrosion(6.0, left, right)
    self.assertEqual(left.max_hp, 120)
    self.assertEqual(right.max_hp, 100)

  def test_match_update_accumulates_hold_and_invokes_corrosion(self):
    left, right = player(1), player(2)
    ball = main.Ball(None)
    ball.x, ball.y, ball.vx, ball.vy = 300, 450, 0, 0
    for _ in range(121):
      ball.update(0.05, left, right)
    self.assertAlmostEqual(left.max_hp, 100 - 0.05 * main.CORROSION_PER_SECOND)
    self.assertEqual(right.max_hp, 120)

  def test_health_bar_marks_eroded_area_red(self):
    p = player(1)
    p.apply_corrosion(12)
    screen = pygame.Surface((120, 30))
    main.draw_health_bar(screen, p, 0, 0, 100, 20)
    self.assertEqual(screen.get_at((95, 10))[:3], (155, 35, 48))

  def test_healing_and_shields_cannot_restore_eroded_health(self):
    p = player(1)
    p.hp = 100
    p.add_shield(20, 10)
    p.apply_corrosion(12)
    self.assertEqual(p.max_hp, 108)
    self.assertEqual(p.hp, 100)
    self.assertEqual(p.shield_amount, 8)
    p.restore_hp(100)
    p.add_shield(100, 10)
    self.assertEqual(p.hp, 108)
    self.assertEqual(p.shield_amount, 0)
    p.apply_corrosion(200)
    self.assertEqual((p.hp, p.max_hp), (0, 0))

  def test_doubles_share_one_cap_and_new_match_resets_it(self):
    health, limit, shields = [120], [120], []
    first = player(1, health, limit, shields)
    teammate = player(3, health, limit, shields)
    opponent = player(2)
    ball = main.Ball(None)
    ball.x = main.FIELD_LEFT + 100
    ball.advance_zone_corrosion(6, first, opponent)
    self.assertEqual((first.max_hp, teammate.max_hp), (100, 100))
    self.assertEqual((first.hp, teammate.hp), (100, 100))
    self.assertEqual(player(1).max_hp, 120)

  def test_online_snapshot_includes_cap_and_warning(self):
    source, other = player(1), player(2)
    source.apply_corrosion(12, flash=True)
    source_ball = main.Ball(None)
    source_ball.zone_hold_time = [4.8, 0.0]
    state = json.loads(json.dumps({"players": [server_snapshot.player_state(source), server_snapshot.player_state(other)],
                                   "ball": server_snapshot.ball_state(source_ball)}))
    target = player(1)
    target_ball = main.Ball(None)
    main.apply_online_snapshot((target, other), target_ball, state)
    self.assertEqual(target.max_hp, 108)
    self.assertEqual(target.hp, 108)
    self.assertGreater(target.corrosion_flash, 0)
    self.assertEqual(main.corrosion_countdown(target_ball.zone_hold_time[0]), 2)


if __name__ == "__main__":
  unittest.main()
