"""Booomのチャージ・デバフ・爆発挙動のテスト。"""
import unittest

import game_logic as game


def make_player(pid, team):
  return game.Player(pid, 200 if pid == 1 else 1000, 350, (0, 0, 0), {}, [], None, fixed_team=team)


class BooomTests(unittest.TestCase):
  def setUp(self):
    self.attacker = make_player(1, ["Power", "Speed", "Booom"])
    self.target = make_player(2, ["Booom", "Power", "Speed"])
    self.ball = game.Ball(None)

  def test_charge_and_cooldown(self):
    p = self.attacker
    self.assertEqual(game.BOOOM_STACK_INTERVAL, 4.0)
    self.assertEqual(p.booom_stacks, 1)
    p.update(game.BOOOM_STACK_INTERVAL * 3, None, self.ball, move_override=(0, 0))
    self.assertEqual(p.booom_stacks, 3)
    p.use_skill(2, self.ball)
    self.assertEqual((p.booom_stacks, self.ball.booom_stacks), (0, 3))
    p.update(game.FIXED_COOLDOWNS[2] - 1, None, self.ball, move_override=(0, 0))
    self.assertEqual(p.booom_stacks, 0)
    p.update(1, None, self.ball, move_override=(0, 0))
    self.assertEqual(p.booom_stacks, 1)
    p.update(game.BOOOM_STACK_INTERVAL, None, self.ball, move_override=(0, 0))
    self.assertEqual(p.booom_stacks, 2)

  def test_basic_applies_to_opponents(self):
    self.target.use_skill(0, self.ball)
    self.ball.update(0.001, self.attacker, self.target)
    self.assertGreater(self.attacker.booom_debuff_timer, 0)
    self.assertEqual(self.target.booom_debuff_timer, 0)
    self.ball.x, self.ball.y = self.attacker.x + self.attacker.radius + self.ball.radius - 1, self.attacker.y
    self.ball.vx, self.ball.vy = -100, 0
    self.ball.update(0.001, self.attacker, self.target)
    self.assertEqual(self.attacker.stamina_regen_delay, 2.5 * game.STAMINA_REGEN_DELAY)

  def test_wall_does_not_detonate_bomb(self):
    self.ball.x, self.ball.y = 600, game.FIELD_TOP + self.ball.radius + 1
    self.ball.vx, self.ball.vy = 0, -100
    self.ball.booom_owner, self.ball.booom_side, self.ball.booom_stacks = 1, 1, 1
    self.ball.update(0.01, self.attacker, self.target)
    self.assertEqual(self.ball.booom_owner, 1)
    self.assertIsNone(self.ball.booom_blast)
    self.assertGreater(self.ball.vy, 0)

  def test_player_contact_waits_until_ball_is_actually_hit(self):
    self.target.vx = -1000
    self.ball.x, self.ball.y = self.target.x - 54, self.target.y
    self.ball.vx, self.ball.vy = 290, 0
    self.ball.booom_owner, self.ball.booom_side, self.ball.booom_stacks = 1, 1, 1
    self.ball.update(0.001, self.attacker, self.target)
    self.assertEqual(self.ball.booom_owner, 1)
    self.assertEqual(self.target.booom_flinch_timer, 0)
    self.assertGreater(self.ball.vx, 0)

    self.ball.aura_timers[self.target.pid] = game.AURA_CONTACT_DELAY
    self.ball.update(0.001, self.attacker, self.target)
    self.target.vx = 0
    self.ball.update(0.1, self.attacker, self.target)
    self.assertIsNone(self.ball.booom_owner)
    self.assertGreater(self.target.booom_flinch_timer, 0)
    self.assertLess(self.ball.vx, 0)

  def test_broken_players_core_can_still_detonate_on_reflection(self):
    self.target.break_timer = 1
    self.ball.x, self.ball.y = self.target.x - 40, self.target.y
    self.ball.vx, self.ball.vy = 290, 0
    self.ball.booom_owner, self.ball.booom_side, self.ball.booom_stacks = 1, 1, 1
    self.ball.update(0.001, self.attacker, self.target)
    self.assertLess(self.ball.vx, 0)
    self.ball.update(0.1, self.attacker, self.target)
    self.assertIsNone(self.ball.booom_owner)
    self.assertLess(self.ball.vx, 0)

  def test_owner_hit_detonates_without_harming_owner(self):
    self.ball.x, self.ball.y = self.attacker.x + 54, self.attacker.y
    self.ball.vx, self.ball.vy = -290, 0
    self.ball.booom_owner, self.ball.booom_side, self.ball.booom_stacks = 1, 1, 1
    self.ball.update(0.001, self.attacker, self.target)
    self.ball.update(0.1, self.attacker, self.target)
    self.assertIsNone(self.ball.booom_owner)
    self.assertIsNotNone(self.ball.booom_blast)
    self.assertEqual(self.attacker.booom_flinch_timer, 0)
    self.assertEqual(self.attacker.booom_knockback_x, 0)

  def test_owner_aura_does_not_detonate_before_hit(self):
    self.attacker.vx = 1000
    self.ball.x, self.ball.y = self.attacker.x + 54, self.attacker.y
    self.ball.vx, self.ball.vy = -290, 0
    self.ball.booom_owner, self.ball.booom_side, self.ball.booom_stacks = 1, 1, 1
    self.ball.update(0.001, self.attacker, self.target)
    self.assertEqual(self.ball.booom_owner, 1)
    self.ball.aura_timers[self.attacker.pid] = game.AURA_CONTACT_DELAY
    self.ball.update(0.001, self.attacker, self.target)
    self.attacker.vx = 0
    self.ball.update(0.1, self.attacker, self.target)
    self.assertIsNone(self.ball.booom_owner)

  def test_enemy_castle_still_detonates_bomb(self):
    self.ball.x, self.ball.y = game.FIELD_RIGHT - self.ball.radius - 1, 350
    self.ball.vx, self.ball.vy = 290, 0
    self.ball.booom_owner, self.ball.booom_side, self.ball.booom_stacks = 1, 1, 1
    self.ball.update(0.01, self.attacker, self.target)
    self.assertIsNone(self.ball.booom_owner)
    self.assertIsNotNone(self.ball.booom_blast)
    self.assertEqual(self.target.hp, self.target.max_hp - 16 - 32)

  def test_remote_detonation_requires_one_second_and_preserves_cooldown(self):
    p = self.attacker
    p.use_skill(2, self.ball)
    p.use_skill(2, self.ball)
    self.assertFalse(self.ball.booom_remote_requested)
    p.update(game.BOOOM_REMOTE_DELAY - 0.1, None, self.ball, move_override=(0, 0))
    p.use_skill(2, self.ball)
    self.assertFalse(self.ball.booom_remote_requested)
    p.update(0.1, None, self.ball, move_override=(0, 0))
    cooldown = p.slot_cooldowns[2]
    p.use_skill(2, self.ball)
    self.assertTrue(self.ball.booom_remote_requested)
    self.ball.update(0.001, self.attacker, self.target)
    self.assertIsNone(self.ball.booom_owner)
    self.assertIsNotNone(self.ball.booom_blast)
    self.assertEqual(p.slot_cooldowns[2], cooldown)

  def test_blast_uses_current_regen_delay_at_level_eight(self):
    from smash_demo.shared.rules.ball import GAME_LEVEL_PROGRESS_INTERVAL, BALL_SPEED_PER_HIT
    self.ball.speed_hit_credit = 8 * GAME_LEVEL_PROGRESS_INTERVAL / BALL_SPEED_PER_HIT
    self.ball.x, self.ball.y = self.target.x, self.target.y
    self.ball.booom_owner, self.ball.booom_side, self.ball.booom_stacks = 1, 1, 2
    self.ball.detonate_booom((self.attacker, self.target))
    self.assertAlmostEqual(self.target.booom_forced_delay, 1.4)

  def test_single_charge_preserves_longer_existing_delay(self):
    self.target.booom_forced_delay = 1.8
    self.ball.x, self.ball.y = self.target.x, self.target.y
    self.ball.booom_owner, self.ball.booom_side, self.ball.booom_stacks = 1, 1, 1
    self.ball.detonate_booom((self.attacker, self.target))
    self.assertEqual(self.target.booom_forced_delay, 1.8)

  def test_maximum_blast_radius_has_extra_range(self):
    self.ball.booom_owner, self.ball.booom_side, self.ball.booom_stacks = 1, 1, 3
    self.ball.detonate_booom((self.attacker, self.target))
    self.assertEqual(self.ball.booom_blast[2], game.PLAYER_RADIUS * 3 * 1.5 * 1.25)

  def test_explosion_hits_enemy_and_castle_once(self):
    self.ball.x, self.ball.y = 1090, 350
    self.target.x = 1090
    self.ball.booom_owner, self.ball.booom_side, self.ball.booom_stacks = 1, 1, 2
    self.ball.detonate_booom((self.attacker, self.target))
    self.assertEqual(self.target.hp, self.target.max_hp - 21)
    self.assertAlmostEqual(self.target.stamina, self.target.max_stamina - 10)
    self.assertEqual(self.target.booom_forced_delay, 2 * game.STAMINA_REGEN_DELAY)
    self.assertGreater(self.target.booom_knockback_x, 0)
    self.ball.detonate_booom((self.attacker, self.target))
    self.assertEqual(self.target.hp, self.target.max_hp - 21)

  def test_stack_effects_scale_towards_three_stack_strength(self):
    for stacks, expected_ratio, expected_damage in ((1, 0.6, 16), (2, 0.8, 21), (3, 1.0, 26)):
      with self.subTest(stacks=stacks):
        target = make_player(2, ["Booom", "Power", "Speed"])
        target.x = 1090
        self.ball.x, self.ball.y = 1090, 350
        self.ball.booom_owner, self.ball.booom_side, self.ball.booom_stacks = 1, 1, stacks
        self.ball.detonate_booom((self.attacker, target))
        range_bonus = 1.25 if stacks == 3 else 1.0
        self.assertAlmostEqual(self.ball.booom_blast[2], 117 * expected_ratio * range_bonus)
        self.assertEqual(target.hp, target.max_hp - expected_damage)
        expected_cost = {1: 9, 2: 10, 3: 13}[stacks]
        self.assertAlmostEqual(target.stamina, target.max_stamina - expected_cost)
        self.assertEqual(target.booom_forced_delay, 1.3 if stacks == 1 else 2)
        self.assertAlmostEqual(target.booom_knockback_x, 60 * expected_ratio)

  def test_explosion_uses_owners_attack_at_detonation(self):
    self.ball.x, self.ball.y = 1090, 350
    self.ball.booom_owner, self.ball.booom_side, self.ball.booom_stacks = 1, 1, 3
    self.attacker.basic_power_timer = 4
    self.ball.speed_hit_credit = 200 / game.BALL_SPEED_PER_HIT
    self.ball.detonate_booom((self.attacker, self.target))
    self.assertEqual(self.target.hp, self.target.max_hp - 36)

  def test_forced_delay_blocks_giant_regeneration(self):
    p = self.target
    p.stamina = 20
    p.giant_timer = 4
    p.booom_forced_delay = 2
    p.update(1, None, self.ball, move_override=(0, 0))
    self.assertEqual(p.stamina, 20)
    p.update(1.5, None, self.ball, move_override=(0, 0))
    self.assertAlmostEqual(p.stamina, 20 + p.max_stamina * 0.04)

  def test_knockback_is_followed_by_a_brief_movement_flinch(self):
    self.ball.x, self.ball.y = 950, 350
    self.ball.booom_owner, self.ball.booom_side, self.ball.booom_stacks = 1, 1, 3
    self.ball.detonate_booom((self.attacker, self.target))
    self.assertEqual(self.target.booom_flinch_timer, game.BOOOM_FLINCH_DURATION)
    expected_x = self.target.x + self.target.booom_knockback_x
    self.target.update(0.1, None, self.ball, move_override=(-1, 0))
    self.assertAlmostEqual(self.target.x, expected_x)
    self.target.update(0.5, None, self.ball, move_override=(-1, 0))
    self.assertLess(self.target.x, expected_x)
    self.assertEqual(self.target.booom_flinch_timer, 0)

  def test_all_stack_levels_cause_half_second_flinch(self):
    self.assertEqual(game.BOOOM_FLINCH_DURATION, 0.5)
    for stacks in (1, 2, 3):
      with self.subTest(stacks=stacks):
        target = make_player(2, ["Booom", "Power", "Speed"])
        self.ball.x, self.ball.y = target.x, target.y
        self.ball.booom_owner, self.ball.booom_side, self.ball.booom_stacks = 1, 1, stacks
        self.ball.detonate_booom((self.attacker, target))
        self.assertEqual(target.booom_flinch_timer, 0.5)
        self.assertLess(target.stamina, game.MAX_STAMINA)
        self.assertNotEqual(target.booom_knockback_x, 0)

  def test_flinch_blocks_skills_and_smash_until_it_expires(self):
    p = self.attacker
    p.booom_flinch_timer = game.BOOOM_FLINCH_DURATION
    p.sp = game.MAX_SP
    p.booom_stacks = 3
    for slot in (0, 2, 3):
      p.use_skill(slot, self.ball)
    self.assertEqual(p.basic_power_timer, 0)
    self.assertEqual(p.basic_uses[0], game.BASIC_SKILL_USES)
    self.assertEqual(p.booom_stacks, 3)
    self.assertEqual(p.sp, game.MAX_SP)
    self.assertIsNone(self.ball.booom_owner)
    self.assertFalse(self.ball.is_smashed)
    p.update(game.BOOOM_FLINCH_DURATION, None, self.ball, move_override=(0, 0))
    p.use_skill(0, self.ball)
    self.assertGreater(p.basic_power_timer, 0)

  def test_flinch_also_blocks_card_mode_skills(self):
    p = game.Player(1, 200, 350, (0, 0, 0), {}, [], None)
    p.booom_flinch_timer = game.BOOOM_FLINCH_DURATION
    p.use_skill(1, self.ball)
    self.assertEqual(p.power_timer, 0)
    self.assertEqual(p.skill_cooldown, 0)


  def test_automatic_blast_observes_reflection_and_recorded_hit(self):
    from unittest.mock import patch
    for core in (False,True):
      with self.subTest(core=core):
        self.setUp()
        b,p,e = self.ball,self.attacker,self.target
        e.stamina = 6
        b.x,b.y = e.x-(40 if core else 54),e.y
        b.vx,b.vy = 290,0
        b.booom_owner,b.booom_side,b.booom_stacks = 1,1,1
        original = b.detonate_booom
        def check(players,origin=None):
          self.assertLess(b.vx,0)
          self.assertEqual(b.last_touch_pid,e.pid)
          self.assertEqual(b.hit_count,1)
          self.assertGreater(e.sp,0)
          return original(players,origin=origin)
        with patch.object(b,"detonate_booom",side_effect=check) as blast:
          b.update(.001,p,e)
          self.assertEqual(blast.call_count,0)
          b.update(.1,p,e)
          self.assertEqual(blast.call_count,1)
        self.assertTrue(e.is_broken)

  def test_same_tick_remote_cannot_break_receiver_before_aura_return(self):
    b,p,e = self.ball,self.attacker,self.target
    e.stamina = 6
    b.x,b.y = e.x-e.radius-b.radius-1,e.y
    b.vx,b.vy = 290,0
    p.use_skill(2,b)
    p.slot_cooldowns[2] = game.FIXED_COOLDOWNS[2]-game.BOOOM_REMOTE_DELAY
    p.use_skill(2,b)
    self.assertTrue(b.booom_remote_requested)
    b.update(1/60,p,e)
    self.assertEqual(b.last_touch_pid,e.pid)
    self.assertLess(b.vx,0)
    self.assertGreater(e.sp,0)
    self.assertFalse(e.is_broken)
    b.update(.1,p,e)
    self.assertTrue(e.is_broken)
    self.assertFalse(b.booom_remote_requested)
    self.assertIsNone(b.booom_owner)

  def test_contact_blast_waits_and_follows_the_ball(self):
    b, p, e = self.ball, self.attacker, self.target
    b.x, b.y = e.x - 54, e.y
    b.vx, b.vy = 290, 0
    b.booom_owner, b.booom_side, b.booom_stacks = 1, 1, 1
    b.update(.001, p, e)
    contact_x = b.x
    self.assertLess(b.vx, 0)
    self.assertIsNone(b.booom_blast)
    b.update(.099, p, e)
    self.assertIsNone(b.booom_blast)
    b.update(.001, p, e)
    self.assertIsNotNone(b.booom_blast)
    self.assertAlmostEqual(b.booom_blast[0], b.x)
    self.assertLess(b.booom_blast[0], contact_x)
    self.assertIsNone(b.booom_contact_delay)

  def test_remote_during_contact_delay_does_not_detonate_early(self):
    b, p, e = self.ball, self.attacker, self.target
    b.x, b.y = e.x - 54, e.y
    b.vx, b.vy = 290, 0
    p.use_skill(2, b)
    p.slot_cooldowns[2] = game.FIXED_COOLDOWNS[2] - game.BOOOM_REMOTE_DELAY
    b.update(.001, p, e)
    p.use_skill(2, b)
    b.update(.05, p, e)
    self.assertIsNone(b.booom_blast)
    b.update(.05, p, e)
    self.assertIsNotNone(b.booom_blast)
    self.assertFalse(b.booom_remote_requested)

  def test_automatic_blast_keeps_oblique_return_when_receiver_breaks(self):
    import copy

    for offset in (-20, 20):
      with self.subTest(offset=offset):
        self.setUp()
        b, p, e = self.ball, self.attacker, self.target
        e.stamina = 6
        b.x, b.y = e.x - 52, e.y + offset
        b.vx, b.vy = 290, 0
        b.booom_owner, b.booom_side, b.booom_stacks = 1, 1, 1
        plain_p, plain_e, plain_b = copy.deepcopy((p, e, b))
        plain_b.booom_owner = None

        b.update(1 / 60, p, e)
        plain_b.update(1 / 60, plain_p, plain_e)

        self.assertIsNone(b.booom_blast)
        self.assertEqual(b.last_touch_pid, e.pid)
        self.assertLess(b.vx, 0)
        self.assertAlmostEqual(b.vx, plain_b.vx)
        self.assertAlmostEqual(b.vy, plain_b.vy)
        b.update(.1, p, e)
        self.assertIsNotNone(b.booom_blast)
        self.assertTrue(e.is_broken)

  def test_simultaneous_contacts_finish_before_blast_breaks_receiver(self):
    b, p, e = self.ball, self.attacker, self.target
    p.x, e.x = 600, 700
    e.stamina = 6
    b.x, b.y, b.vx, b.vy = 655, p.y, -290, 0
    b.booom_owner, b.booom_side, b.booom_stacks = 1, 1, 1
    b.update(.001, p, e)
    self.assertEqual(b.hit_count, 2)
    self.assertEqual(b.last_touch_pid, e.pid)
    self.assertGreater(e.sp, 0)
    b.update(.1, p, e)
    self.assertTrue(e.is_broken)
    self.assertIsNotNone(b.booom_blast)

  def test_attached_bomb_does_not_enlarge_ball_contact(self):
    import copy

    for distance in (57, 59, 70):
      with self.subTest(distance=distance):
        self.setUp()
        b, p, e = self.ball, self.attacker, self.target
        b.x, b.y, b.vx, b.vy = e.x - distance, e.y, 290, 0
        b.booom_owner, b.booom_side, b.booom_stacks = 1, 1, 1
        plain_p, plain_e, plain_b = copy.deepcopy((p, e, b))
        plain_b.booom_owner = None
        b.update(.001, p, e)
        plain_b.update(.001, plain_p, plain_e)
        self.assertEqual(b.radius, plain_b.radius)
        self.assertEqual(b.hit_count, plain_b.hit_count)
        self.assertEqual(b.in_aura[e.pid], plain_b.in_aura[plain_e.pid])

  def test_outward_core_overlap_is_not_a_reflection(self):
    b,p,e = self.ball,self.attacker,self.target
    b.x,b.y = e.x-40,e.y
    b.vx,b.vy = -290,0
    b.booom_owner,b.booom_side,b.booom_stacks = 1,1,1
    b.update(.001,p,e)
    self.assertEqual(b.booom_owner,1)
    self.assertIsNone(b.booom_blast)

  def test_outward_aura_overlap_does_not_detonate(self):
    b, p, e = self.ball, self.attacker, self.target
    b.x, b.y = e.x + 54, e.y
    b.vx, b.vy = 290, 0
    b.booom_owner, b.booom_side, b.booom_stacks = 1, 1, 1
    b.update(.001, p, e)
    self.assertGreater(b.vx, 0)
    self.assertEqual(b.booom_owner, 1)
    self.assertIsNone(b.booom_blast)

  def test_castle_contact_reflects_and_damages_before_explosion(self):
    from unittest.mock import patch
    b,p,e = self.ball,self.attacker,self.target
    b.x,b.y = game.FIELD_RIGHT-b.radius-1,350
    b.vx,b.vy = 290,0
    b.booom_owner,b.booom_side,b.booom_stacks = 1,1,1
    original = b.detonate_booom
    def check(players,origin=None):
      self.assertLess(b.vx,0)
      self.assertLess(e.hp,e.max_hp)
      return original(players,origin=origin)
    with patch.object(b,"detonate_booom",side_effect=check) as blast:
      b.update(.01,p,e)
      self.assertEqual(blast.call_count,1)

  def test_free_remote_keeps_original_blast_location(self):
    b,p,e = self.ball,self.attacker,self.target
    b.x,b.y,b.vx,b.vy = 600,350,290,0
    p.use_skill(2,b)
    p.slot_cooldowns[2] = game.FIXED_COOLDOWNS[2]-game.BOOOM_REMOTE_DELAY
    p.use_skill(2,b)
    b.update(1/60,p,e)
    self.assertGreater(b.x,600)
    self.assertEqual(b.booom_blast[:2],[600,350])


if __name__ == "__main__":
  unittest.main()
