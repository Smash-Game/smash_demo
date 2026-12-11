"""Hasteの2段階スキルとボール効果のリグレッションテスト。"""
import unittest
import math
from unittest import mock

import main
from smash_demo.server import snapshot as server_snapshot
from smash_demo.shared.simulation import ball_physics
from smash_demo.shared.simulation.ball_motion import apply_ball_spin


def player(pid, team):
  return main.Player(pid, 200 if pid == 1 else 1000, 250,
                     main.BLUE if pid == 1 else main.RED, {}, [], None,
                     fixed_team=team)


class HasteTests(unittest.TestCase):
  def test_own_smash_is_blocked_during_slash_and_its_ball_effect(self):
    attacker = player(1, ["Power", "Rainbless", "Haste"])
    other = player(2, ["Power", "Rainbless", "Giant"])
    ball = main.Ball(None)
    attacker.sp = other.sp = main.MAX_SP
    attacker.haste_slash = [200, 250, main.HASTE_SLASH_LIFETIME, True]
    attacker.use_skill(3, ball)
    self.assertIsNone(ball.smash_owner)
    self.assertEqual(attacker.sp, main.MAX_SP)

    attacker.haste_slash = None
    ball.apply_haste_slash(0.8, attacker.pid)
    attacker.use_skill(3, ball)
    self.assertIsNone(ball.smash_owner)
    self.assertEqual(attacker.sp, main.MAX_SP)
    other.use_skill(3, ball)
    self.assertEqual(ball.smash_owner, other.pid)

    ball.clear_smash()
    ball.apply_haste_slash(0.8, attacker.pid)
    attacker.haste_smash_sealed = True
    ball.haste_distance = main.HASTE_BOOST_DISTANCE * ball.scale
    attacker.use_skill(3, ball)
    self.assertIsNone(ball.smash_owner)
    self.assertEqual(attacker.sp, main.MAX_SP)
    ball.x, ball.y = other.x, other.y
    ball._collide_player(other, (attacker, other), 0, 1, 0.01, 0.01)
    attacker.use_skill(3, ball)
    self.assertEqual(ball.smash_owner, attacker.pid)
    self.assertEqual(attacker.sp, 0)

  def test_second_stage_is_blocked_only_during_own_smash(self):
    for smash_owner, produces_slash in ((1, False), (2, True), (None, True)):
      with self.subTest(smash_owner=smash_owner):
        attacker = player(1, ["Power", "Rainbless", "Haste"])
        ball = main.Ball(None)
        attacker.haste_rift = [200, 250]
        attacker.x, attacker.y = 300, 300
        if smash_owner is not None:
          ball.activate_smash(smash_owner)
        attacker.use_skill(2, ball)
        if not produces_slash:
          self.assertEqual((attacker.x, attacker.y), (300, 300))
          self.assertEqual(attacker.haste_rift, [200, 250])
          self.assertIsNone(attacker.haste_warp_trail)
          self.assertIsNone(attacker.haste_slash)
          self.assertFalse(attacker.haste_smash_sealed)
          self.assertEqual(attacker.slot_cooldowns[2], 0)
          ball.clear_smash()
          attacker.use_skill(2, ball)
        self.assertEqual((attacker.x, attacker.y), (200, 250))
        self.assertIsNone(attacker.haste_rift)
        self.assertEqual(attacker.haste_warp_trail[:4], [300, 300, 200, 250])
        self.assertEqual(attacker.slot_cooldowns[2], main.HASTE_SPECIAL_COOLDOWN)
        self.assertIsNotNone(attacker.haste_slash)
        self.assertTrue(attacker.haste_smash_sealed)
        if not produces_slash:
          self.assertIsNone(ball.smash_owner)
          continue
        self.assertEqual(ball.smash_owner, smash_owner)

  def test_first_stage_can_place_rift_during_own_smash(self):
    attacker = player(1, ["Power", "Rainbless", "Haste"])
    ball = main.Ball(None)
    ball.activate_smash(attacker.pid)
    attacker.use_skill(2, ball)
    self.assertEqual(attacker.haste_rift, [attacker.x, attacker.y])
    self.assertEqual(attacker.slot_cooldowns[2], main.HASTE_RIFT_DELAY)

  def test_seal_survives_slash_expiry_boost_expiry_and_wall_bounce_until_castle(self):
    from smash_demo.shared.simulation.ball_boundaries import resolve_horizontal_boundary, resolve_vertical_boundary
    attacker = player(1, ["Power", "Rainbless", "Haste"])
    defender = player(2, ["Power", "Rainbless", "Giant"])
    ball = main.Ball(None)
    attacker.sp = main.MAX_SP
    attacker.haste_rift = [200, 250]
    attacker.use_skill(2, ball)
    self.assertTrue(attacker.haste_smash_sealed)
    attacker.haste_slash = None
    ball.apply_haste_slash(0.8, attacker.pid)
    ball.haste_distance = main.HASTE_BOOST_DISTANCE * ball.scale - 0.1
    ball.vx, ball.vy = 200, 0
    ball._step_haste_slashes((attacker, defender), 0.01)
    self.assertEqual(ball.haste_boost, 0)
    self.assertTrue(attacker.haste_smash_sealed)
    ball.y = ball.geometry.field_top + ball.radius - 1
    resolve_vertical_boundary(ball)
    attacker.use_skill(3, ball)
    self.assertIsNone(ball.smash_owner)
    self.assertEqual(attacker.sp, main.MAX_SP)
    ball.x = ball.geometry.field_right - ball.radius + 1
    resolve_horizontal_boundary(ball, (attacker, defender), attacker, defender)
    self.assertFalse(attacker.haste_smash_sealed)
    attacker.use_skill(3, ball)
    self.assertEqual(ball.smash_owner, attacker.pid)

  def test_missed_slash_remains_sealed_until_ball_contacts_player(self):
    attacker = player(1, ["Power", "Rainbless", "Haste"])
    defender = player(2, ["Power", "Rainbless", "Giant"])
    ball = main.Ball(None)
    attacker.sp = main.MAX_SP
    attacker.haste_rift = [200, 250]
    attacker.use_skill(2, ball)
    attacker.haste_slash = None
    attacker.use_skill(3, ball)
    self.assertIsNone(ball.smash_owner)
    ball.x, ball.y = defender.x, defender.y
    ball._collide_player(defender, (attacker, defender), 0, 1, 0.01, 0.01)
    self.assertFalse(attacker.haste_smash_sealed)
    attacker.use_skill(3, ball)
    self.assertEqual(ball.smash_owner, attacker.pid)

  def test_doubles_teammate_is_not_treated_as_the_effect_owner(self):
    attacker = player(1, ["Power", "Rainbless", "Haste"])
    teammate = player(3, ["Power", "Rainbless", "Haste"])
    teammate.side = attacker.side
    teammate.sp = main.MAX_SP
    ball = main.Ball(None)
    ball.apply_haste_slash(0.8, attacker.pid)
    teammate.use_skill(3, ball)
    self.assertEqual(ball.smash_owner, teammate.pid)

    ball.clear_smash()
    ball.activate_smash(attacker.pid)
    teammate.haste_rift = [200, 250]
    teammate.use_skill(2, ball)
    self.assertIsNotNone(teammate.haste_slash)

  def test_slash_smash_restriction_survives_online_snapshot(self):
    attacker = player(1, ["Power", "Rainbless", "Haste"])
    defender = player(2, ["Power", "Rainbless", "Giant"])
    ball = main.Ball(None)
    attacker.sp = main.MAX_SP
    ball.apply_haste_slash(0.8, attacker.pid)
    attacker.haste_smash_sealed = True
    ball.haste_boost = 0
    snapshot = {"players": [server_snapshot.player_state(attacker), server_snapshot.player_state(defender)],
                "ball": server_snapshot.ball_state(ball)}
    restored = player(1, ["Power", "Rainbless", "Haste"])
    restored_ball = main.Ball(None)
    main.apply_online_snapshot((restored, defender), restored_ball, snapshot)
    self.assertTrue(restored.haste_smash_sealed)
    restored.use_skill(3, restored_ball)
    self.assertIsNone(restored_ball.smash_owner)
    self.assertEqual(restored.sp, main.MAX_SP)

  def test_rounded_slash_preserves_tip_and_arc_length(self):
    def arc_length(half_height, curve):
      return (math.hypot(half_height, 2 * curve)
              + half_height ** 2 / (2 * curve) * math.asinh(2 * curve / half_height))
    self.assertEqual(main.HASTE_SLASH_TIP_OFFSET, 37.5)
    self.assertGreater(main.HASTE_SLASH_CURVE, 37.5)
    self.assertAlmostEqual(arc_length(main.HASTE_SLASH_HALF_HEIGHT, main.HASTE_SLASH_CURVE),
                           arc_length(106.25, 37.5), places=5)

  def test_slash_effect_weakens_over_lifetime(self):
    lifetime = main.HASTE_SLASH_LIFETIME
    self.assertAlmostEqual(main.haste_slash_effect_factor(lifetime), 1.0)
    self.assertAlmostEqual(main.haste_slash_effect_factor(lifetime - main.HASTE_SLASH_PERFECT_WINDOW), 1.0)
    self.assertLess(main.haste_slash_effect_factor(lifetime - main.HASTE_SLASH_PERFECT_WINDOW - 0.001), 1.0)
    self.assertAlmostEqual(main.haste_slash_effect_factor(0), 0.4)
    self.assertAlmostEqual(main.haste_slash_effect_factor(-1), 0.4)
    observed = []
    for remaining in (lifetime, lifetime / 2, lifetime * 0.01):
      attacker = player(1, ["Power", "Rainbless", "Haste"])
      defender = player(2, ["Power", "Rainbless", "Giant"])
      attacker.haste_slash = [500, 250, remaining, False]
      ball = main.Ball(None)
      ball.x, ball.y, ball.vx, ball.vy = 520, 250, 0, 0
      ball.update(0.001, attacker, defender)
      observed.append(ball.haste_boost)
    self.assertGreater(observed[0], observed[1])
    self.assertGreater(observed[1], observed[2])
    self.assertAlmostEqual(observed[2] / observed[0], 0.4, delta=0.01)

  def test_basic_increases_smash_damage_and_expires(self):
    attacker = player(1, ["Haste", "Power", "Speed"])
    defender = player(2, ["Power", "Rainbless", "Giant"])
    ball = main.Ball(None)
    attacker.use_skill(0, ball)
    self.assertEqual(attacker.current_mag, main.HASTE_MAG_BONUS)
    ball.activate_smash(attacker.pid, attacker.current_mag)
    ball._damage_castle(defender, attacker)
    self.assertEqual(defender.hp, main.MAX_HP - math.ceil((main.BALL_BASE_DAMAGE + main.BASE_ATK) * 2 + main.HASTE_MAG_BONUS))
    for _ in range(81):
      attacker.update(0.05, None, ball, move_override=(0, 0))
    self.assertEqual(attacker.current_mag, 0)

  def test_rift_cannot_be_used_early_and_returns_to_marker(self):
    attacker = player(1, ["Power", "Rainbless", "Haste"])
    ball = main.Ball(None)
    attacker.use_skill(2, ball)
    attacker.x, attacker.y = 300, 300
    attacker.use_skill(2, ball)
    self.assertEqual((attacker.x, attacker.y), (300, 300))
    for _ in range(61):
      attacker.update(0.05, None, ball, move_override=(0, 0))
    self.assertEqual((attacker.x, attacker.y), (300, 300))
    self.assertIsNone(attacker.haste_slash)
    attacker.use_skill(2, ball)
    self.assertEqual((attacker.x, attacker.y), (200, 250))
    self.assertIsNone(attacker.haste_rift)
    self.assertIsNotNone(attacker.haste_slash)
    self.assertEqual(attacker.haste_warp_trail[:4], [300, 300, 200, 250])
    self.assertEqual(attacker.slot_cooldowns[2], main.HASTE_SPECIAL_COOLDOWN)
    attacker.update(main.HASTE_WARP_RIFT_HOLD_DURATION, None, ball, move_override=(0, 0))
    self.assertIsNotNone(attacker.haste_warp_trail)
    attacker.update(main.HASTE_WARP_RIFT_CLOSE_DURATION + 0.01, None, ball, move_override=(0, 0))
    self.assertIsNotNone(attacker.haste_warp_trail)
    attacker.update(main.HASTE_WARP_RIFT_CLOSED_HOLD_DURATION, None, ball, move_override=(0, 0))
    self.assertIsNotNone(attacker.haste_warp_trail)
    attacker.update(main.HASTE_WARP_RIFT_FADE_DURATION, None, ball, move_override=(0, 0))
    self.assertIsNone(attacker.haste_warp_trail)

  def test_slash_contact_strength_and_distance_decay(self):
    center = main.haste_slash_contact(200 + main.HASTE_SLASH_TIP_OFFSET, 250, 1, 200, 200, 250, 1)
    edge = main.haste_slash_contact(200 + main.HASTE_SLASH_TIP_OFFSET - main.HASTE_SLASH_CURVE, 250 + main.HASTE_SLASH_HALF_HEIGHT, 1, 200, 200, 250, 1)
    self.assertEqual(center, 1)
    self.assertAlmostEqual(edge, 0.2)
    self.assertLess(edge, center)
    for fraction in (-0.2, -0.1, 0, 0.1, 0.2):
      x = 200 + main.HASTE_SLASH_TIP_OFFSET - main.HASTE_SLASH_CURVE * fraction ** 2
      y = 250 + main.HASTE_SLASH_HALF_HEIGHT * fraction
      self.assertAlmostEqual(main.haste_slash_contact(x, y, 0.01, 200, 200, 250, 1), 1.0)
    fraction = 0.4
    x = 200 + main.HASTE_SLASH_CURVE * (1 - fraction ** 2)
    y = 250 + main.HASTE_SLASH_HALF_HEIGHT * fraction
    self.assertLess(main.haste_slash_contact(x, y, 0.01, 200, 200, 250, 1), 1.0)
    self.assertEqual(main.haste_slash_contact(200, 400, 1, 200, 200, 250, 1), 0)
    attacker = player(1, ["Power", "Rainbless", "Haste"])
    defender = player(2, ["Power", "Rainbless", "Giant"])
    attacker.haste_slash = [200, 250, main.HASTE_SLASH_LIFETIME]
    ball = main.Ball(None)
    ball.x, ball.y, ball.vx, ball.vy = 270, 250, -290, 0
    for _ in range(40):
      ball.update(1 / 60, attacker, defender)
      if attacker.haste_slash is not None and len(attacker.haste_slash) > 3 and attacker.haste_slash[3]:
        break
    self.assertIsNotNone(attacker.haste_slash)
    self.assertTrue(attacker.haste_slash[3])
    self.assertGreater(ball.haste_boost, 0)
    elapsed_distance = ball.haste_distance
    ball.update(1 / 60, attacker, defender)
    self.assertIsNotNone(attacker.haste_slash)
    self.assertGreater(ball.haste_distance, elapsed_distance)
    ball.haste_distance = main.HASTE_BOOST_DISTANCE / 2
    self.assertAlmostEqual(ball.haste_strength(), ball.haste_boost / 2)
    ball.haste_distance = main.HASTE_BOOST_DISTANCE
    self.assertEqual(ball.haste_strength(), 0)

  def test_online_snapshot_preserves_haste_effects(self):
    attacker = player(1, ["Power", "Rainbless", "Haste"])
    defender = player(2, ["Power", "Rainbless", "Giant"])
    attacker.haste_rift = [200, 250]
    attacker.haste_slash = [300, 250, 0.5]
    attacker.haste_warp_trail = [300, 300, 200, 250, 0.2]
    ball = main.Ball(None)
    ball.apply_haste_slash(0.7, attacker.pid)
    snapshot = {"players": [server_snapshot.player_state(attacker), server_snapshot.player_state(defender)],
                "ball": server_snapshot.ball_state(ball)}
    restored = player(1, ["Power", "Rainbless", "Haste"])
    restored_ball = main.Ball(None)
    main.apply_online_snapshot((restored, defender), restored_ball, snapshot)
    self.assertEqual(restored.haste_rift, attacker.haste_rift)
    self.assertEqual(restored.haste_slash, attacker.haste_slash)
    self.assertEqual(restored.haste_warp_trail, attacker.haste_warp_trail)
    self.assertEqual(restored_ball.haste_boost, ball.haste_boost)

  def test_slash_remains_visible_after_immediate_hit(self):
    attacker = player(1, ["Power", "Rainbless", "Haste"])
    defender = player(2, ["Power", "Rainbless", "Giant"])
    attacker.haste_slash = [500, 250, main.HASTE_SLASH_LIFETIME, False]
    ball = main.Ball(None)
    ball.x, ball.y, ball.vx, ball.vy = 530, 250, 290, 0
    ball.update(1 / 60, attacker, defender)
    self.assertIsNotNone(attacker.haste_slash)
    self.assertTrue(attacker.haste_slash[3])
    self.assertGreater(ball.haste_boost, 0)

  def test_slash_restarts_straight_flight_before_spin_curves(self):
    attacker = player(1, ["Power", "Rainbless", "Haste"])
    defender = player(2, ["Power", "Rainbless", "Giant"])
    attacker.haste_slash = [100, 350, main.HASTE_SLASH_LIFETIME, False]
    ball = main.Ball(None)
    ball.x, ball.y, ball.vx, ball.vy = 100, 350, 290, 0
    ball.curve_rate, ball.spin_elapsed = 0.6, 2.0
    ball.update(0.001, attacker, defender)
    self.assertTrue(attacker.haste_slash[3])
    self.assertAlmostEqual(ball.curve_rate, 0.6)
    self.assertAlmostEqual(ball.spin_elapsed, 0.0)
    start_angle = math.atan2(ball.vy, ball.vx)
    remaining_delay = main.SPIN_DELAY_DISTANCE - ball.spin_distance
    speed = math.hypot(ball.vx, ball.vy)
    apply_ball_spin(ball, remaining_delay / speed * 0.9)
    self.assertAlmostEqual(math.atan2(ball.vy, ball.vx), start_angle, places=8)
    apply_ball_spin(ball, remaining_delay / speed * 0.2)
    self.assertGreater(math.atan2(ball.vy, ball.vx), start_angle)

  def test_slash_weakens_boost_for_ball_from_own_castle(self):
    for pid, direction, x in ((1, 1, 500), (2, -1, 700)):
      strengths = []
      for vx in (-direction * 290, direction * 290, 0):
        attacker = player(pid, ["Power", "Rainbless", "Haste"])
        attacker.haste_slash = [x, 250, main.HASTE_SLASH_LIFETIME, False]
        ball = main.Ball(None)
        ball.x, ball.y, ball.vx, ball.vy = x, 250, vx, 290 if vx == 0 else 0
        ball._step_haste_slashes((attacker,), 0.001)
        self.assertTrue(attacker.haste_slash[3])
        self.assertGreater(ball.vx * direction, 0)
        strengths.append(ball.haste_boost)
      self.assertGreater(strengths[0], 0)
      self.assertAlmostEqual(strengths[1], strengths[0] * 0.7)
      self.assertAlmostEqual(strengths[2], strengths[0])

  def test_haste_boost_survives_wall_but_ends_on_player_contact(self):
    attacker = player(1, ["Power", "Rainbless", "Haste"])
    defender = player(2, ["Power", "Rainbless", "Giant"])
    ball = main.Ball(None)
    ball.x, ball.y, ball.vx, ball.vy = 600, main.FIELD_TOP + ball.radius + 1, 0, -290
    ball.activate_smash(attacker.pid)
    ball.apply_haste_slash(1.0, attacker.pid)
    ball.update(0.01, attacker, defender)
    self.assertGreater(ball.haste_boost, 0)
    self.assertTrue(ball.is_smashed)
    self.assertGreater(ball.vy, 0)
    self.assertAlmostEqual(math.hypot(ball.vx, ball.vy),
                           ball.normal_speed * 2 * (1 + main.HASTE_SPEED_BONUS * ball.haste_strength()))

    ball = main.Ball(None)
    ball.x, ball.y, ball.vx, ball.vy = 265, 250, -290, 0
    ball.apply_haste_slash(1.0, attacker.pid)
    ball.update(0.01, attacker, defender)
    self.assertEqual(ball.haste_boost, 0)

  def test_castle_takes_boosted_damage_before_haste_is_cleared(self):
    attacker = player(1, ["Power", "Rainbless", "Haste"])
    defender = player(2, ["Power", "Rainbless", "Giant"])
    ball = main.Ball(None)
    ball.x, ball.y, ball.vx, ball.vy = main.FIELD_RIGHT - ball.radius - 1, 450, 290, 0
    ball.apply_haste_slash(0.2, attacker.pid)
    ball.update(0.01, attacker, defender)
    self.assertLess(defender.hp, main.MAX_HP - main.BALL_BASE_DAMAGE - main.BASE_ATK)
    self.assertEqual(ball.haste_boost, 0)

  def test_slash_grows_and_pushes_toward_opponent(self):
    self.assertAlmostEqual(main.haste_slash_size(main.HASTE_SLASH_LIFETIME), 0.3)
    self.assertAlmostEqual(main.haste_slash_size(main.HASTE_SLASH_LIFETIME - main.HASTE_SLASH_GROWTH_TIME / 2), 0.65)
    self.assertAlmostEqual(main.haste_slash_size(main.HASTE_SLASH_LIFETIME - main.HASTE_SLASH_GROWTH_TIME), 1.0)
    self.assertAlmostEqual(main.HASTE_SLASH_SPEED * main.HASTE_SLASH_LIFETIME, 100.0)
    for pid, ball_x, slash_x, incoming in ((1, 500, 500, -290), (2, 700, 700, 290)):
      attacker = player(pid, ["Power", "Rainbless", "Haste"])
      defender = player(3 - pid, ["Power", "Rainbless", "Giant"])
      attacker.haste_slash = [slash_x, 250, main.HASTE_SLASH_LIFETIME, False]
      ball = main.Ball(None)
      ball.x, ball.y, ball.vx, ball.vy = ball_x, 250, incoming, 0
      ball.update(1 / 60, attacker, defender)
      self.assertTrue(attacker.haste_slash[3])
      self.assertGreater(ball.vx * (1 if pid == 1 else -1), 0)

  def test_slash_strongly_pushes_sideways_ball_toward_enemy(self):
    for pid, x in ((1, 500), (2, 700)):
      attacker = player(pid, ["Power", "Rainbless", "Haste"])
      defender = player(3 - pid, ["Power", "Rainbless", "Giant"])
      attacker.haste_slash = [x, 250, main.HASTE_SLASH_LIFETIME, False]
      ball = main.Ball(None)
      ball.x, ball.y, ball.vx, ball.vy = x, 250, 0, 290
      ball.update(1 / 60, attacker, defender)
      self.assertTrue(attacker.haste_slash[3])
      self.assertGreater(ball.vx * (1 if pid == 1 else -1), abs(ball.vy) * 2)

  def test_slash_launch_angle_depends_on_contact_not_incoming_direction(self):
    for direction in (-1, 1):
      for fraction, expected_angle in ((-2, -15), (-1, -15), (-0.5, -7.5),
                                       (0, 0), (0.5, 7.5), (1, 15), (2, 15)):
        for vx, vy in ((290, 0), (-290, 0), (0, 290), (0, -290)):
          with self.subTest(direction=direction, fraction=fraction, vx=vx, vy=vy):
            out_x, out_y = main.haste_slash_launch_velocity(
                vx, vy, 250 + main.HASTE_SLASH_HALF_HEIGHT * fraction, 250, direction)
            self.assertAlmostEqual(math.degrees(math.atan2(out_y, out_x * direction)), expected_angle)
            self.assertAlmostEqual(math.hypot(out_x, out_y), 290)

  def test_slash_uses_contact_position_to_launch(self):
    for pid, direction, x in ((1, 1, 500), (2, -1, 700)):
      attacker = player(pid, ["Power", "Rainbless", "Haste"])
      defender = player(3 - pid, ["Power", "Rainbless", "Giant"])
      attacker.haste_slash = [x, 250, main.HASTE_SLASH_LIFETIME * 0.2, False]
      ball = main.Ball(None)
      ball.x, ball.y, ball.vx, ball.vy = x + direction * 20, 275, -direction * 120, 200
      with mock.patch.object(ball_physics, "haste_slash_launch_velocity", wraps=main.haste_slash_launch_velocity) as launch:
        ball.update(0.001, attacker, defender)
      launch.assert_called_once()
      vx, vy = main.haste_slash_launch_velocity(*launch.call_args.args)
      self.assertGreater(vx * direction, 0)
      self.assertAlmostEqual(math.atan2(ball.vy, ball.vx * direction), math.atan2(vy, vx * direction))

  def test_slash_increases_speed_and_castle_damage(self):
    attacker = player(1, ["Power", "Rainbless", "Haste"])
    defender = player(2, ["Power", "Rainbless", "Giant"])
    ball = main.Ball(None)
    ball.apply_haste_slash(1.0, attacker.pid)
    ball._damage_castle(defender, attacker)
    self.assertEqual(defender.hp, main.MAX_HP - math.ceil((main.BALL_BASE_DAMAGE + main.BASE_ATK) * (1 + main.HASTE_DAMAGE_BONUS)))
    ball.update(0.01, attacker, defender)
    self.assertEqual(main.HASTE_SPEED_BONUS, 6.0)
    expected = ball.normal_speed * (1 + main.HASTE_SPEED_BONUS * ball.haste_strength())
    self.assertAlmostEqual(math.hypot(ball.vx, ball.vy), expected)


if __name__ == "__main__":
  unittest.main()
