"""Experimental domain character mechanics and protocol compatibility."""
import math
import unittest
import msgpack

import game_logic as game
from protocol import ProtocolError, decode_message, encode_message
from smash_demo.client.prediction.interpolator import apply_online_snapshot
from smash_demo.shared.rules.characters import ENABLE_EXPERIMENTAL_DOMAIN
from smash_demo.shared.simulation.abilities.domain import (
    DOMAIN_CASTLE_DOT_DURATION, DOMAIN_CASTLE_DOT_PER_SECOND, DOMAIN_DURATION,
    DOMAIN_EXPAND_SECONDS, DOMAIN_SLOW_DURATION, DOMAIN_SLOW_FACTOR,
    DOMAIN_SMASH_MULTIPLIER, domain_bounds, domain_radius, in_domain,
)
from tests.unit.protocol.test_protocol import sample_snapshot


def player(pid, team):
  return game.Player(pid, 200 if pid == 1 else 1000, 350, (0, 0, 0), {}, [], None,
                     fixed_team=team)


@unittest.skipUnless(ENABLE_EXPERIMENTAL_DOMAIN, 'Domain experiment is disabled')
class DomainTests(unittest.TestCase):
  def setUp(self):
    self.owner = player(1, ['Power', 'Speed', 'Domain'])
    self.target = player(2, ['Power', 'Speed', 'Giant'])
    self.ball = game.Ball(None)

  def test_expansion_reaches_own_side_and_dead_zone(self):
    self.owner.use_skill(2, self.ball)
    self.assertEqual(domain_bounds(self.owner), (174, 226, 324, 376))
    self.owner.update(DOMAIN_EXPAND_SECONDS, None, self.ball, move_override=(0, 0))
    left, right, top, bottom = domain_bounds(self.owner)
    self.assertEqual((left, right, top, bottom),
                     (self.ball.geometry.field_left, self.ball.geometry.right_move_limit,
                      self.ball.geometry.field_top, self.ball.geometry.field_bottom))
    self.assertEqual(self.owner.domain_timer, DOMAIN_DURATION - DOMAIN_EXPAND_SECONDS)

  def test_expansion_is_circular_before_filling_the_field(self):
    self.owner.domain_timer = DOMAIN_DURATION - DOMAIN_EXPAND_SECONDS * 0.5
    radius = domain_radius(self.owner)
    self.ball.x, self.ball.y = self.owner.x + radius * 0.7, self.owner.y
    self.assertTrue(in_domain(self.owner, self.ball))
    self.ball.y = self.owner.y + radius * 0.9
    self.assertFalse(in_domain(self.owner, self.ball))
    self.owner.domain_timer = DOMAIN_DURATION - DOMAIN_EXPAND_SECONDS
    self.ball.x, self.ball.y = self.ball.geometry.right_move_limit, self.ball.geometry.field_top
    self.assertTrue(in_domain(self.owner, self.ball))

  def test_right_side_domain_is_mirrored(self):
    self.target.domain_timer = DOMAIN_DURATION - DOMAIN_EXPAND_SECONDS
    left, right, top, bottom = domain_bounds(self.target)
    self.assertEqual((left, right, top, bottom),
                     (self.ball.geometry.left_move_limit, self.ball.geometry.field_right,
                      self.ball.geometry.field_top, self.ball.geometry.field_bottom))

  def test_inside_domain_gains_sp_and_uses_stamina(self):
    self.owner.domain_timer = DOMAIN_DURATION - DOMAIN_EXPAND_SECONDS
    self.ball.x, self.ball.y = 400, 350
    self.ball.vx = self.ball.vy = 0
    self.ball.update(0.1, self.owner, self.target)
    self.assertAlmostEqual(self.owner.sp, 0.5)
    self.assertAlmostEqual(self.owner.stamina, game.MAX_STAMINA - 0.15)
    self.ball.x = 1000
    self.ball.update(0.1, self.owner, self.target)
    self.assertAlmostEqual(self.owner.sp, 0.5)
    self.assertAlmostEqual(self.owner.stamina, game.MAX_STAMINA - 0.15)

  def test_break_cancels_domain_and_sp_gain(self):
    self.owner.domain_timer = DOMAIN_DURATION - DOMAIN_EXPAND_SECONDS
    self.owner.stamina = 0
    self.owner.break_timer = 2.0
    self.ball.x, self.ball.y = 400, 350
    self.ball.vx = self.ball.vy = 0
    self.ball.update(0.1, self.owner, self.target)
    self.assertEqual(self.owner.sp, 0)
    self.assertEqual(self.owner.break_timer, 2.0)
    self.assertEqual(self.owner.domain_timer, 0)

  def test_domain_is_cancelled_immediately_when_stamina_runs_out(self):
    self.owner.domain_timer = DOMAIN_DURATION - DOMAIN_EXPAND_SECONDS
    self.owner.stamina = 0.05
    self.ball.x, self.ball.y = 400, 350
    self.ball.vx = self.ball.vy = 0
    self.ball.update(0.1, self.owner, self.target)
    self.assertTrue(self.owner.is_broken)
    self.assertEqual(self.owner.domain_timer, 0)
    sp_after_break = self.owner.sp
    self.ball.update(0.1, self.owner, self.target)
    self.assertEqual(self.owner.sp, sp_after_break)

  def test_stamina_break_does_not_cancel_already_launched_special_smash(self):
    self.owner.domain_timer = DOMAIN_DURATION - DOMAIN_EXPAND_SECONDS
    self.owner.sp = game.MAX_SP
    self.ball.x, self.ball.y = 400, 350
    self.owner.use_skill(3, self.ball)
    self.owner.consume_stamina(self.owner.stamina)
    self.assertEqual(self.owner.domain_timer, 0)
    self.assertEqual(self.ball.domain_smash_owner, self.owner.pid)

  def test_domain_has_no_aura_reflection_but_core_still_hits(self):
    self.owner.domain_timer = DOMAIN_DURATION - DOMAIN_EXPAND_SECONDS
    self.ball.x, self.ball.y = self.owner.x + 54, self.owner.y
    self.ball.vx, self.ball.vy = -290, 0
    self.ball.update(0.001, self.owner, self.target)
    self.assertLess(self.ball.vx, 0)
    self.assertIsNone(self.ball.last_touch_pid)
    self.ball.x = self.owner.x + self.ball.radius + self.owner.core_radius - 1
    self.ball.update(0.001, self.owner, self.target)
    self.assertGreater(self.ball.vx, 0)
    self.assertEqual(self.ball.last_touch_pid, self.owner.pid)

  def test_normal_aura_reflection_returns_after_domain_expires(self):
    self.owner.domain_timer = 0.1
    self.owner.update(0.1, None, self.ball, move_override=(0, 0))
    self.ball.x, self.ball.y = self.owner.x + 54, self.owner.y
    self.ball.vx, self.ball.vy = -290, 0
    self.ball.update(0.001, self.owner, self.target)
    self.assertGreater(self.ball.vx, 0)

  def test_only_smash_activated_inside_is_empowered(self):
    self.owner.domain_timer = DOMAIN_DURATION - DOMAIN_EXPAND_SECONDS
    self.owner.sp = game.MAX_SP * 2
    self.ball.x, self.ball.y = 400, 350
    self.owner.use_skill(3, self.ball)
    self.assertEqual(self.ball.domain_smash_owner, self.owner.pid)
    self.ball.clear_smash()
    self.owner.skill_cooldown = 0
    self.ball.x = 1000
    self.owner.use_skill(3, self.ball)
    self.assertIsNone(self.ball.domain_smash_owner)

  def test_empowered_smash_slows_opponent_and_clears_on_hit(self):
    self.owner.domain_timer = DOMAIN_DURATION - DOMAIN_EXPAND_SECONDS
    self.owner.sp = game.MAX_SP
    self.ball.x, self.ball.y = 400, 350
    self.owner.use_skill(3, self.ball)
    self.ball.x, self.ball.y = self.target.x - 54, self.target.y
    self.ball.vx, self.ball.vy = 290, 0
    self.ball.update(0.001, self.owner, self.target)
    self.assertAlmostEqual(self.target.domain_slow_timer, DOMAIN_SLOW_DURATION)
    self.assertAlmostEqual(self.target.current_speed, self.target.base_speed * DOMAIN_SLOW_FACTOR)
    self.assertIsNone(self.ball.domain_smash_owner)
    self.target.update(DOMAIN_SLOW_DURATION, None, self.ball, move_override=(0, 0))
    self.assertEqual(self.target.domain_slow_timer, 0)
    self.assertAlmostEqual(self.target.current_speed, self.target.base_speed)

  def test_empowered_castle_hit_and_damage_over_time(self):
    self.ball.activate_smash(self.owner.pid)
    self.ball.domain_smash_owner = self.owner.pid
    self.ball._damage_castle(self.target, self.owner)
    self.assertEqual(self.target.hp, game.MAX_HP - math.ceil(game.BASE_ATK * DOMAIN_SMASH_MULTIPLIER))
    self.assertEqual(self.target.domain_dot_timer, DOMAIN_CASTLE_DOT_DURATION)
    self.target.update(3.0, None, self.ball, move_override=(0, 0))
    self.assertEqual(self.target.hp, game.MAX_HP - math.ceil(game.BASE_ATK * DOMAIN_SMASH_MULTIPLIER)
                     - 3 * DOMAIN_CASTLE_DOT_PER_SECOND)

  def test_damage_over_time_applies_all_ticks_at_server_rate(self):
    self.target.domain_dot_timer = DOMAIN_CASTLE_DOT_DURATION
    for _ in range(180):
      self.target.update(1 / 60, None, self.ball, move_override=(0, 0))
    self.assertEqual(self.target.hp, game.MAX_HP - 3 * DOMAIN_CASTLE_DOT_PER_SECOND)

  def test_damage_over_time_respects_shield(self):
    self.target.hp = 100
    self.target.add_shield(6, 5)
    self.target.domain_dot_timer = DOMAIN_CASTLE_DOT_DURATION
    self.target.update(3.0, None, self.ball, move_override=(0, 0))
    self.assertEqual(self.target.hp, 100)
    self.assertEqual(self.target.shield_amount, 0)

  def test_expanding_aura_does_not_release_existing_rubbing_as_spin(self):
    self.owner.domain_timer = DOMAIN_DURATION
    self.ball.x, self.ball.y = self.owner.x + 54, self.owner.y
    self.ball.vx, self.ball.vy = -290, 0
    self.ball.in_aura[self.owner.pid] = True
    self.ball.rubbing[self.owner.pid] = 3.0
    self.ball.update(0.001, self.owner, self.target)
    self.assertFalse(self.ball.in_aura[self.owner.pid])
    self.assertEqual(self.ball.curve_rate, 0.0)

  def test_sub_skill_shield(self):
    owner = player(1, ['Domain', 'Speed', 'Power'])
    owner.hp = 100
    owner.use_skill(0, self.ball)
    self.assertEqual(owner.shield_amount, 12)

  def test_domain_snapshot_roundtrip_and_client_application(self):
    message = sample_snapshot()
    owner = message.payload['players'][0]
    owner['fixed_team'] = ['Power', 'Speed', 'Domain']
    owner['slots'] = ['Power', 'Speed', 'Domain', 'Smash Ball']
    owner['domain_timer'] = 4.0
    owner['domain_slow_timer'] = 0.0
    owner['domain_dot_timer'] = 0.0
    message.payload['ball']['domain_smash_owner'] = 1
    decoded = decode_message(encode_message(message))
    self.assertEqual(decoded.payload['players'][0]['domain_timer'], 4.0)
    self.assertEqual(decoded.payload['ball']['domain_smash_owner'], 1)
    apply_online_snapshot((self.owner, self.target), self.ball, decoded.payload)
    self.assertEqual(self.owner.domain_timer, 4.0)
    self.assertEqual(self.ball.domain_smash_owner, 1)

  def test_domain_wire_uses_optional_extension_without_changing_base_arrays(self):
    normal = sample_snapshot()
    normal_wire = msgpack.unpackb(encode_message(normal), raw=False)
    self.assertNotIn('domain', normal_wire['payload'])
    normal.payload['players'][0]['fixed_team'] = ['Power', 'Speed', 'Domain']
    encoded = encode_message(normal)
    extended = msgpack.unpackb(encoded, raw=False)
    self.assertIn('domain', extended['payload'])
    self.assertEqual(len(extended['payload']['players'][0]),
                     len(normal_wire['payload']['players'][0]))
    self.assertEqual(len(extended['payload']['ball']), len(normal_wire['payload']['ball']))
    extended['payload']['domain']['players'][0][0] = -1.0
    with self.assertRaises(ProtocolError):
      decode_message(msgpack.packb(extended, use_bin_type=True, use_single_float=True))


if __name__ == '__main__':
  unittest.main()
