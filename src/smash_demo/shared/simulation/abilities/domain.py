"""Experimental Domain character; its balance and effects live in this module."""
import math
from smash_demo.shared.rules.player import MAX_SMASH_STOCK, MAX_SP, SP_READY_FLASH_DURATION, STAMINA_REGEN_DELAY

DOMAIN_DURATION = 6.0
DOMAIN_EXPAND_SECONDS = 1.0
DOMAIN_SP_PER_SECOND = 5.0
DOMAIN_STAMINA_PER_SECOND = 1.5
DOMAIN_SMASH_MULTIPLIER = 2.3
DOMAIN_SLOW_DURATION = 2.0
DOMAIN_SLOW_FACTOR = 0.65
DOMAIN_CASTLE_DOT_DURATION = 3.0
DOMAIN_CASTLE_DOT_PER_SECOND = 2.0
DOMAIN_SUB_SHIELD = 12.0
DOMAIN_SUB_SHIELD_DURATION = 3.0


def apply_domain_skill(player, special, ball):
  if special:
    player.domain_timer = DOMAIN_DURATION
  else:
    player.add_shield(DOMAIN_SUB_SHIELD, DOMAIN_SUB_SHIELD_DURATION)
  return True, None


def domain_radius(player):
  """Grow the aura in a circle until it covers the farthest domain corner."""
  geom = player.geometry
  progress = min(1.0, max(0.0, (DOMAIN_DURATION - player.domain_timer) / DOMAIN_EXPAND_SECONDS))
  target_left = geom.field_left if player.side == 1 else geom.left_move_limit
  target_right = geom.right_move_limit if player.side == 1 else geom.field_right
  max_radius = max(
      math.hypot(x - player.x, y - player.y)
      for x in (target_left, target_right)
      for y in (geom.field_top, geom.field_bottom)
  )
  return player.radius + (max_radius - player.radius) * progress


def domain_bounds(player):
  """Return the bounding rectangle of the circle clipped to the allowed area."""
  geom = player.geometry
  radius = domain_radius(player)
  target_left = geom.field_left if player.side == 1 else geom.left_move_limit
  target_right = geom.right_move_limit if player.side == 1 else geom.field_right
  return (
      max(target_left, player.x - radius),
      min(target_right, player.x + radius),
      max(geom.field_top, player.y - radius),
      min(geom.field_bottom, player.y + radius),
  )


def in_domain(player, ball):
  if player.domain_timer <= 0 or player.is_broken:
    return False
  left, right, top, bottom = domain_bounds(player)
  return (left <= ball.x <= right and top <= ball.y <= bottom
          and math.hypot(ball.x - player.x, ball.y - player.y) <= domain_radius(player) + 1e-9)


def advance_domain_presence(ball, players, dt):
  for player in players:
    if player.is_broken:
      player.domain_timer = 0.0
      continue
    if not in_domain(player, ball):
      continue
    old_sp = player.sp
    player.sp = min(MAX_SP * MAX_SMASH_STOCK, player.sp + DOMAIN_SP_PER_SECOND * dt)
    if int(old_sp // MAX_SP) < int(player.sp // MAX_SP):
      player.sp_flash_timer = SP_READY_FLASH_DURATION
    player.stamina_regen_delay = max(player.stamina_regen_delay, STAMINA_REGEN_DELAY)
    player.consume_stamina(DOMAIN_STAMINA_PER_SECOND * dt)


def advance_domain_timers(player, dt):
  player.domain_timer = 0.0 if player.is_broken else max(0.0, player.domain_timer - dt)
  player.domain_slow_timer = max(0.0, player.domain_slow_timer - dt)
  active_dt = min(dt, player.domain_dot_timer)
  if active_dt > 0:
    player.domain_dot_accumulator += active_dt
    while player.domain_dot_accumulator >= 1.0 - 1e-9:
      player.domain_dot_accumulator = max(0.0, player.domain_dot_accumulator - 1.0)
      damage = player.absorb_damage(DOMAIN_CASTLE_DOT_PER_SECOND)
      player.hp = max(0.0, player.hp - damage)
    player.domain_dot_timer = max(0.0, player.domain_dot_timer - dt)
    if player.domain_dot_timer == 0:
      player.domain_dot_accumulator = 0.0
