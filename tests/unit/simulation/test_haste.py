"""Regression checks for Haste's two-stage skill and ball effects."""
import unittest
import math
from unittest import mock

import game_logic
import main
from smash_demo.server import snapshot as server_snapshot
from smash_demo.shared.simulation import ball_physics


def player(pid, team):
  return main.Player(pid, 200 if pid == 1 else 1000, 250,
                     main.BLUE if pid == 1 else main.RED, {}, [], None,
                     fixed_team=team)


class HasteTests(unittest.TestCase):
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
    self.assertAlmostEqual(main.haste_slash_effect_factor(lifetime / 2), 5 / 6)
    self.assertAlmostEqual(main.haste_slash_effect_factor(0), 2 / 3)
    self.assertAlmostEqual(main.haste_slash_effect_factor(-1), 2 / 3)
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
    self.assertAlmostEqual(observed[2] / observed[0], 2 / 3, delta=0.01)

  def test_basic_increases_smash_damage_and_expires(self):
    attacker = player(1, ["Haste", "Power", "Speed"])
    defender = player(2, ["Power", "Rainbless", "Giant"])
    ball = main.Ball(None)
    attacker.use_skill(0, ball)
    self.assertEqual(attacker.current_mag, main.HASTE_MAG_BONUS)
    ball.activate_smash(attacker.pid, attacker.current_mag)
    ball._damage_castle(defender, attacker)
    self.assertEqual(defender.hp, main.MAX_HP - math.ceil(main.BASE_ATK * 2 + main.HASTE_MAG_BONUS))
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
    for _ in range(5):
      attacker.update(0.05, None, ball, move_override=(0, 0))
    self.assertIsNone(attacker.haste_warp_trail)

  def test_slash_contact_strength_and_distance_decay(self):
    center = main.haste_slash_contact(200 + main.HASTE_SLASH_TIP_OFFSET, 250, 1, 200, 200, 250, 1)
    edge = main.haste_slash_contact(200 + main.HASTE_SLASH_TIP_OFFSET - main.HASTE_SLASH_CURVE, 250 + main.HASTE_SLASH_HALF_HEIGHT, 1, 200, 200, 250, 1)
    self.assertEqual(center, 1)
    self.assertGreater(edge, 0)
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
    for _ in range(30):
      ball.update(0.01, attacker, defender)
    self.assertAlmostEqual(math.atan2(ball.vy, ball.vx), start_angle, places=8)
    for _ in range(12):
      ball.update(0.01, attacker, defender)
    self.assertGreater(math.atan2(ball.vy, ball.vx), start_angle)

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
    self.assertLess(defender.hp, main.MAX_HP - main.BASE_ATK)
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

  def test_steering_changes_direction_without_changing_speed(self):
    for direction in (-1, 1):
      vx, vy = main.haste_steer_velocity(0, 290, direction, 1.0)
      self.assertGreater(vx * direction, 0)
      self.assertAlmostEqual(math.hypot(vx, vy), 290)
      center_x, _ = main.haste_steer_velocity(0, 290, direction, 1.0)
      edge_x, _ = main.haste_steer_velocity(0, 290, direction, 0.25)
      self.assertGreater(abs(center_x), abs(edge_x))
      for incoming_x, incoming_y in ((-direction * 290, 0),
                                     (-direction * 200, 200),
                                     (direction * 200, -200)):
        result_x, result_y = main.haste_steer_velocity(incoming_x, incoming_y, direction, 1.0)
        self.assertGreater(result_x * direction, 0)
        self.assertAlmostEqual(math.hypot(result_x, result_y), math.hypot(incoming_x, incoming_y))

  def test_center_compresses_180_degree_spread_to_30_degrees(self):
    for direction in (-1, 1):
      for angle in (-90, -45, 0, 45, 90):
        radians = math.radians(angle)
        vx = direction * 290 * math.cos(radians)
        vy = 290 * math.sin(radians)
        out_x, out_y = main.haste_steer_velocity(vx, vy, direction, 1.0)
        result_angle = math.degrees(math.atan2(out_y, out_x * direction))
        self.assertAlmostEqual(result_angle, angle * 30 / 180)
        self.assertAlmostEqual(math.hypot(out_x, out_y), 290)

  def test_edge_steering_is_at_least_eighty_percent_of_center(self):
    self.assertAlmostEqual(main.haste_slash_steer_strength(1.0), 1.0)
    self.assertAlmostEqual(main.haste_slash_steer_strength(0.25), 0.8)
    self.assertAlmostEqual(main.haste_slash_steer_strength(0.625), 0.9)
    vx, vy = main.haste_steer_velocity(0, 290, 1, main.haste_slash_steer_strength(0.25))
    self.assertAlmostEqual(math.degrees(math.atan2(vy, vx)) * 2, 60.0)

  def test_reflection_follows_curved_surface_before_steering(self):
    center_vx, center_vy = main.haste_reflect_velocity(200, 80, 250, 250, 1)
    self.assertAlmostEqual(center_vx, -200)
    self.assertAlmostEqual(center_vy, 80)
    upper = main.haste_reflect_velocity(200, 0, 200, 250, 1)
    lower = main.haste_reflect_velocity(200, 0, 300, 250, 1)
    self.assertAlmostEqual(upper[0], lower[0])
    self.assertAlmostEqual(upper[1], -lower[1])
    self.assertAlmostEqual(math.hypot(*upper), 200)
    self.assertNotAlmostEqual(upper[1], 0)

    attacker = player(1, ["Power", "Rainbless", "Haste"])
    defender = player(2, ["Power", "Rainbless", "Giant"])
    attacker.haste_slash = [500, 250, main.HASTE_SLASH_LIFETIME * 0.2, False]
    ball = main.Ball(None)
    ball.x, ball.y, ball.vx, ball.vy = 520, 275, -120, 200
    with mock.patch.object(ball_physics, "haste_reflect_velocity", wraps=main.haste_reflect_velocity) as reflect, \
         mock.patch.object(ball_physics, "haste_steer_velocity", wraps=main.haste_steer_velocity) as steer:
      ball.update(0.001, attacker, defender)
    reflect.assert_called_once()
    steer.assert_called_once()
    self.assertGreaterEqual(steer.call_args.args[3], 0.8)
    self.assertLess(steer.call_args.args[3], 1.0)
    self.assertLess(ball.haste_boost, 1.0)
    reflected = main.haste_reflect_velocity(*reflect.call_args.args)
    self.assertAlmostEqual(steer.call_args.args[0], reflected[0])
    self.assertAlmostEqual(steer.call_args.args[1], reflected[1])

  def test_slash_does_not_reflect_ball_already_moving_toward_enemy(self):
    for pid, direction, x in ((1, 1, 500), (2, -1, 700)):
      attacker = player(pid, ["Power", "Rainbless", "Haste"])
      defender = player(3 - pid, ["Power", "Rainbless", "Giant"])
      attacker.haste_slash = [x, 250, main.HASTE_SLASH_LIFETIME * 0.2, False]
      ball = main.Ball(None)
      ball.x, ball.y, ball.vx, ball.vy = x + direction * 20, 275, direction * 120, 200
      with mock.patch.object(ball_physics, "haste_reflect_velocity", wraps=main.haste_reflect_velocity) as reflect, \
           mock.patch.object(ball_physics, "haste_steer_velocity", wraps=main.haste_steer_velocity) as steer:
        ball.update(0.001, attacker, defender)
      reflect.assert_not_called()
      steer.assert_called_once()
      self.assertGreater(steer.call_args.args[0] * direction, 0)
      self.assertGreater(ball.vx * direction, 0)

  def test_slash_increases_speed_and_castle_damage(self):
    attacker = player(1, ["Power", "Rainbless", "Haste"])
    defender = player(2, ["Power", "Rainbless", "Giant"])
    ball = main.Ball(None)
    ball.apply_haste_slash(1.0, attacker.pid)
    ball._damage_castle(defender, attacker)
    self.assertEqual(defender.hp, main.MAX_HP - math.ceil(main.BASE_ATK * (1 + main.HASTE_DAMAGE_BONUS)))
    ball.update(0.01, attacker, defender)
    self.assertEqual(main.HASTE_SPEED_BONUS, 6.8)
    expected = ball.normal_speed * (1 + main.HASTE_SPEED_BONUS * ball.haste_strength())
    self.assertAlmostEqual(math.hypot(ball.vx, ball.vy), expected)


if __name__ == "__main__":
  unittest.main()
