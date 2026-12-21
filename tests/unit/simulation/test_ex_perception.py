import unittest

from smash_demo.shared.rules.ball import SPIN_DELAY_DISTANCE
from smash_demo.shared.simulation import Ball
from smash_demo.shared.simulation.cpu_ex.counter import estimate
from smash_demo.shared.simulation.cpu_ex.player import ExPlayer
from smash_demo.shared.simulation.cpu_ex.rally import attack_return
from smash_demo.shared.simulation.cpu_ex.timing import smash_lane


class ExPerceptionTests(unittest.TestCase):
  def setUp(self):
    def cpu(pid, x):
      return ExPlayer(pid, x, 350, None, {}, [], None, True,
                      ["Giant", "Speed", "Power"], enemy=None, seed=pid)
    self.p, self.e = cpu(1, 300), cpu(2, 900)
    self.p.enemy, self.e.enemy = self.e, self.p
    self.b = Ball(None)
    self.b.x, self.b.y, self.b.vx, self.b.vy = 600, 350, 500, 0

  def test_delayed_spin_and_smash_do_not_change_ball(self):
    b = self.b
    b.curve_rate = 1
    b.spin_distance = SPIN_DELAY_DISTANCE + 20
    b.activate_smash(self.e.pid)
    for _ in range(4):
      view = self.p.perception.observe(b, self.e)
      self.assertFalse(view.is_smashed)
      self.assertEqual(view.curve_rate, 0)
      self.assertLess(view.vx, 530)
    view = self.p.perception.observe(b, self.e)
    self.assertTrue(view.is_smashed)
    self.assertEqual(view.curve_rate, 0)  # Stationary coordinates reveal no spin.
    self.assertEqual((b.vx, b.vy, b.curve_rate), (1000, 0, 1))

  def test_hidden_physics_are_never_read(self):
    class VisibleOnly:
      def __getattr__(inner, key):
        if key in ("vx", "vy", "normal_speed", "curve_rate", "spin_distance", "spin_elapsed"):
          raise AssertionError(key)
        return getattr(self.b, key)
    ball = VisibleOnly()
    for _ in range(20):
      self.b.x -= 6
      self.p._cpu_update_skills(1/60, ball)
    self.assertAlmostEqual(self.p.observation.vx, -360)
    self.assertEqual(self.p.observation.curve_rate, 0)

  def test_arc_and_rebound(self):
    for k, y in enumerate((179, 171, 165, 161, 159)):
      self.b.x, self.b.y = 500 + 20*k, y
      view = self.p.perception.observe(self.b, self.e, 0.05)
    self.assertGreater(view.curve_rate, 0)
    self.b.x, self.b.y = 600, 162
    view = self.p.perception.observe(self.b, self.e, 0.05)
    self.assertEqual(view.curve_rate, 0)
    self.assertGreater(view.vy, 0)

  def test_velocity_is_frame_rate_independent(self):
    from smash_demo.shared.simulation.cpu_ex.perception import Perception
    for fps in (30, 60, 144):
      tracker = Perception()
      for i in range(fps):
        self.b.x = 200 + 300*i/fps
        view = tracker.observe(self.b, self.e, 1/fps)
      self.assertAlmostEqual(view.vx, 300, delta=12)

  def test_reversal(self):
    delay = self.p.perception.movement_delay
    self.assertEqual([delay(i, dy) for i, dy in enumerate([60, -60, -50, -45, -40])],
                     [0, 3, 2, 1, 0])

  def test_lane_and_break_exception(self):
    self.assertFalse(smash_lane(self.p, self.e, self.b))
    self.e.stamina = 4
    self.assertTrue(smash_lane(self.p, self.e, self.b))
    self.e.break_timer = 3
    self.assertFalse(smash_lane(self.p, self.e, self.b))
    self.assertIsNotNone(estimate(self.e, self.p, self.b, 0.15))
    self.e.y = 190
    self.assertTrue(smash_lane(self.p, self.e, self.b))

  def test_no_smash_into_healthy_defender(self):
    self.p.sp = 100
    for _ in range(20):
      self.p.update(1/60, None, self.b)
    self.assertEqual(self.p.sp, 100)
    self.assertFalse(self.b.is_smashed)

  def test_broken_core_avoidance_on_both_sides(self):
    for p, e, d in ((self.p, self.e, 1), (self.e, self.p, -1)):
      p.break_timer, e.break_timer = 0, 3
      self.b.vx = -d * 400
      dx, dy = attack_return(p, e, self.b, d * 100, 0)
      self.assertNotEqual(dy, 0)
      self.assertGreater(dx * d, 0)

  def test_trajectory_shared_within_observation_but_not_modified_smash(self):
    from copy import copy
    from unittest.mock import patch
    from smash_demo.shared.simulation.cpu_ex import strategy
    view = self.p.perception.observe(self.b,self.e,.05)
    view.vx = 400
    with patch.object(strategy,"_trace_path",wraps=strategy._trace_path) as trace:
      first = list(strategy.path(view))
      self.assertEqual(first,list(strategy.path(view)))
      self.assertEqual(trace.call_count,1)
      shot = copy(view)
      shot.vx *= 2
      shot.smash_owner = self.p.pid
      self.assertNotEqual(first,list(strategy.path(shot)))
      self.assertEqual(trace.call_count,2)
      self.assertEqual(first,list(strategy.path(view)))
      self.assertEqual(trace.call_count,2)

  def test_return_search_reuses_valid_aim_but_reacts_to_wall_or_new_flight(self):
    from unittest.mock import patch
    from smash_demo.shared.simulation.cpu_ex import rally
    p,e,b = self.p,self.e,self.b
    b.vx = -400
    p.frame = 0
    def fake_search(p,e,b,dx,dy):
      p.return_goal = (p.x+dx,p.y+dy)
      return dx,dy
    with patch.object(rally,"attack_return",side_effect=fake_search) as search, \
         patch.object(rally,"_valid_return_goal",return_value=True):
      self.assertEqual(rally.committed_return(p,e,b,30,0),(30,0))
      p.frame = 1
      self.assertEqual(rally.committed_return(p,e,b,31,0),(30,0))
      self.assertEqual(search.call_count,1)
      b.vy = 120 # A sharp change in observed trajectory invalidates the hold.
      self.assertEqual(rally.committed_return(p,e,b,31,0),(31,0))
      self.assertEqual(search.call_count,2)
      b.hit_count += 1
      self.assertEqual(rally.committed_return(p,e,b,32,0),(32,0))
      self.assertEqual(search.call_count,3)
      p.frame = 4
      rally.committed_return(p,e,b,33,0)
      self.assertEqual(search.call_count,4)

  def test_ordinary_micro_turns_do_not_oscillate_but_urgent_turn_is_immediate(self):
    p,b = self.p,self.b
    self.assertEqual(p._steady_goal(b,10,0),(310,350))
    self.assertEqual(p._steady_goal(b,-10,0),(310,350))
    self.assertEqual(p._steady_goal(b,11,0),(310,350))
    self.assertEqual(p._steady_goal(b,-15,0),(310,350))
    self.assertEqual(p._steady_goal(b,-16,0),(284,350))
    self.assertEqual(p._steady_goal(b,60,0,urgent=True),(360,350))
    b.hit_count += 1
    self.assertEqual(p._steady_goal(b,-60,0),(240,350))

  def test_small_arrival_deadband_never_slows_long_move_or_recovery(self):
    p,b = self.p,self.b
    p.target = (p.x+2,p.y)
    self.assertEqual(p._cpu_get_move(b),(0,0))
    p.target = (p.x+100,p.y)
    self.assertEqual(p._cpu_get_move(b),(100,0))
    p.target = (p.x-2,p.y)
    p.recovery_route = (1,0)
    self.assertEqual(p._cpu_get_move(b),(-2,0))
