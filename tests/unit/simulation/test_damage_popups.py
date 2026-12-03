"""Checks for damage popups, shield handling and online snapshots."""
import json
import unittest

import main
from smash_demo.server import snapshot as server_snapshot


def player(pid):
  return main.Player(pid, 200 if pid == 1 else 1000, 300,
                     main.BLUE if pid == 1 else main.RED, {}, [], None)


class DamagePopupTests(unittest.TestCase):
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
