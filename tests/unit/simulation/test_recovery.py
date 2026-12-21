import unittest
from smash_demo.shared.simulation import Ball
from smash_demo.shared.simulation.cpu_ex.player import ExPlayer
from smash_demo.shared.simulation.cpu_ex.recovery import recover


class RecoveryTests(unittest.TestCase):
  def test_mirrored_detour_and_clearance(self):
    for pid, d in ((1, 1), (2, -1)):
      p = ExPlayer(pid, 600-350*d, 350, None, {}, [], None, True,
                   ['Power','Speed','Giant'], enemy=None, seed=1)
      p.motor = 9
      b = Ball(None)
      b.x, b.y, b.vx, b.vy = p.x-30*d, 350, -500*d, 0
      dx, dy = recover(p,b)
      self.assertLessEqual(dx*d, 0)
      self.assertGreater(abs(dy), 0)
      b.vx *= -1
      self.assertLessEqual(recover(p,b)[0]*d, 0)
      b.vx = -60*d
      p.y = 450
      dx, dy = recover(p,b)
      self.assertLess(dx*d,0)
      self.assertEqual(dy,0)
      b.x = p.x+180*d
      self.assertIsNone(recover(p,b))

  def test_keep_side_across_rebound_until_fully_clear(self):
    for pid, d in ((1, 1), (2, -1)):
      p = ExPlayer(pid, 600-350*d, 350, None, {}, [], None, True,
                   ['Power','Speed','Giant'], enemy=None, seed=1)
      b = Ball(None)
      b.x, b.y, b.vx, b.vy = p.x-40*d, 349, -400*d, 0
      for y in (349, 351, 348, 352):
        b.y = y
        self.assertGreater(recover(p,b)[1], 0)
      p.y = 430
      b.vx = 400*d
      b.x = p.x + 10*d
      self.assertLess(recover(p,b)[0]*d, 0)
      b.x = p.x + (p.radius+b.radius)*d
      self.assertIsNone(recover(p,b))
      self.assertIsNone(p.recovery_route)

  def test_diagonal_approach_uses_free_side(self):
    for vy in (100, -100):
      p = ExPlayer(1, 250, 350, None, {}, [], None, True,
                   ['Power','Speed','Giant'], enemy=None, seed=1)
      b = Ball(None)
      b.x, b.y, b.vx, b.vy = 220, 350, -90, vy
      dx, dy = recover(p,b)
      self.assertLess(dx, 0)
      self.assertLess(dy*vy, 0)

  def test_observed_curve_and_rebounds(self):
    from smash_demo.shared.simulation.cpu_ex.strategy import path
    from smash_demo.shared.rules.ball import SPIN_DELAY_DISTANCE, SPIN_RAMP_DISTANCE
    b = Ball(None)
    b.x, b.y, b.vx, b.vy = 250, 350, -300, 0
    b.spin_distance = SPIN_DELAY_DISTANCE + SPIN_RAMP_DISTANCE
    b.curve_rate = .8
    self.assertLess(next(path(b, rebound=True))[2], b.y)
    b.curve_rate = 0
    b.x, b.y, b.vy = 94, 144, -200
    self.assertFalse(list(path(b)))
    pts = list(path(b, rebound=True))
    self.assertGreater(pts[1][1], pts[0][1])
    self.assertGreater(pts[1][2], pts[0][2])


class RecoveryBlinkTests(unittest.TestCase):
  def setup_ball(self, pid=1, dy=0):
    d = 1 if pid == 1 else -1
    p = ExPlayer(pid, 600-300*d, 350, None, {}, [], None, True,
                 ['Power','Speed','Giant'], enemy=None, seed=1)
    e = ExPlayer(3-pid, 600+300*d, 350, None, {}, [], None, True,
                 ['Power','Giant','Rainbless'], enemy=p, seed=2)
    p.enemy = e
    b = Ball(None)
    b.x, b.y, b.vx, b.vy = p.x-100*d, p.y+dy, -450*d, 0
    p.observation = b
    return p, e, b, d

  def test_delayed_save_becomes_fixed_side_detour_without_smash_stock(self):
    for pid in (1, 2):
      for dy in (-10, 10):
        with self.subTest(pid=pid, dy=dy):
          p, e, b, d = self.setup_ball(pid, dy)
          recover(p,b)
          side = p.recovery_route[0]
          # This stale aim points towards the enemy and the wrong lateral side.
          p.queue[0] = [(0, None, [1], (d, -side), "save", None)]
          p._think(1/60,b)
          self.assertGreater(p.dash_timer, 0)
          self.assertEqual(p.sp, 0)
          self.assertLess(p.dash_direction[0]*d, 0)
          self.assertGreater(p.dash_direction[1]*side, 0)
          self.assertEqual(p.recovery_route[0], side)
          self.assertGreater(recover(p,b)[1]*side, 0)
          self.assertEqual(p.recovery_route[0], side)
          b.x = p.x + (p.radius+b.radius+1)*d
          self.assertIsNone(recover(p,b))
          self.assertIsNone(p.recovery_route)

  def test_new_recovery_intent_is_queued_with_skill_delay(self):
    p, e, b, d = self.setup_ball()
    p._think(1/60,b)
    self.assertEqual(p.dash_timer, 0)
    self.assertTrue(any(1 in req and action == "recover"
                        for _, _, req, _, action, _ in p.queue[p.choice]))

  def test_stale_detour_is_cancelled_after_recovery(self):
    p, e, b, d = self.setup_ball()
    recover(p,b)
    p.queue[0] = [(0,None,[1],(-1,1),"recover",None)]
    b.x = p.x + (p.radius+b.radius+1)*d
    p._think(1/60,b)
    self.assertEqual(p.dash_timer, 0)
    self.assertEqual(p.slot_cooldowns[1], 0)

  def test_no_blink_when_overlapping_or_without_enough_stamina(self):
    from smash_demo.shared.simulation.cpu_ex.recovery import blink_direction
    p, e, b, d = self.setup_ball()
    recover(p,b)
    self.assertIsNotNone(blink_direction(p,e,b))
    b.x = p.x - 20*d
    self.assertIsNone(blink_direction(p,e,b))
    b.x = p.x - 100*d
    p.stamina = p.stamina_cost(10)
    self.assertIsNone(blink_direction(p,e,b))

  def test_no_blink_when_normal_recovery_finishes_in_time(self):
    from smash_demo.shared.simulation.cpu_ex.recovery import blink_direction
    p, e, b, d = self.setup_ball(dy=100)
    recover(p,b)
    b.x, b.vx = p.x-20*d, 400*d
    self.assertIsNotNone(p.recovery_route)
    self.assertIsNone(blink_direction(p,e,b))

  def test_detour_blink_shortens_physical_recovery(self):
    from smash_demo.shared.rules.ball import BALL_SPEED_PER_SECOND
    for pid in (1, 2):
      times = []
      for ready in (False, True):
        p, e, b, d = self.setup_ball(pid)
        p.slot_cooldowns[2] = 100
        p.basic_uses[0] = 0
        if not ready:
          p.slot_cooldowns[:2] = [8, 8]
        b.elapsed = (450-b.normal_speed)/BALL_SPEED_PER_SECOND
        b.x -= b.vx*.05
        p.perception.observe(b,e,.05)
        b.x += b.vx*.05
        p.perception.observe(b,e,.05)
        p.queue[0] = [(0, None, [1], (-d,0), "save", None)]
        for tick in range(90):
          p.update(1/60,None,b)
          b.update(1/60,p if pid==1 else e,e if pid==1 else p)
          if (b.x-p.x)*d >= p.radius+b.radius:
            times.append(tick+1)
            break
      self.assertEqual(len(times),2)
      self.assertLess(times[1], times[0])


class WallAwareRecoveryTests(unittest.TestCase):
  def scenario(self, pid, ball_y, player_y, gap, vx=-650):
    d = 1 if pid == 1 else -1
    p = ExPlayer(pid,600-300*d,player_y,None,{},[],None,True,
                 ['Power','Speed','Giant'],enemy=None,seed=1)
    e = ExPlayer(3-pid,600+300*d,350,None,{},[],None,True,
                 ['Power','Giant','Rainbless'],enemy=p,seed=2)
    p.enemy = e
    b = Ball(None)
    b.x,b.y,b.vx,b.vy = p.x+gap*d,ball_y,vx*d,0
    p.observation = b
    return p,e,b,d

  def test_wall_corridor_never_chosen_when_other_side_fits(self):
    for pid in (1,2):
      for y,py,open_side in ((145,136,1),(180,145,1),(555,564,-1),(520,555,-1)):
        p,e,b,d = self.scenario(pid,y,py,-60)
        dx,dy = recover(p,b)
        self.assertEqual(p.recovery_route[0],open_side)
        self.assertLess(dx*d,0)
        self.assertGreater(dy*open_side,0)

  def test_fixed_side_is_released_only_if_wall_blocks_it(self):
    from smash_demo.shared.simulation.cpu_ex.recovery import blink_direction
    p,e,b,d = self.scenario(1,145,136,-100,-450)
    p.recovery_route = (-1,4)
    self.assertIsNone(blink_direction(p,e,b))
    dx,dy = recover(p,b)
    self.assertEqual(p.recovery_route[0],1)
    self.assertGreater(dy,0)
    # Tiny ball-coordinate jitter cannot send the player back to the wall.
    for y in (147,144,146,143):
      b.y = y
      recover(p,b)
      self.assertEqual(p.recovery_route[0],1)

  def test_predicted_miss_retreats_before_crossing_player_x(self):
    for pid in (1,2):
      p,e,b,d = self.scenario(pid,510,350,150)
      # A stale save intent or an attack cannot suppress proactive retreat.
      p.action = "save"
      for _ in range(2):
        dx,dy = recover(p,b)
        self.assertLess(dx*d,0)
        self.assertTrue(p.recovery_early)
        self.assertGreater((b.x-p.x)*d,p.radius+b.radius)
        b.x += b.vx/60
      b.x = p.x-60*d
      recover(p,b)
      self.assertFalse(p.recovery_early)

  def test_reachable_front_return_does_not_trigger_detour(self):
    for pid in (1,2):
      p,e,b,d = self.scenario(pid,350,350,150)
      self.assertIsNone(recover(p,b))
      self.assertIsNone(p.recovery_route)

  def test_behind_ball_heading_outward_is_not_ignored(self):
    for pid in (1,2):
      p,e,b,d = self.scenario(pid,350,350,-40,200)
      # Ball already travelling forward from behind the player.
      p.x += 100*d
      b.x = p.x-40*d
      dx,dy = recover(p,b)
      self.assertLessEqual(dx*d,0)
      self.assertGreater(abs(dx)+abs(dy),0)

  def test_recovery_cancels_stale_attack_burst(self):
    p,e,b,d = self.scenario(1,510,350,150)
    p.burst_until = 100
    p.burst_target = (p.x+100,p.y)
    p._think(1/60,b)
    self.assertIsNotNone(p.recovery_route)
    self.assertLess(p.burst_until,p.frame)

  def test_front_miss_retreats_to_deeper_return_instead_of_wall(self):
    from smash_demo.shared.rules.ball import BALL_SPEED_PER_SECOND
    for pid in (1,2):
      p,e,b,d = self.scenario(pid,145,285,80,-450)
      dx,dy = recover(p,b)
      self.assertLess(dx*d,0)
      self.assertLess(dy,0)  # Move toward the actual return Y, not away.
      p.recovery_route = None
      p.recovery_early = False
      p.slot_cooldowns[1:3] = [100,100]
      p.basic_uses[0] = 0
      b.elapsed = (450-b.normal_speed)/BALL_SPEED_PER_SECOND
      b.x -= b.vx*.05
      p.perception.observe(b,e,.05)
      b.x += b.vx*.05
      p.perception.observe(b,e,.05)
      hp = p.hp
      for tick in range(60):
        p.update(1/60,None,b)
        b.update(1/60,p if pid==1 else e,e if pid==1 else p)
        if b.last_touch_pid == p.pid and b.vx*d > 0:
          break
      self.assertEqual(b.last_touch_pid,p.pid)
      self.assertEqual(p.hp,hp)
