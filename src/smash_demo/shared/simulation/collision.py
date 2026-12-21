"""BallとPlayerの接触判定・衝突応答。"""
import math
from smash_demo.shared.simulation.player_stamina import regen_delay
from smash_demo.shared.simulation.abilities.haste import clear_haste_smash_seals

from smash_demo.shared.rules.ball import (
    AURA_CONTACT_DELAY,
    BALL_DEEP_HIT_BONUS,
    CURVE_FROM_RUBBING,
    GIANT_OUTWARD_IMPULSE,
    MIN_SPIN_RATE,
    SPIN_GROWTH_START_LEVEL,
    SPIN_GROWTH_LEVEL_INTERVAL,
    SPIN_GROWTH_INITIAL_BONUS,
    SPIN_GROWTH_PER_STEP,
    SPIN_STAMINA_COST_PER_RATE,
)
from smash_demo.shared.rules.modes import (
    DOUBLES_STAMINA_MULTIPLIER,
)
from smash_demo.shared.rules.player import (
    AURA_STAMINA_COST_PER_SEC,
    SMASH_EXTRA_STAMINA_COST,
)
from smash_demo.shared.rules.skills import (
    BOOOM_BASIC_REGEN_DELAY_MULTIPLIER,
    POWER_EXTRA_STAMINA_DMG,
)


def collide_player(ball, player, players, step, dt, step_dt) -> None:
  """Resolve one Ball/Player contact during a Ball physics substep."""
  opponents = [other for other in players if other.side != player.side]
  remaining = dt - (step + 1) * step_dt
  px, py = player.x - player.vx * remaining, player.y - player.vy * remaining
  dx, dy = ball.x - px, ball.y - py
  dist = math.hypot(dx, dy)
  if dist >= ball.radius + player.radius:
    if ball.in_aura[player.pid]:
      ball.rub_speed.release(player.pid)
      spin = ball.rubbing[player.pid]
      ball.curve_rate = spin if abs(spin) >= MIN_SPIN_RATE else 0.0
      if ball.curve_rate and not player.is_broken:
        player.consume_stamina(
            abs(spin) * SPIN_STAMINA_COST_PER_RATE, ball_contact=True
        )
      ball.spin_elapsed = 0.0
      ball.spin_distance = 0.0
      ball.in_aura[player.pid] = False
      ball.rubbing[player.pid] = 0.0
    ball.aura_timers[player.pid] = 0.0
    ball.aura_locked[player.pid] = False
    return

  player.stamina_regen_delay = (
      regen_delay(ball.progress)
      * (DOUBLES_STAMINA_MULTIPLIER if player.doubles else 1.0)
      * (
          BOOOM_BASIC_REGEN_DELAY_MULTIPLIER
          if player.booom_debuff_timer > 0
          else 1.0
      )
  )
  clear_haste_smash_seals(players)
  ball.clear_haste_boost()
  if not ball.in_aura[player.pid]:
    ball.in_aura[player.pid] = True
    ball.rubbing[player.pid] = 0.0
    ball.curve_rate = 0.0
    ball.spin_elapsed = 0.0
    ball.spin_distance = 0.0
  if not player.is_broken:
    player.consume_stamina(AURA_STAMINA_COST_PER_SEC * step_dt, ball_contact=True)

  core_dist = ball.radius + player.core_radius
  core_contact = dist <= core_dist
  nx, ny = (
      (dx / dist, dy / dist)
      if dist
      else (1.0 if player.side == 1 else -1.0, 0.0)
  )
  if not player.is_broken:
    depth = min(
        1.0,
        max(
            0.0,
            (ball.radius + player.radius - dist)
            / (player.radius - player.core_radius),
        ),
    )
    tangent_speed = -player.vx * ny + player.vy * nx
    ball.rub_speed.sample(player.pid, tangent_speed, math.hypot(player.vx, player.vy), depth, ball.scale)
    spin_bonus = 0.0
    if ball.game_level >= SPIN_GROWTH_START_LEVEL:
      spin_steps = ((ball.game_level - SPIN_GROWTH_START_LEVEL)
                    // SPIN_GROWTH_LEVEL_INTERVAL)
      spin_bonus = SPIN_GROWTH_INITIAL_BONUS + spin_steps * SPIN_GROWTH_PER_STEP
    ball.rubbing[player.pid] += (
        tangent_speed / ball.scale * depth * CURVE_FROM_RUBBING * step_dt
        * (1.0 + spin_bonus)
    )
  pressing = player.vx * nx + player.vy * ny > math.hypot(ball.vx, ball.vy)
  if not ball.aura_locked[player.pid] and not player.is_broken:
    ball.aura_timers[player.pid] += step_dt
  ready = (
      not player.is_broken
      and not ball.aura_locked[player.pid]
      and (not pressing or ball.aura_timers[player.pid] >= AURA_CONTACT_DELAY)
  )
  if not core_contact and not ready:
    return

  extra_cost = (
      POWER_EXTRA_STAMINA_DMG
      if any(opponent.power_timer > 0 for opponent in opponents)
      else 0.0
  )
  smash_player = next(
      (other for other in players if other.pid == ball.smash_owner), None
  )
  if ball.is_smashed and smash_player is not None and smash_player.side != player.side:
    extra_cost += SMASH_EXTRA_STAMINA_COST
  hit = not ball.aura_locked[player.pid] and player.on_ball_hit(extra_cost)
  inward = (ball.vx - player.vx) * nx + (ball.vy - player.vy) * ny
  # Remember the contact point, but resolve the return before the blast can
  # break the receiver. An outward core overlap is not a new reflection.
  detonate = (
      ball.booom_owner is not None
      and (player.side != ball.booom_side or player.pid == ball.booom_owner)
      and ((hit and not core_contact) or (core_contact and inward < 0))
  )
  origin = (ball.x, ball.y)
  if not hit and core_contact and inward < 0 and ball.rub_speed.owner != player.pid:
    ball.rub_speed.cancel()
  if hit:
    ball.rub_speed.hit(player.pid)
    ball.clear_smash()
    ball.last_touch_pid = player.pid
    ball.hit_count += 1
    penetration = min(
        1.0,
        max(
            0.0,
            (ball.radius + player.radius - dist)
            / (player.radius - player.core_radius),
        ),
    )
    ball.speed_hit_credit += 1.0 + penetration * BALL_DEEP_HIT_BONUS
    ball.aura_locked[player.pid] = True
    ball.aura_timers[player.pid] = 0.0
    if not core_contact:
      ball.vx = nx * ball.flight_speed
      ball.vy = ny * ball.flight_speed
      if not pressing:
        ball.x = px + nx * (ball.radius + player.radius + 0.01)
        ball.y = py + ny * (ball.radius + player.radius + 0.01)
  if core_contact:
    if inward < 0:
      ball.vx -= 2 * inward * nx
      ball.vy -= 2 * inward * ny
    if hit and player.giant_timer > 0:
      ball.vx += nx * ball.flight_speed * GIANT_OUTWARD_IMPULSE
      ball.vy += ny * ball.flight_speed * GIANT_OUTWARD_IMPULSE
    ball.x = px + nx * (core_dist + 0.01)
    ball.y = py + ny * (core_dist + 0.01)
  if detonate:
    ball.detonate_booom(players, origin=origin)
