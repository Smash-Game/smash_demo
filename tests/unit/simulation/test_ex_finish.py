"""EX damage sub timing, including castle blast kills."""
import unittest

from smash_demo.shared.simulation import Ball
from smash_demo.shared.simulation.cpu_ex.player import ExPlayer
from smash_demo.shared.simulation.cpu_ex.finish import blast_power, damage_score
from smash_demo.shared.simulation.cpu_ex import timing


class ExFinishTests(unittest.TestCase):
  def setUp(self):
    def cpu(pid, x):
      return ExPlayer(pid, x, 350, None, {}, [], None, True,
                      ["Power", "Haste", "Booom"], enemy=None, seed=pid)
    self.p, self.e = cpu(1, 300), cpu(2, 1050)
    self.p.enemy, self.e.enemy = self.e, self.p
    self.b = Ball(None)
    self.b.x, self.b.y, self.b.vx, self.b.vy = 900, 350, 400, 0
    self.b.last_touch_pid = 1
    self.p.sp = 50

  def test_block_and_open_lane(self):
    p, e, b = self.p, self.e, self.b
    p.hp -= 1
    for skill in ("Power", "Grim Reaper", "Haste"):
      e.y = 350
      self.assertFalse(damage_score(p, e, b, skill, 0, True, False))
      e.y = 520
      self.assertTrue(damage_score(p, e, b, skill, 0, True, False))
    b.x = 1040
    self.assertTrue(damage_score(p, e, b, "Grim Reaper", 0, False, False))
    self.assertFalse(damage_score(p, e, b, "Haste", 0, False, False))

  def test_shield_stack_and_lethal_boundaries(self):
    p, e, b = self.p, self.e, self.b
    for hp, expected in ((26, False), (27, True), (36, True), (37, False)):
      e.hp = hp
      self.assertEqual(blast_power(p, e, b, 90, 3), expected)
    e.hp = 30
    self.assertFalse(blast_power(p, e, b, 90, 2))
    self.assertFalse(blast_power(p, e, b, 150, 3))
    e.add_shield(7, 1)
    self.assertFalse(blast_power(p, e, b, 90, 3))

  def test_automatic_contact_blast_mirrored(self):
    for p, e, d in ((self.p, self.e, 1), (self.e, self.p, -1)):
      b = self.b
      e.x, e.hp = 600 + 480 * d, 30
      b.x, b.vx, b.last_touch_pid = 600 + 300 * d, 400 * d, p.pid
      b.booom_owner, b.booom_stacks = p.pid, 3
      self.assertEqual(damage_score(p, e, b, "Power", .2, False, False), 135)

  def test_remote_and_player_contact_blast_kills_without_castle_contact(self):
    p, e, b = self.p, self.e, self.b
    p.booom_stacks = 3
    p.use_skill(2, b)
    p.slot_cooldowns[2] = 10
    e.hp, e.x = 35, 1090
    b.x = 960
    p.requests = []
    timing.decide(p, e, b)
    self.assertIn(0, p.requests)
    self.assertIn(2, p.requests)
    b.x = 1040
    p.observation = b
    p.queue[0] = [(0, None, p.requests, None, None, (p.pid, b.hit_count))]
    p._think(1/60, b)
    self.assertTrue(b.booom_remote_requested)
    b.update(1/60, p, e)
    self.assertEqual(e.hp, 35)
    b.update(.1, p, e)
    self.assertEqual(e.hp, 0)
    self.assertLess(b.x, b.geometry.field_right - b.radius)

  def test_haste_snapshot_and_cancel(self):
    p, e, b = self.p, self.e, self.b
    e.y = 530
    p.observation = b
    p.queue[0] = [(0, None, [1], None, None, None)]
    p._think(1/60, b)
    self.assertEqual(p.haste_mag_timer, 0)
    p.queue[1] = [(1, None, [1, 3], None, None, None)]
    p._think(1/60, b)
    self.assertEqual(b.smash_mag_bonus, 9)
