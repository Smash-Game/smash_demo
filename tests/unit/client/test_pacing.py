import unittest
from smash_demo.client.app.pacing import LocalClock, Spikes, Presenter


class PacingTest(unittest.TestCase):
  def test_jitter_and_stall(self):
    clock = LocalClock(60)
    self.assertEqual([clock.ticks(dt) for dt in [.016, .017] * 10], [1] * 20)
    self.assertEqual(clock.ticks(.2), 2)
    self.assertEqual(clock.ticks(clock.step), 1)
    clock.reset()
    self.assertEqual(sum(clock.ticks(.01) for _ in range(100)), 60)

  def test_spikes(self):
    log = Spikes()
    log.record(1, 0, 0, 0, 0, 0, 0, .01, .017)
    self.assertFalse(log.rows)
    log.record(2, 0, 0, .001, .022, .023, .024, .026, .03)
    self.assertEqual(log.rows[0][1:5], [30, 0, 1, 21])

  def test_resize(self):
    import pygame as pg
    presenter = Presenter()
    src = pg.Surface((12, 7))
    src.fill('red')
    for size in [(12, 7), (23, 20), (23, 20), (10, 10), (12, 7)]:
      output = pg.Surface(size)
      output.fill('blue')
      presenter.draw(pg, src, output)
      self.assertEqual(output.get_at(output.get_rect().center), pg.Color('red'))
      if size != (12, 7):
        self.assertEqual(output.get_at((0, 0)), pg.Color('black'))

  def test_countdown_waits_for_warmup_and_time(self):
    from smash_demo.client.app.pacing import Countdown
    count = Countdown(range(3))
    self.assertTrue(count.advance(3))
    self.assertTrue(count.advance(0))
    self.assertTrue(count.advance(0))
    self.assertFalse(count.advance(0))
    count = Countdown([])
    self.assertTrue(count.advance(2.99))
    self.assertFalse(count.advance(0.02))

  def test_rendering_rates_and_warp(self):
    from smash_demo.client.app.pacing import blend, render_limit
    for hz in (60, 90, 120, 144, 165, 240):
      clock = LocalClock(60)
      self.assertEqual(sum(clock.ticks(1/hz) for _ in range(hz*10)), 600)
    self.assertEqual(render_limit('bad'), 60)
    self.assertEqual(render_limit('300'), 240)
    self.assertEqual(blend([(0,0), (1,2)], [(10,0), (201,2)], .5),
                     [(5,0), (201,2)])
