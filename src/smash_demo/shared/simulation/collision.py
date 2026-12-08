"""BallとPlayerの接触判定・衝突応答。"""
import math

from smash_demo.shared.rules.ball import (
    AURA_CONTACT_DELAY,
    BALL_DEEP_HIT_BONUS,
    CURVE_FROM_RUBBING,
    GIANT_OUTWARD_IMPULSE,
    MIN_SPIN_RATE,
    SPIN_STAMINA_COST_PER_RATE,
)
from smash_demo.shared.rules.modes import (
    DOUBLES_STAMINA_MULTIPLIER,
)
from smash_demo.shared.rules.player import (
    AURA_STAMINA_COST_PER_SEC,
    SMASH_EXTRA_STAMINA_COST,
    STAMINA_REGEN_DELAY,
)
from smash_demo.shared.rules.skills import (
    BOOOM_BASIC_REGEN_DELAY_MULTIPLIER,
    POWER_EXTRA_STAMINA_DMG,
)
from smash_demo.shared.simulation.abilities.domain import DOMAIN_SLOW_DURATION


def collide_player(ball, player, players, step, dt, step_dt) -> None:
  """Resolve one Ball/Player contact during a Ball physics substep."""
  opponents = [other for other in players if other.side != player.side]
  remaining = dt - (step + 1) * step_dt
  px, py = player.x - player.vx * remaining, player.y - player.vy * remaining
  dx, dy = ball.x - px, ball.y - py
  dist = math.hypot(dx, dy)
  domain_active = player.domain_timer > 0
  collision_radius = player.core_radius if domain_active else player.radius
  if dist >= ball.radius + collision_radius:
    if ball.in_aura[player.pid]:
      spin = ball.rubbing[player.pid]
      if not domain_active:
        ball.curve_rate = spin if abs(spin) >= MIN_SPIN_RATE else 0.0
        if ball.curve_rate and not player.is_broken:
          player.consume_stamina(
              abs(spin) * SPIN_STAMINA_COST_PER_RATE, ball_contact=True
          )
        ball.spin_elapsed = 0.0
      ball.in_aura[player.pid] = False
      ball.rubbing[player.pid] = 0.0
    ball.aura_timers[player.pid] = 0.0
    ball.aura_locked[player.pid] = False
    return

  player.stamina_regen_delay = (
      STAMINA_REGEN_DELAY
      * (DOUBLES_STAMINA_MULTIPLIER if player.doubles else 1.0)
      * (
          BOOOM_BASIC_REGEN_DELAY_MULTIPLIER
          if player.booom_debuff_timer > 0
          else 1.0
      )
  )
  ball.clear_haste_boost()
  if not ball.in_aura[player.pid]:
    ball.in_aura[player.pid] = True
    ball.rubbing[player.pid] = 0.0
    ball.curve_rate = 0.0
    ball.spin_elapsed = 0.0
  if not player.is_broken and not domain_active:
    player.consume_stamina(AURA_STAMINA_COST_PER_SEC * step_dt, ball_contact=True)

  core_dist = ball.radius + player.core_radius
  core_contact = dist <= core_dist
  nx, ny = (
      (dx / dist, dy / dist)
      if dist
      else (1.0 if player.side == 1 else -1.0, 0.0)
  )
  if not player.is_broken and not domain_active:
    depth = min(
        1.0,
        max(
            0.0,
            (ball.radius + player.radius - dist)
            / (player.radius - player.core_radius),
        ),
    )
    tangent_speed = -player.vx * ny + player.vy * nx
    ball.rubbing[player.pid] += (
        tangent_speed / ball.scale * depth * CURVE_FROM_RUBBING * step_dt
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
  if (ball.domain_smash_owner is not None and smash_player is not None
      and smash_player.side != player.side and (hit or (core_contact and inward < 0))):
    player.domain_slow_timer = max(player.domain_slow_timer, DOMAIN_SLOW_DURATION)
  if (
      ball.booom_owner is not None
      and (player.side != ball.booom_side or player.pid == ball.booom_owner)
      and (hit or (core_contact and inward < 0))
  ):
    ball.detonate_booom(players)
  if hit:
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
      ball.vx = nx * ball.normal_speed
      ball.vy = ny * ball.normal_speed
      if not pressing:
        ball.x = px + nx * (ball.radius + player.radius + 0.01)
        ball.y = py + ny * (ball.radius + player.radius + 0.01)
  if core_contact:
    if inward < 0:
      ball.vx -= 2 * inward * nx
      ball.vy -= 2 * inward * ny
    if hit and player.giant_timer > 0:
      ball.vx += nx * ball.normal_speed * GIANT_OUTWARD_IMPULSE
      ball.vy += ny * ball.normal_speed * GIANT_OUTWARD_IMPULSE
    ball.x = px + nx * (core_dist + 0.01)
    ball.y = py + ny * (core_dist + 0.01)
