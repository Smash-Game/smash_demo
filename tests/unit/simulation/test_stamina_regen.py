"""自然回復が最大スタミナに比例することを確認する。"""
import unittest
from types import SimpleNamespace

from smash_demo.shared.simulation import player_stamina


class StaminaRegenTests(unittest.TestCase):
  def test_regeneration_is_eight_percent_of_maximum_per_second(self):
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
