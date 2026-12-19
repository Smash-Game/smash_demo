"""シングルスCPUの左右対称な守備を確認する。"""
import unittest

from smash_demo.shared.simulation import Ball, Player


class CpuSideTests(unittest.TestCase):
  def test_mirrored_singles_defense(self):
    left = Player(1, 200, 350, None, {}, [], None, is_cpu=True)
    right = Player(2, 1000, 350, None, {}, [], None, is_cpu=True)
    ball = Ball(None)
    for level in range(1, 5):
      left.cpu_level = right.cpu_level = level
      for x, vx in ((400, -300), (400, 300), (800, 300), (1010, 300)):
        with self.subTest(level=level, x=x, vx=vx):
          ball.x, ball.y, ball.vx = x, 380, vx
          dx, dy = right._cpu_get_move(ball)
          ball.x, ball.vx = 1200 - x, -vx
          self.assertEqual(left._cpu_get_move(ball), (-dx, dy))
          self.assertEqual((ball.x, ball.vx, left.x), (1200 - x, -vx, 200))
          if x == 400:
            self.assertGreater(dx, 0)
            self.assertEqual(dy, 30 if vx > 0 else 12)
