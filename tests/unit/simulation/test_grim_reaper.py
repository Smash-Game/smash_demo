"""Grim Reaperの回復追跡、成長、サブスキル。"""
import unittest

from smash_demo.server.match.match_manager import make_match, MatchManager
from smash_demo.server.snapshot.snapshot_builder import SnapshotManager
from smash_demo.shared.protocol.codec import encode_message, decode_message
from smash_demo.shared.rules.ball import GAME_LEVEL_PROGRESS_INTERVAL, BALL_SPEED_PER_HIT
from smash_demo.shared.rules.skills import GRIM_BLOOD_THRESHOLD
from smash_demo.shared.rules.player import MAX_SP
from smash_demo.shared.simulation.abilities.grim_reaper import blood_level, advance_grim_effects
from smash_demo.shared.simulation.player_timers import advance_player_timers
from smash_demo.shared.simulation.player_sim import Player
from tests.unit.protocol.test_protocol import sample_snapshot


class GrimReaperTests(unittest.TestCase):
  def match(self, team=None):
    return make_match((team or ['Power', 'Speed', 'Grim Reaper'],
                       ['Power', 'Speed', 'Giant']))

  def test_main_requires_level_one_and_counts_actual_opponent_healing(self):
    (grim, enemy), ball = self.match()
    grim.use_skill(2, ball)
    self.assertFalse(grim.grim_active)
    ball.speed_hit_credit = GAME_LEVEL_PROGRESS_INTERVAL / BALL_SPEED_PER_HIT
    grim.use_skill(2, ball)
    self.assertTrue(grim.grim_active)
    enemy.hp -= 10
    enemy.restore_hp(100)
    self.assertAlmostEqual(grim.blood_points, 10)
    enemy.restore_hp(10)
    self.assertAlmostEqual(grim.blood_points, 10)
    grim.hp -= 5
    grim.restore_hp(5)
    self.assertAlmostEqual(grim.blood_points, 10)
    advance_grim_effects(ball, (grim, enemy), 2)
    self.assertAlmostEqual(grim.blood_points, 10)
    enemy.hp -= 10
    advance_grim_effects(ball, (grim, enemy), 2)
    self.assertAlmostEqual(grim.blood_points, 11.6)
    ball.speed_hit_credit = 3 * GAME_LEVEL_PROGRESS_INTERVAL / BALL_SPEED_PER_HIT
    enemy.restore_hp(5)
    self.assertAlmostEqual(grim.blood_points, 17.6)

  def test_blood_threshold_raises_stats_and_stamina_cap(self):
    (grim, _), _ = self.match()
    grim.blood_points = GRIM_BLOOD_THRESHOLD * 2
    self.assertEqual(blood_level(grim), 2)
    self.assertEqual((grim.current_atk, grim.current_def, grim.max_stamina), (22, 12, 56))

  def test_game_level_adds_to_blood_level_only_after_main_activation(self):
    (grim, enemy), ball = self.match()
    ball.speed_hit_credit = GAME_LEVEL_PROGRESS_INTERVAL / BALL_SPEED_PER_HIT
    self.assertEqual(blood_level(grim), 0)
    self.assertEqual((grim.current_atk, grim.current_def, grim.max_stamina), (20, 10, 50))
    grim.use_skill(2, ball)
    self.assertEqual(blood_level(grim), 1)
    self.assertEqual((grim.current_atk, grim.current_def, grim.max_stamina), (21, 11, 53))
    grim.blood_points = GRIM_BLOOD_THRESHOLD
    ball.speed_hit_credit = 3 * GAME_LEVEL_PROGRESS_INTERVAL / BALL_SPEED_PER_HIT
    self.assertEqual(blood_level(grim), 3)
    self.assertEqual((grim.current_atk, grim.current_def, grim.max_stamina), (23, 13, 59))
    self.assertEqual(blood_level(enemy), 0)

  def test_game_level_contributes_one_at_level_one_then_every_two_levels(self):
    (grim, _), ball = self.match()
    ball.speed_hit_credit = GAME_LEVEL_PROGRESS_INTERVAL / BALL_SPEED_PER_HIT
    grim.use_skill(2, ball)
    for game_level, expected in ((1, 1), (2, 1), (3, 2), (4, 2), (5, 3), (6, 3)):
      with self.subTest(game_level=game_level):
        ball.speed_hit_credit = (game_level * GAME_LEVEL_PROGRESS_INTERVAL + 0.01) / BALL_SPEED_PER_HIT
        self.assertEqual(blood_level(grim), expected)

  def test_game_level_is_derived_from_the_synchronized_ball(self):
    from smash_demo.client.prediction.interpolator import apply_online_snapshot
    from smash_demo.server.snapshot.snapshot_builder import ball_state
    (server_grim, server_enemy), server_ball = self.match()
    server_ball.speed_hit_credit = 3 * GAME_LEVEL_PROGRESS_INTERVAL / BALL_SPEED_PER_HIT
    server_grim.use_skill(2, server_ball)
    server_grim.blood_points = GRIM_BLOOD_THRESHOLD
    (client_grim, client_enemy), client_ball = self.match()
    snapshot = {'players': [SnapshotManager.player_state(server_grim, 1),
                            SnapshotManager.player_state(server_enemy, 2)],
                'ball': ball_state(server_ball)}
    apply_online_snapshot((client_grim, client_enemy), client_ball, snapshot)
    self.assertEqual(blood_level(client_grim), blood_level(server_grim))
    self.assertEqual(client_grim.current_atk, server_grim.current_atk)

  def test_successful_smash_and_sub_skills_grant_points_only_when_active(self):
    (grim, enemy), ball = self.match()
    grim.use_skill(0, ball)
    self.assertEqual(grim.blood_points, 0)
    grim.slot_cooldowns = [0, 0, 0]
    ball.speed_hit_credit = GAME_LEVEL_PROGRESS_INTERVAL / BALL_SPEED_PER_HIT
    grim.use_skill(2, ball)
    grim.use_skill(0, ball)
    self.assertEqual(grim.blood_points, 3)
    grim.use_skill(0, ball)
    grim.use_skill(1, ball)
    self.assertEqual(grim.blood_points, 3)
    grim.use_skill(3, ball)
    self.assertEqual(grim.blood_points, 3)
    grim.sp = MAX_SP
    grim.use_skill(3, ball)
    self.assertEqual(grim.blood_points, 8)
    grim.sp = MAX_SP
    grim.use_skill(3, ball)
    self.assertEqual(grim.blood_points, 8)
    self.assertEqual(enemy.blood_points, 0)

  def test_unsuccessful_sub_and_break_do_not_grant_points(self):
    (grim, _), ball = self.match()
    ball.speed_hit_credit = GAME_LEVEL_PROGRESS_INTERVAL / BALL_SPEED_PER_HIT
    grim.use_skill(2, ball)
    grim.use_skill(1, ball)  # Speed requires a direction.
    self.assertEqual(grim.blood_points, 0)
    grim.break_timer = 1
    grim.use_skill(0, ball)
    grim.sp = MAX_SP
    grim.use_skill(3, ball)
    self.assertEqual(grim.blood_points, 0)

  def test_sub_points_are_limited_per_skill_but_speed_stays_usable(self):
    (grim, _), ball = self.match()
    grim.move_input = (1.0, 0.0)
    grim.use_skill(1, ball)  # Before activation does not consume the points allowance.
    self.assertEqual(grim.blood_points, 0)
    ball.speed_hit_credit = GAME_LEVEL_PROGRESS_INTERVAL / BALL_SPEED_PER_HIT
    grim.slot_cooldowns = [0, 0, 0]
    grim.use_skill(2, ball)
    for expected in (3, 6, 6):
      grim.slot_cooldowns[:2] = [0, 0]
      grim.stamina = grim.max_stamina
      grim.dash_timer = 0
      grim.use_skill(1, ball)
      self.assertGreater(grim.dash_timer, 0)
      self.assertEqual(grim.blood_points, expected)
    grim.slot_cooldowns[:2] = [0, 0]
    grim.use_skill(0, ball)
    self.assertEqual(grim.blood_points, 9)
    self.assertEqual(grim.grim_sub_blood_uses, {'Speed': 2, 'Power': 1})
    (new_grim, _), _ = self.match()
    self.assertEqual(new_grim.grim_sub_blood_uses, {})

  def test_server_limits_each_sub_skill_independently(self):
    players, ball = self.match()
    grim = players[0]
    ball.speed_hit_credit = GAME_LEVEL_PROGRESS_INTERVAL / BALL_SPEED_PER_HIT
    client = {'pid': 1, 'last_seq': 0, 'move': [0, 0], 'ack': 0, 'events': set()}
    room = {'players': players, 'ball': ball, 'clients': {1: client}}
    MatchManager.apply_input(room, client, {'seq': 1, 'move': [0, 0], 'events': [{'n': 1, 'slot': 2}]})
    grim.move_input = (1.0, 0.0)
    for n in (2, 3, 4):
      grim.slot_cooldowns[:2] = [0, 0]
      grim.stamina = grim.max_stamina
      MatchManager.apply_input(room, client, {'seq': n, 'move': [0, 0], 'events': [{'n': n, 'slot': 1}]})
    self.assertEqual(grim.blood_points, 6)
    grim.slot_cooldowns[:2] = [0, 0]
    MatchManager.apply_input(room, client, {'seq': 5, 'move': [0, 0], 'events': [{'n': 5, 'slot': 0}]})
    self.assertEqual(grim.blood_points, 9)

  def test_blood_threshold_is_25_points(self):
    (grim, _), _ = self.match()
    grim.blood_points = 24.99
    self.assertEqual(blood_level(grim), 0)
    grim.blood_points = 25
    self.assertEqual(blood_level(grim), 1)

  def test_doubles_shared_healing_is_counted_once(self):
    (grim, enemy), ball = self.match()
    shared = enemy.health
    teammate = Player(4, 1000, 420, (0, 0, 0), {}, [], None, side=2,
                      health=shared, health_limit=enemy.health_limit)
    ball.speed_hit_credit = GAME_LEVEL_PROGRESS_INTERVAL / BALL_SPEED_PER_HIT
    from smash_demo.shared.simulation.abilities.grim_reaper import bind_match
    bind_match(ball, (grim, enemy, teammate))
    grim.use_skill(2, ball)
    enemy.hp -= 10
    teammate.restore_hp(5)
    self.assertAlmostEqual(grim.blood_points, 5)
    advance_grim_effects(ball, (grim, enemy, teammate), 1)
    self.assertAlmostEqual(grim.blood_points, 5.8)

  def test_sub_increases_attack_and_heals_only_actual_enemy_hp_damage(self):
    (grim, enemy), ball = self.match(['Grim Reaper', 'Speed', 'Power'])
    grim.hp = 60
    enemy.hp = 90
    enemy.add_shield(10, 5)
    grim.use_skill(0, ball)
    self.assertEqual(grim.current_atk, 23)
    self.assertEqual(enemy.hp, 90)
    ball._damage_castle(enemy, grim)
    self.assertEqual(enemy.hp, 67)
    self.assertAlmostEqual(grim.hp, 66.9)
    advance_player_timers(grim, 4)
    self.assertEqual(grim.current_atk, 20)

  def test_sub_does_not_heal_from_own_goal_or_excess_damage(self):
    (grim, enemy), ball = self.match(['Grim Reaper', 'Speed', 'Power'])
    grim.hp = 60
    grim.use_skill(0, ball)
    ball._damage_castle(grim, grim)
    self.assertEqual(grim.hp, 27)
    enemy.hp = 5
    ball._damage_castle(enemy, grim)
    self.assertAlmostEqual(grim.hp, 28.5)

  def test_snapshot_round_trip_preserves_blood_and_sub_timer(self):
    (grim, enemy), _ = self.match()
    grim.grim_active = True
    grim.blood_points = 22.5
    grim.grim_sub_timer = 3.0
    message = sample_snapshot()
    message.payload['players'] = [SnapshotManager.player_state(grim, 1), SnapshotManager.player_state(enemy, 2)]
    decoded = decode_message(encode_message(message))
    state = decoded.payload['players'][0]
    self.assertEqual((state['grim_active'], state['blood_points'], state['grim_sub_timer']), (True, 22.5, 3.0))

  def test_server_input_activates_and_updates_authoritative_state(self):
    players, ball = self.match()
    ball.speed_hit_credit = GAME_LEVEL_PROGRESS_INTERVAL / BALL_SPEED_PER_HIT
    players[1].hp -= 10
    client = {'pid': 1, 'last_seq': 0, 'move': [0, 0], 'ack': 0, 'events': set()}
    room = {'players': players, 'ball': ball, 'clients': {1: client}}
    MatchManager.apply_input(room, client, {'seq': 1, 'move': [0, 0], 'events': [{'n': 1, 'slot': 2}]})
    self.assertTrue(players[0].grim_active)
    MatchManager.update(room, 1 / 60)
    self.assertGreater(players[0].blood_points, 0)


if __name__ == '__main__':
  unittest.main()
