"""Hasteキャラクターの固定スキル効果、斬撃状態進行、接触、発射速度計算。"""
import math

from smash_demo.shared.rules.skills import (
    HASTE_BASIC_DURATION,
    HASTE_BOOST_DISTANCE,
    HASTE_RIFT_DELAY,
    HASTE_SAME_DIRECTION_STRENGTH,
    HASTE_SLASH_CENTER_PEAK,
    HASTE_SLASH_CURVE,
    HASTE_SLASH_END_STRENGTH,
    HASTE_SLASH_GROWTH_TIME,
    HASTE_SLASH_HALF_HEIGHT,
    HASTE_SLASH_INITIAL_SIZE,
    HASTE_SLASH_LIFETIME,
    HASTE_SLASH_MAX_LAUNCH_ANGLE,
    HASTE_SLASH_PERFECT_WINDOW,
    HASTE_SLASH_SPEED,
    HASTE_SLASH_TIP_OFFSET,
    HASTE_SPECIAL_COOLDOWN,
    HASTE_WARP_TRAIL_DURATION,
)


def haste_blocks_smash(player, ball) -> bool:
  """Block the slash owner until the ball contacts a player or castle."""
  if getattr(player, 'haste_smash_sealed', False):
    return True
  slash = getattr(player, 'haste_slash', None)
  if slash is not None and slash[2] > 0:
    return True
  return bool(ball is not None and getattr(ball, 'haste_boost', 0) > 0
              and getattr(ball, 'last_touch_pid', None) == player.pid
              and haste_strength(ball) > 0)


def haste_second_stage_blocked(player, ball) -> bool:
  """Keep the placed rift until the player's own smash has ended."""
  return bool(getattr(player, 'haste_rift', None) is not None
              and getattr(ball, 'smash_owner', None) == player.pid)


def apply_haste_skill(player, special: bool, ball) -> tuple[bool, float | None]:
  """Apply Haste's MAG sub skill or two-stage rift/warp/slash main skill."""
  if not special:
    player.haste_mag_timer = HASTE_BASIC_DURATION
    return True, None
  if player.haste_rift is None:
    player.haste_rift = [player.x, player.y]
    return True, HASTE_RIFT_DELAY
  if haste_second_stage_blocked(player, ball):
    return False, None
  warp_x, warp_y = player.x, player.y
  player.x, player.y = player.haste_rift
  player.haste_rift = None
  player.haste_warp_trail = [
      warp_x, warp_y, player.x, player.y, HASTE_WARP_TRAIL_DURATION
  ]
  player.vx = player.vy = 0.0
  player.dash_timer = 0.0
  player.haste_slash = [player.x, player.y, HASTE_SLASH_LIFETIME, False]
  player.haste_smash_sealed = True
  return True, HASTE_SPECIAL_COOLDOWN


def clear_haste_smash_seals(players) -> None:
  """A ball contact with a player or castle releases active Haste seals."""
  for player in players:
    if getattr(player, 'haste_smash_sealed', False):
      player.haste_smash_sealed = False


def haste_slash_size(remaining: float) -> float:
  progress = max(0.0, min(1.0, (HASTE_SLASH_LIFETIME - remaining) / HASTE_SLASH_GROWTH_TIME))
  return HASTE_SLASH_INITIAL_SIZE + (1.0 - HASTE_SLASH_INITIAL_SIZE) * progress


def haste_slash_effect_factor(remaining: float) -> float:
  decay_duration = HASTE_SLASH_LIFETIME - HASTE_SLASH_PERFECT_WINDOW
  remaining_fraction = max(0.0, min(1.0, remaining / decay_duration))
  return HASTE_SLASH_END_STRENGTH + (1.0 - HASTE_SLASH_END_STRENGTH) * remaining_fraction


def haste_slash_launch_velocity(
    vx: float,
    vy: float,
    ball_y: float,
    slash_y: float,
    direction: int,
    scale: float = 1.0,
) -> tuple[float, float]:
  """接触位置に応じて敵城方向へ発射速度を決める。"""
  speed = math.hypot(vx, vy)
  if speed == 0:
    return vx, vy
  fraction = max(-1.0, min(1.0, (ball_y - slash_y) / (HASTE_SLASH_HALF_HEIGHT * scale)))
  angle = HASTE_SLASH_MAX_LAUNCH_ANGLE * fraction
  return direction * speed * math.cos(angle), speed * math.sin(angle)


def haste_slash_contact(
    ball_x: float,
    ball_y: float,
    ball_radius: float,
    start_x: float,
    end_x: float,
    slash_y: float,
    direction: int,
    scale: float = 1.0,
) -> float:
  """移動する曲面斬撃のヒット強度を返す。ミスは0。"""
  half_height = HASTE_SLASH_HALF_HEIGHT * scale
  offset = abs(ball_y - slash_y)
  if offset > half_height + ball_radius:
    return 0.0
  fraction = min(1.0, offset / half_height)
  curve = direction * scale * (
      HASTE_SLASH_TIP_OFFSET - HASTE_SLASH_CURVE * fraction * fraction
  )
  left, right = sorted((start_x + curve, end_x + curve))
  if left - ball_radius <= ball_x <= right + ball_radius:
    falloff = max(
        0.0, (fraction - HASTE_SLASH_CENTER_PEAK) / (1.0 - HASTE_SLASH_CENTER_PEAK)
    )
    return 1.0 - 0.8 * falloff
  return 0.0


def haste_strength(ball) -> float:
  return ball.haste_boost * max(
      0.0, 1.0 - ball.haste_distance / (HASTE_BOOST_DISTANCE * ball.scale)
  )


def apply_haste_slash(ball, strength, owner_pid) -> None:
  ball.haste_boost = strength
  ball.haste_distance = 0.0
  ball.last_touch_pid = owner_pid


def clear_haste_boost(ball) -> None:
  if ball.haste_boost <= 0:
    return
  ball.haste_boost = 0.0
  ball.haste_distance = 0.0
  speed = math.hypot(ball.vx, ball.vy)
  if speed:
    target = ball.flight_speed * (2.0 if ball.is_smashed else 1.0)
    ball.vx *= target / speed
    ball.vy *= target / speed


def advance_haste_slashes(
    ball,
    players,
    step_dt: float,
    launch_velocity=None,
) -> bool:
  """Hasteの斬撃状態を進め、Ballへの命中があれば発射速度を適用する。"""
  if launch_velocity is None:
    launch_velocity = haste_slash_launch_velocity

  adjust_haste_speed = bool(ball.haste_boost)
  if ball.haste_boost:
    ball.haste_distance += math.hypot(ball.vx, ball.vy) * step_dt
    if ball.haste_distance >= HASTE_BOOST_DISTANCE * ball.scale:
      ball.haste_boost = 0.0
  for player in players:
    if player.haste_slash is None:
      continue
    slash_x, slash_y, remaining = player.haste_slash[:3]
    already_hit = len(player.haste_slash) > 3 and player.haste_slash[3]
    active_dt = min(step_dt, remaining)
    direction = 1 if player.side == 1 else -1
    next_x = slash_x + direction * HASTE_SLASH_SPEED * player.scale * active_dt
    slash_scale = player.scale * haste_slash_size(remaining - active_dt)
    strength = (
        0.0
        if already_hit
        else haste_slash_contact(
            ball.x,
            ball.y,
            ball.radius,
            slash_x,
            next_x,
            slash_y,
            direction,
            slash_scale,
        )
    )
    if strength:
      player.haste_smash_sealed = True
      effect_strength = strength * haste_slash_effect_factor(remaining - active_dt)
      if ball.vx * direction > 0:
        effect_strength *= HASTE_SAME_DIRECTION_STRENGTH
      ball.apply_haste_slash(effect_strength, player.pid)
      ball.vx, ball.vy = launch_velocity(
          ball.vx, ball.vy, ball.y, slash_y, direction, slash_scale
      )
      ball.spin_elapsed = 0.0
      ball.spin_distance = 0.0
      adjust_haste_speed = True
      already_hit = True
    remaining -= active_dt
    player.haste_slash = (
        [next_x, slash_y, remaining, already_hit] if remaining > 0 else None
    )
  return adjust_haste_speed

