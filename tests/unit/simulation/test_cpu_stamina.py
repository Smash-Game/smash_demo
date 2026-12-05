"""CPU stamina conservation must not interfere with incoming defense."""
import unittest

import game_logic as game


class CpuStaminaTests(unittest.TestCase):
  def setUp(self):
    self.cpu = game.Player(2, 1000, 350, (0, 0, 0), {}, [], None, is_cpu=True)
    self.ball = game.Ball(None)
    self.ball.x, self.ball.y, self.ball.vx = 910, 350, -290

  def test_higher_level_keeps_more_distance_when_stamina_is_low(self):
    self.cpu.stamina = 24
    self.cpu.cpu_level = 3
    self.assertEqual(self.cpu._cpu_conserve_stamina(self.ball, -1, 0), (-1, 0))
    self.cpu.cpu_level = 4
    dx, dy = self.cpu._cpu_conserve_stamina(self.ball, -1, 0)
    self.assertEqual(dx, 0)
    self.assertEqual(dy, 0)
    self.ball.x = 930
    self.cpu.cpu_level = 3
    self.assertEqual(self.cpu._cpu_conserve_stamina(self.ball, -1, 0)[0], 0)

  def test_healthy_low_level_and_incoming_ball_keep_normal_movement(self):
    self.ball.x = 930
    self.cpu.cpu_level = 4
    self.cpu.stamina = 25
    self.assertEqual(self.cpu._cpu_conserve_stamina(self.ball, -1, 0), (-1, 0))
    self.cpu.stamina = 24
    self.cpu.cpu_level = 2
    self.assertEqual(self.cpu._cpu_conserve_stamina(self.ball, -1, 0), (-1, 0))
    self.cpu.cpu_level = 4
    self.ball.vx = 290
    self.assertEqual(self.cpu._cpu_conserve_stamina(self.ball, -1, 0), (-1, 0))

  def test_left_side_does_not_chase_outgoing_ball(self):
    self.cpu.side = 1
    self.cpu.x = 200
    self.cpu.cpu_level = 4
    self.cpu.stamina = 24
    self.ball.x, self.ball.vx = 270, 290
    self.assertEqual(self.cpu._cpu_conserve_stamina(self.ball, 1, 0)[0], 0)

  def test_contact_retreat_is_gentle_and_sideways_motion_is_kept(self):
    self.cpu.cpu_level = 4
    self.cpu.stamina = 24
    self.ball.x = 950
    dx, dy = self.cpu._cpu_conserve_stamina(self.ball, -1, 1)
    self.assertAlmostEqual(dx, 0.35)
    self.assertAlmostEqual(dy, 2 ** -0.5)

  def test_at_safe_distance_cpu_does_not_alternate_directions(self):
    self.cpu.cpu_level = 4
    self.cpu.stamina = 24
    for ball_x in (897, 898, 899, 900, 901, 902, 903):
      self.ball.x = ball_x
      dx, _ = self.cpu._cpu_conserve_stamina(self.ball, -1, 0)
      self.assertLessEqual(dx, 0)


if __name__ == "__main__":
  unittest.main()
