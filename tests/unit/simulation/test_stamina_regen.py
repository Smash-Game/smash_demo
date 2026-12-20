"""自然回復が最大スタミナに比例することを確認する。"""
import unittest
from types import SimpleNamespace

from smash_demo.shared.simulation import player_stamina


class StaminaRegenTests(unittest.TestCase):
  def test_delay_scales_continuously_from_level_one_to_eight(self):
    for progress, expected in ((0, 1), (100, 1), (450, 0.85), (800, 0.7), (1200, 0.7)):
      self.assertAlmostEqual(player_stamina.regen_delay(progress), expected)
      ball = SimpleNamespace(progress=progress)
      player = SimpleNamespace(match_ball=ball, stamina=1, doubles=False, giant_timer=0)
      player_stamina.consume_stamina(player, 1)
      self.assertAlmostEqual(player.break_timer, 3 * expected)

  def test_progress_curve(self):
    rate = player_stamina.regen_ratio
    self.assertEqual(rate(0), 0.08)
    self.assertAlmostEqual(rate(100), 0.08566937)
    self.assertAlmostEqual(rate(300), 0.09264241)
    self.assertLess(rate(99.99), rate(100))
    self.assertLess(rate(100), rate(100.01))
    self.assertLessEqual(rate(1e6), 0.10)

  def test_player_update_uses_ball_progress_after_delay(self):
    from smash_demo.shared.simulation import Ball, Player
    ball = Ball(None)
    ball.elapsed = 500
    player = Player(1, 200, 350, None, {}, [], None)
    player.stamina = 1
    player.stamina_regen_delay = 0.25
    player.update(1, None, ball, move_override=(0, 0))
    expected = player.max_stamina * player_stamina.regen_ratio(ball.progress) * 0.75
    self.assertAlmostEqual(player.stamina, 1 + expected)
    self.assertEqual(player.sp, 0)

  def test_initial_regeneration_is_eight_percent_of_maximum_per_second(self):
    for maximum in (50.0, 100.0):
      with self.subTest(maximum=maximum):
        player = SimpleNamespace(stamina=0.0, max_stamina=maximum, stamina_regen_delay=0.0,
                                 giant_timer=0.0, is_broken=False)
        player_stamina.advance_stamina(player, 1.0, 0.0)
        self.assertAlmostEqual(player.stamina, maximum * 0.08)

  def test_delay_and_maximum_still_apply(self):
    player = SimpleNamespace(stamina=49.0, max_stamina=50.0, stamina_regen_delay=0.5,
                             giant_timer=0.0, is_broken=False)
    player_stamina.advance_stamina(player, 0.25, 0.0)
    self.assertEqual(player.stamina, 49.0)
    player_stamina.advance_stamina(player, 1.0, 0.0)
    self.assertEqual(player.stamina, player.max_stamina)


if __name__ == '__main__':
  unittest.main()
