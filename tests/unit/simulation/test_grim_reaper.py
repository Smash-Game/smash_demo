"""Grim Reaperの回復追跡、成長、サブスキル。"""
import unittest
from dataclasses import replace
from unittest.mock import patch

from smash_demo.server.match.match_manager import make_match, MatchManager
from smash_demo.server.snapshot.snapshot_builder import SnapshotManager
from smash_demo.shared.protocol.codec import encode_message, decode_message
from smash_demo.shared.rules.ball import GAME_LEVEL_PROGRESS_INTERVAL, BALL_SPEED_PER_HIT
from smash_demo.shared.rules.skills import GRIM_BLOOD_THRESHOLD
from smash_demo.shared.rules.player import MAX_SP
from smash_demo.shared.rules.characters import CHARACTER_STATS
from smash_demo.shared.simulation.abilities.grim_reaper import blood_level, advance_grim_effects
from smash_demo.shared.simulation.player_timers import advance_player_timers
from smash_demo.shared.simulation.player_sim import Player
from tests.unit.protocol.test_protocol import sample_snapshot


class GrimReaperTests(unittest.TestCase):
  def match(self, team=None):
    return make_match((team or ['Power', 'Speed', 'Grim Reaper'],
                       ['Power', 'Speed', 'Giant']))

  def match_with_120_hp(self):
    config = replace(CHARACTER_STATS['Grim Reaper'], max_hp=120)
    patcher = patch.dict(CHARACTER_STATS, {'Grim Reaper': config})
    patcher.start()
    self.addCleanup(patcher.stop)
    return self.match()

  def test_initial_main_penalties_are_halved(self):
    (grim, _), _ = self.match()
    self.assertEqual((grim.current_atk, grim.current_def, grim.current_mag,
                      grim.max_hp, grim.max_stamina, grim.upr, grim.current_speed),
                     (19, 9, 3, 125, 48, 92, 370))
    self.assertEqual((grim.hp, grim.stamina), (125, 48))

  def test_main_requires_level_one_and_does_not_heal_opponent(self):
    (grim, enemy), ball = self.match()
    grim.use_skill(2, ball)
    self.assertFalse(grim.grim_active)
    ball.speed_hit_credit = GAME_LEVEL_PROGRESS_INTERVAL / BALL_SPEED_PER_HIT
    grim.use_skill(2, ball)
    self.assertTrue(grim.grim_active)
    enemy.hp -= 10
    enemy.restore_hp(5)
    self.assertEqual(grim.blood_points, 0)
    before = enemy.hp
    advance_grim_effects(ball, (grim, enemy), 2)
    self.assertEqual(enemy.hp, before)
    self.assertEqual(grim.blood_points, 0)

  def test_blood_threshold_raises_stats_and_stamina_cap(self):
    (grim, _), _ = self.match()
    base_atk = CHARACTER_STATS['Grim Reaper'].atk
    grim.blood_points = GRIM_BLOOD_THRESHOLD * 2
    self.assertEqual(blood_level(grim), 2)
    self.assertEqual((grim.current_atk, grim.current_def, grim.max_stamina), (base_atk, 9, 48))
    grim.grim_active = True
    self.assertEqual((grim.current_atk, grim.current_def, grim.max_stamina), (base_atk + 4, 11, 50))
    self.assertEqual(grim.upr, 100)

  def test_game_level_always_adds_to_blood_level_but_stats_require_activation(self):
    (grim, enemy), ball = self.match()
    base_atk = CHARACTER_STATS['Grim Reaper'].atk
    ball.speed_hit_credit = GAME_LEVEL_PROGRESS_INTERVAL / BALL_SPEED_PER_HIT
    self.assertEqual(blood_level(grim), 1)
    self.assertEqual((grim.current_atk, grim.current_def, grim.max_stamina), (base_atk, 9, 48))
    grim.use_skill(2, ball)
    self.assertEqual(blood_level(grim), 1)
    self.assertEqual((grim.current_atk, grim.current_def, grim.max_stamina), (base_atk + 2, 10, 49))
    grim.blood_points = GRIM_BLOOD_THRESHOLD
    ball.speed_hit_credit = 3 * GAME_LEVEL_PROGRESS_INTERVAL / BALL_SPEED_PER_HIT
    self.assertEqual(blood_level(grim), 3)
    self.assertEqual((grim.current_atk, grim.current_def, grim.max_stamina), (base_atk + 6, 12, 51))
    self.assertEqual(blood_level(enemy), 0)
    advance_player_timers(grim, 15)
    self.assertEqual(blood_level(grim), 3)
    self.assertEqual((grim.current_atk, grim.current_def, grim.max_stamina), (base_atk, 9, 48))

  def test_game_level_contributes_on_odd_levels(self):
    (grim, _), ball = self.match()
    ball.speed_hit_credit = GAME_LEVEL_PROGRESS_INTERVAL / BALL_SPEED_PER_HIT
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
    self.assertEqual(client_grim.current_mag, server_grim.current_mag)
    self.assertEqual(client_grim.current_speed, server_grim.current_speed)

  def test_main_boosts_all_six_stats_and_smash_uses_increased_mag(self):
    (grim, _), ball = self.match()
    base = CHARACTER_STATS['Grim Reaper']
    grim.blood_points = GRIM_BLOOD_THRESHOLD * 2
    ball.speed_hit_credit = GAME_LEVEL_PROGRESS_INTERVAL / BALL_SPEED_PER_HIT
    grim.use_skill(2, ball)
    self.assertEqual(blood_level(grim), 3)
    self.assertEqual((grim.current_atk, grim.current_def, grim.current_mag,
                      grim.max_hp, grim.max_stamina, grim.current_speed),
                     (base.atk + 6, base.defense + 3, base.mag + 3,
                      base.max_hp + 6, base.max_stamina + 3, base.speed + 18))
    grim.sp = MAX_SP
    grim.use_skill(3, ball)
    self.assertEqual(ball.smash_mag_bonus, grim.current_mag - 10)

  def test_temporary_speed_bonus_scales_and_combines_with_speed_skill(self):
    (grim, _), ball = self.match()
    grim.scale = 0.7
    grim.base_speed = 370 * grim.scale
    ball.speed_hit_credit = GAME_LEVEL_PROGRESS_INTERVAL / BALL_SPEED_PER_HIT
    grim.use_skill(2, ball)
    grim.speed_timer = 4
    self.assertAlmostEqual(grim.current_speed, (370 + 6) * 0.7 * 2)

  def test_stamina_is_clamped_only_if_above_new_cap_when_main_expires(self):
    for initial in (40, 53):
      with self.subTest(initial=initial):
        (grim, _), ball = self.match()
        ball.speed_hit_credit = GAME_LEVEL_PROGRESS_INTERVAL / BALL_SPEED_PER_HIT
        grim.use_skill(2, ball)
        self.assertEqual(grim.max_stamina, 49)
        grim.stamina = initial
        advance_player_timers(grim, 14)
        self.assertEqual(grim.stamina, initial)
        advance_player_timers(grim, 1)
        self.assertEqual(grim.max_stamina, 48)
        self.assertEqual(grim.stamina, min(initial, 48))

  def test_successful_smash_and_sub_skills_grant_points_before_and_during_main(self):
    (grim, enemy), ball = self.match()
    grim.use_skill(0, ball)
    self.assertEqual(grim.blood_points, 3)
    grim.slot_cooldowns = [0, 0, 0]
    ball.speed_hit_credit = GAME_LEVEL_PROGRESS_INTERVAL / BALL_SPEED_PER_HIT
    grim.use_skill(2, ball)
    grim.use_skill(0, ball)
    self.assertEqual(grim.blood_points, 6)
    grim.use_skill(0, ball)
    grim.use_skill(1, ball)
    self.assertEqual(grim.blood_points, 6)
    grim.use_skill(3, ball)
    self.assertEqual(grim.blood_points, 6)
    grim.sp = MAX_SP
    grim.use_skill(3, ball)
    self.assertEqual(grim.blood_points, 11)
    grim.sp = MAX_SP
    grim.use_skill(3, ball)
    self.assertEqual(grim.blood_points, 11)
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
    grim.use_skill(1, ball)  # Before activation counts toward this skill's limit.
    self.assertEqual(grim.blood_points, 3)
    ball.speed_hit_credit = GAME_LEVEL_PROGRESS_INTERVAL / BALL_SPEED_PER_HIT
    grim.slot_cooldowns = [0, 0, 0]
    grim.use_skill(2, ball)
    for expected in (6, 6, 6):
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

  def test_blood_threshold_is_20_points(self):
    (grim, _), _ = self.match()
    grim.blood_points = 19.99
    self.assertEqual(blood_level(grim), 0)
    grim.blood_points = 20
    self.assertEqual(blood_level(grim), 1)

  def test_hp_bonus_preserves_ratio_on_gain_and_current_hp_on_expiration(self):
    (grim, _), ball = self.match_with_120_hp()
    grim.hp = 60
    grim.blood_points = GRIM_BLOOD_THRESHOLD * 14
    ball.speed_hit_credit = GAME_LEVEL_PROGRESS_INTERVAL / BALL_SPEED_PER_HIT
    grim.use_skill(2, ball)
    self.assertEqual((grim.hp, grim.max_hp), (75, 150))
    advance_player_timers(grim, 14)
    self.assertTrue(grim.grim_active)
    self.assertEqual((grim.hp, grim.max_hp), (75, 150))
    advance_player_timers(grim, 1)
    self.assertEqual((grim.hp, grim.max_hp), (75, 120))
    self.assertFalse(grim.grim_active)
    self.assertEqual(grim.grim_smashes_remaining, 2)

  def test_hp_bonus_expires_by_clamping_without_granting_blood(self):
    (grim, _), ball = self.match_with_120_hp()
    grim.blood_points = GRIM_BLOOD_THRESHOLD * 14
    ball.speed_hit_credit = GAME_LEVEL_PROGRESS_INTERVAL / BALL_SPEED_PER_HIT
    grim.use_skill(2, ball)
    self.assertEqual((grim.hp, grim.max_hp), (150, 150))
    advance_player_timers(grim, 15)
    self.assertEqual((grim.hp, grim.max_hp), (120, 120))
    self.assertEqual(grim.blood_points, GRIM_BLOOD_THRESHOLD * 14)

  def test_main_cooldown_requires_two_successful_own_smashes(self):
    (grim, enemy), ball = self.match()
    grim.blood_points = GRIM_BLOOD_THRESHOLD
    ball.speed_hit_credit = GAME_LEVEL_PROGRESS_INTERVAL / BALL_SPEED_PER_HIT
    grim.use_skill(2, ball)
    self.assertEqual((grim.grim_main_timer, grim.grim_smashes_remaining), (15, 2))
    advance_player_timers(grim, 15)
    self.assertFalse(grim.grim_active)
    self.assertEqual(grim.grim_hp_bonus, 0)
    self.assertEqual((grim.current_atk, grim.current_def, grim.max_stamina),
                     (CHARACTER_STATS['Grim Reaper'].atk, 9, 48))
    grim.use_skill(2, ball)
    self.assertFalse(grim.grim_active)
    advance_player_timers(grim, 60)
    grim.use_skill(2, ball)
    self.assertFalse(grim.grim_active)
    grim.use_skill(3, ball)  # No SP: does not count.
    self.assertEqual(grim.grim_smashes_remaining, 2)
    enemy.sp = MAX_SP
    enemy.use_skill(3, ball)
    self.assertEqual(grim.grim_smashes_remaining, 2)
    ball.clear_smash()
    grim.sp = MAX_SP
    grim.use_skill(3, ball)
    self.assertEqual(grim.grim_smashes_remaining, 1)
    grim.sp = MAX_SP
    grim.use_skill(3, ball)  # The ball is already smashed.
    self.assertEqual(grim.grim_smashes_remaining, 1)
    ball.clear_smash()
    grim.use_skill(3, ball)
    self.assertEqual(grim.grim_smashes_remaining, 0)
    grim.use_skill(2, ball)
    self.assertTrue(grim.grim_active)
    self.assertEqual(grim.grim_smashes_remaining, 2)
    self.assertEqual(grim.blood_points, GRIM_BLOOD_THRESHOLD + 10)
    self.assertEqual(grim.grim_hp_bonus, 4)

  def test_two_smashes_during_active_effect_wait_until_effect_ends(self):
    (grim, _), ball = self.match()
    ball.speed_hit_credit = GAME_LEVEL_PROGRESS_INTERVAL / BALL_SPEED_PER_HIT
    grim.use_skill(2, ball)
    for _ in range(2):
      grim.sp = MAX_SP
      grim.use_skill(3, ball)
      ball.clear_smash()
    self.assertEqual(grim.grim_smashes_remaining, 0)
    grim.use_skill(2, ball)
    self.assertEqual(grim.grim_smashes_remaining, 0)
    advance_player_timers(grim, 15)
    grim.use_skill(2, ball)
    self.assertTrue(grim.grim_active)
    self.assertEqual(grim.grim_smashes_remaining, 2)

  def test_both_sides_actual_hp_damage_grants_points_without_main(self):
    (grim, enemy), ball = self.match()
    before_enemy = enemy.hp
    ball._damage_castle(enemy, grim)
    first_gain = (before_enemy - enemy.hp) / 3.0
    self.assertAlmostEqual(grim.blood_points, first_gain)
    before_grim = grim.hp
    ball._damage_castle(grim, enemy)
    self.assertAlmostEqual(grim.blood_points, first_gain + (before_grim - grim.hp) / 3.0)
    self.assertFalse(grim.grim_active)
    self.assertEqual(grim.current_atk, CHARACTER_STATS['Grim Reaper'].atk)

  def test_both_grim_reapers_gain_points_from_same_hp_loss(self):
    players, ball = make_match((['Power', 'Speed', 'Grim Reaper'],
                                ['Power', 'Speed', 'Grim Reaper']))
    before = players[1].hp
    ball._damage_castle(players[1], players[0])
    expected = (before - players[1].hp) / 3.0
    self.assertGreater(expected, 0)
    for player in players:
      self.assertAlmostEqual(player.blood_points, expected)

  def test_shielded_damage_does_not_grant_points(self):
    (grim, enemy), ball = self.match()
    enemy.hp -= 40
    enemy.add_shield(40, 5)
    ball._damage_castle(enemy, grim)
    self.assertEqual(grim.blood_points, 0)

  def test_corrosion_and_drinker_hp_loss_grant_points(self):
    from smash_demo.shared.simulation.abilities.drinker import advance_drinker
    (grim, enemy), ball = make_match((['Power', 'Speed', 'Grim Reaper'],
                                      ['Power', 'Speed', 'Drinker']))
    enemy.alcohol = 80
    advance_drinker(enemy, 1)
    self.assertAlmostEqual(grim.blood_points, 2 / 3)
    before = grim.hp
    grim.apply_corrosion(10)
    self.assertAlmostEqual(grim.blood_points, 2 / 3 + (before - grim.hp) / 3.0)

  def test_fatal_damage_does_not_revive_the_grim_reaper(self):
    (grim, enemy), ball = self.match()
    ball.speed_hit_credit = GAME_LEVEL_PROGRESS_INTERVAL / BALL_SPEED_PER_HIT
    grim.blood_points = GRIM_BLOOD_THRESHOLD - 1
    grim.use_skill(2, ball)
    grim.hp = 1
    ball._damage_castle(grim, enemy)
    self.assertEqual(grim.hp, 0)

  def test_doubles_bonus_applies_to_shared_health_and_expires(self):
    from smash_demo.shared.simulation.abilities.grim_reaper import bind_match
    (grim, enemy), ball = self.match()
    shared_hp, shared_limit = [120.0], [240.0]
    grim.health, grim.health_limit, grim.initial_max_hp = shared_hp, shared_limit, 240
    teammate = Player(3, 200, 400, (0, 0, 0), {}, [], None, side=1,
                      health=shared_hp, health_limit=shared_limit)
    teammate.initial_max_hp = 240
    grim.teammate, teammate.teammate = teammate, grim
    grim.doubles = teammate.doubles = True
    bind_match(ball, (grim, teammate, enemy))
    ball.speed_hit_credit = GAME_LEVEL_PROGRESS_INTERVAL / BALL_SPEED_PER_HIT
    grim.use_skill(2, ball)
    self.assertEqual((grim.hp, teammate.hp, grim.max_hp, teammate.max_hp), (121, 121, 242, 242))
    advance_player_timers(grim, 15)
    self.assertEqual((grim.hp, teammate.hp, grim.max_hp, teammate.max_hp), (121, 121, 240, 240))

  def test_online_snapshot_applies_temporary_max_hp_and_timer(self):
    from smash_demo.client.prediction.interpolator import apply_online_snapshot
    (server_grim, server_enemy), server_ball = self.match_with_120_hp()
    server_grim.hp = 60
    server_ball.speed_hit_credit = GAME_LEVEL_PROGRESS_INTERVAL / BALL_SPEED_PER_HIT
    server_grim.use_skill(2, server_ball)
    message = sample_snapshot()
    message.payload['players'] = [SnapshotManager.player_state(server_grim, 1),
                                  SnapshotManager.player_state(server_enemy, 2)]
    message.payload['ball']['speed_hit_credit'] = float(server_ball.speed_hit_credit)
    state = decode_message(encode_message(message)).payload
    (client_grim, client_enemy), client_ball = self.match()
    apply_online_snapshot((client_grim, client_enemy), client_ball, state)
    self.assertEqual((client_grim.hp, client_grim.max_hp, client_grim.max_hp_ceiling), (61, 122, 122))
    self.assertEqual((client_grim.grim_main_timer, client_grim.grim_hp_bonus), (15, 2))

  def test_growth_while_active_increases_max_and_current_hp_proportionally(self):
    from smash_demo.shared.simulation.abilities.grim_reaper import record_hp_loss
    (grim, enemy), ball = self.match_with_120_hp()
    ball.speed_hit_credit = GAME_LEVEL_PROGRESS_INTERVAL / BALL_SPEED_PER_HIT
    grim.hp = 60
    grim.use_skill(2, ball)
    self.assertEqual((grim.hp, grim.max_hp), (61, 122))
    record_hp_loss(enemy, 60)
    self.assertEqual((grim.hp, grim.max_hp), (62, 124))
    advance_player_timers(grim, 15)
    self.assertEqual((grim.hp, grim.max_hp), (62, 120))

  def test_doubles_shared_damage_is_counted_once(self):
    (grim, enemy), ball = self.match()
    shared = enemy.health
    teammate = Player(4, 1000, 420, (0, 0, 0), {}, [], None, side=2,
                      health=shared, health_limit=enemy.health_limit)
    from smash_demo.shared.simulation.abilities.grim_reaper import bind_match
    bind_match(ball, (grim, enemy, teammate))
    before = enemy.hp
    ball._damage_castle(enemy, grim)
    self.assertEqual(teammate.hp, enemy.hp)
    self.assertAlmostEqual(grim.blood_points, (before - enemy.hp) / 3.0)

  def test_sub_increases_attack_and_heals_only_actual_enemy_hp_damage(self):
    (grim, enemy), ball = self.match(['Grim Reaper', 'Speed', 'Power'])
    grim.hp = 60
    enemy.hp = 90
    enemy.add_shield(10, 5)
    grim.use_skill(0, ball)
    self.assertEqual(grim.current_atk, 25)
    self.assertEqual(enemy.hp, 90)
    ball._damage_castle(enemy, grim)
    self.assertEqual(enemy.hp, 65)
    self.assertAlmostEqual(grim.hp, 67.5)
    advance_player_timers(grim, 4)
    self.assertEqual(grim.current_atk, 22)

  def test_sub_does_not_heal_from_own_goal_or_excess_damage(self):
    (grim, enemy), ball = self.match(['Grim Reaper', 'Speed', 'Power'])
    grim.hp = 60
    grim.use_skill(0, ball)
    ball._damage_castle(grim, grim)
    self.assertEqual(grim.hp, 24)
    enemy.hp = 5
    ball._damage_castle(enemy, grim)
    self.assertAlmostEqual(grim.hp, 25.5)

  def test_snapshot_round_trip_preserves_blood_and_sub_timer(self):
    (grim, enemy), ball = self.match()
    grim.blood_points = 7.5
    ball.speed_hit_credit = GAME_LEVEL_PROGRESS_INTERVAL / BALL_SPEED_PER_HIT
    grim.use_skill(2, ball)
    grim.grim_sub_timer = 3.0
    message = sample_snapshot()
    message.payload['players'] = [SnapshotManager.player_state(grim, 1), SnapshotManager.player_state(enemy, 2)]
    decoded = decode_message(encode_message(message))
    state = decoded.payload['players'][0]
    self.assertEqual((state['grim_active'], state['blood_points'], state['grim_sub_timer'], state['grim_main_timer'], state['grim_hp_bonus'], state['grim_smashes_remaining']), (True, 7.5, 3.0, 15.0, 2.0, 2))

  def test_server_input_activates_and_updates_authoritative_state(self):
    players, ball = self.match()
    ball.speed_hit_credit = GAME_LEVEL_PROGRESS_INTERVAL / BALL_SPEED_PER_HIT
    players[1].hp -= 10
    client = {'pid': 1, 'last_seq': 0, 'move': [0, 0], 'ack': 0, 'events': set()}
    room = {'players': players, 'ball': ball, 'clients': {1: client}}
    MatchManager.apply_input(room, client, {'seq': 1, 'move': [0, 0], 'events': [{'n': 1, 'slot': 2}]})
    self.assertTrue(players[0].grim_active)
    ball._damage_castle(players[1], players[0])
    MatchManager.update(room, 1 / 60)
    self.assertGreater(players[0].blood_points, 0)

  def test_server_smash_recharge_is_synchronized_and_duplicate_input_is_ignored(self):
    from smash_demo.client.prediction.interpolator import apply_online_snapshot
    from smash_demo.server.snapshot.snapshot_builder import ball_state
    players, ball = self.match()
    ball.speed_hit_credit = GAME_LEVEL_PROGRESS_INTERVAL / BALL_SPEED_PER_HIT
    client = {'pid': 1, 'last_seq': 0, 'move': [0, 0], 'ack': 0, 'events': set()}
    room = {'players': players, 'ball': ball, 'clients': {1: client}}
    MatchManager.apply_input(room, client, {'seq': 1, 'move': [0, 0], 'events': [{'n': 1, 'slot': 2}]})
    players[0].sp = MAX_SP
    event = {'seq': 2, 'move': [0, 0], 'events': [{'n': 2, 'slot': 3}]}
    MatchManager.apply_input(room, client, event)
    MatchManager.apply_input(room, client, event)
    self.assertEqual(players[0].grim_smashes_remaining, 1)
    message = sample_snapshot()
    message.payload['players'] = [SnapshotManager.player_state(players[0], 1),
                                  SnapshotManager.player_state(players[1], 2)]
    message.payload['ball']['speed_hit_credit'] = float(ball.speed_hit_credit)
    decoded = decode_message(encode_message(message)).payload
    (client_grim, client_enemy), client_ball = self.match()
    apply_online_snapshot((client_grim, client_enemy), client_ball, decoded)
    self.assertEqual(client_grim.grim_smashes_remaining, 1)

  def test_invalid_smash_recharge_counts_are_rejected(self):
    from smash_demo.shared.protocol.types import ProtocolError
    (grim, enemy), _ = self.match()
    message = sample_snapshot()
    message.payload['players'] = [SnapshotManager.player_state(grim, 1),
                                  SnapshotManager.player_state(enemy, 2)]
    for value in (-1, 3, 1.5, True):
      with self.subTest(value=value):
        message.payload['players'][0]['grim_smashes_remaining'] = value
        with self.assertRaises(ProtocolError):
          encode_message(message)


if __name__ == '__main__':
  unittest.main()
