"""Drinkerのストック、酔い、シールドと移動。"""
import math
import unittest

import game_logic as game
from smash_demo.shared.simulation.abilities.drinker import wobble_drift
from smash_demo.client.prediction.reconciler import predict_online_player


def player(team):
  return game.Player(1, 200, 350, (0, 0, 0), {}, [], None, fixed_team=team)


class DrinkerTests(unittest.TestCase):
  def test_recharge_does_not_sober_a_single_drink_completely(self):
    p = player(["Power", "Speed", "Drinker"])
    ball = game.Ball(None)
    p.use_skill(2, ball)
    p.update(game.DRINKER_BOTTLE_INTERVAL, None, ball, move_override=(0, 0))
    self.assertEqual(p.drinker_bottles, game.DRINKER_MAX_BOTTLES)
    self.assertAlmostEqual(p.alcohol, 8.2)

  def test_alcohol_damage_starts_above_seventy(self):
    p = player(["Power", "Speed", "Drinker"])
    p.hp, p.alcohol = 80, 70
    p.update(1, None, game.Ball(None), move_override=(0, 0))
    self.assertEqual(p.hp, 80)

  def test_three_initial_bottles_can_reach_alcohol_break_after_recharge(self):
    p = player(["Power", "Speed", "Drinker"])
    ball = game.Ball(None)
    for _ in range(game.DRINKER_MAX_BOTTLES):
      p.use_skill(2, ball)
    self.assertEqual(p.alcohol, 75)
    self.assertFalse(p.is_broken)
    for _ in range(5):
      p.update(game.DRINKER_BOTTLE_INTERVAL, None, ball, move_override=(0, 0))
      p.use_skill(2, ball)
      if p.is_broken:
        break
    self.assertTrue(p.is_broken)
    self.assertEqual(p.alcohol, game.DRINKER_ALCOHOL_MAX)

  def test_drinks_use_stocks_without_cooldown_and_shields_expire(self):
    p = player(["Power", "Speed", "Drinker"])
    ball = game.Ball(None)
    p.hp = 20
    for _ in range(3):
      p.use_skill(2, ball)
    self.assertEqual(p.drinker_bottles, 0)
    self.assertEqual(p.slot_cooldowns[2], 0)
    self.assertEqual(p.shield_amount, 72)
    self.assertEqual(p.alcohol, 75)
    self.assertEqual(p.current_atk, game.BASE_ATK + 7)
    self.assertFalse(p.is_broken)
    p.use_skill(2, ball)
    self.assertEqual(p.shield_amount, 72)
    p.update(7.0, None, ball, move_override=(0, 0))
    self.assertEqual(p.shield_amount, 0)
    self.assertAlmostEqual(p.hp, 20 - 100 / 21)
    self.assertAlmostEqual(p.alcohol, 60.3)
    p.update(1.0, None, ball, move_override=(0, 0))
    self.assertEqual(p.drinker_bottles, 1)

  def test_max_alcohol_break_recovers_and_clears_alcohol_once(self):
    p = player(["Power", "Speed", "Drinker"])
    ball = game.Ball(None)
    p.hp = 50
    p.alcohol = 75
    self.assertFalse(p.is_broken)
    p.use_skill(2, ball)
    self.assertTrue(p.is_broken)
    self.assertEqual(p.stamina, 0)
    p.update(2.9, None, ball, move_override=(0, 0))
    self.assertTrue(p.is_broken)
    self.assertGreater(p.alcohol, 0)
    p.update(0.11, None, ball, move_override=(0, 0))
    self.assertFalse(p.is_broken)
    self.assertEqual(p.alcohol, 0)
    self.assertEqual(p.stamina, game.MAX_STAMINA)
    self.assertAlmostEqual(p.hp, 52)
    p.update(1, None, ball, move_override=(0, 0))
    self.assertAlmostEqual(p.hp, 52)

  def test_normal_break_also_triggers_drinker_recovery(self):
    p = player(["Power", "Speed", "Drinker"])
    p.hp, p.alcohol, p.break_timer, p.stamina = 50, 30, 0.1, 0
    p.update(0.2, None, game.Ball(None), move_override=(0, 0))
    self.assertFalse(p.is_broken)
    self.assertEqual(p.alcohol, 0)
    self.assertEqual(p.hp, 58)

  def test_other_characters_do_not_receive_drinker_break_heal(self):
    p = player(["Drinker", "Speed", "Power"])
    p.hp, p.break_timer, p.stamina = 50, 0.1, 0
    p.update(0.2, None, game.Ball(None), move_override=(0, 0))
    self.assertFalse(p.is_broken)
    self.assertEqual(p.hp, 50)

  def test_alcohol_break_does_not_revive_defeated_player(self):
    p = player(["Power", "Speed", "Drinker"])
    p.hp = 5
    ball = game.Ball(None)
    p.alcohol = 75
    p.use_skill(2, ball)
    p.update(game.BREAK_DURATION, None, ball, move_override=(0, 0))
    self.assertEqual(p.hp, 0)

  def test_alcohol_damage_stops_at_threshold_and_bypasses_shield(self):
    p = player(["Power", "Speed", "Drinker"])
    p.hp = 80
    p.alcohol = 78
    p.add_shield(12, 20)
    p.update(5, None, game.Ball(None), move_override=(0, 0))
    self.assertAlmostEqual(p.hp, 80 - 160 / 21)
    self.assertEqual(p.shield_amount, 12)
    self.assertAlmostEqual(p.alcohol, 67.5)
    self.assertEqual(p.current_atk, game.BASE_ATK + 6)

  def test_subskill_restores_health_and_stamina(self):
    p = player(["Drinker", "Speed", "Power"])
    p.hp, p.stamina = 80, 20
    p.use_skill(0, game.Ball(None))
    self.assertEqual(p.hp, 86)
    self.assertEqual(p.stamina, 30)
    self.assertEqual(p.basic_uses[0], game.BASIC_SKILL_USES - 1)

  def test_wobble_scales_with_alcohol(self):
    p = player(["Power", "Speed", "Drinker"])
    p.drinker_phase = math.pi / 2
    p.alcohol = 0
    self.assertEqual(wobble_drift(p), (0, 0))
    p.alcohol = 100
    dx, dy = wobble_drift(p)
    self.assertAlmostEqual(dx, 0.45)
    self.assertAlmostEqual(dy, 0)

  def test_alcohol_moves_player_without_input(self):
    p = player(["Power", "Speed", "Drinker"])
    p.alcohol = 100
    before_y = p.y
    p.update(0.25, None, game.Ball(None), move_override=(0, 0))
    self.assertGreater(abs(p.y - before_y), 20)

  def test_input_and_drift_are_added(self):
    players = [player(["Power", "Speed", "Drinker"]) for _ in range(3)]
    for p, move in zip(players, ((0, 0), (1, 0), (-1, 0))):
      p.alcohol = 100
      p.update(0.1, None, game.Ball(None), move_override=move)
    idle, right, left = players
    self.assertAlmostEqual(right.x - idle.x, idle.current_speed * 0.1)
    self.assertAlmostEqual(left.x - idle.x, -idle.current_speed * 0.1)
    self.assertAlmostEqual(right.y, idle.y)
    self.assertAlmostEqual(left.y, idle.y)

  def test_online_prediction_matches_idle_drift(self):
    authoritative = player(["Power", "Speed", "Drinker"])
    predicted = player(["Power", "Speed", "Drinker"])
    authoritative.alcohol = predicted.alcohol = 75
    authoritative.update(0.1, None, game.Ball(None), move_override=(0, 0))
    predict_online_player(predicted, (0, 0), 0.1)
    self.assertAlmostEqual(predicted.x, authoritative.x)
    self.assertAlmostEqual(predicted.y, authoritative.y)

  def test_doubles_shield_and_damage_use_shared_team_health(self):
    health, shields = [60.0], []
    p = game.Player(1, 200, 350, (0, 0, 0), {}, [], None,
                    fixed_team=["Power", "Speed", "Drinker"],
                    health=health, shields=shields, side=1)
    teammate = game.Player(3, 200, 400, (0, 0, 0), {}, [], None,
                           fixed_team=["Power", "Speed", "Giant"],
                           health=health, shields=shields, side=1)
    p.doubles = teammate.doubles = True
    p.hp = 60
    p.use_skill(2, game.Ball(None))
    self.assertEqual(teammate.shield_amount, 24)
    p.alcohol = 78
    p.update(2, None, game.Ball(None), move_override=(0, 0))
    self.assertEqual(teammate.hp, 56)
    self.assertEqual(teammate.shield_amount, 24)


if __name__ == "__main__":
  unittest.main()
