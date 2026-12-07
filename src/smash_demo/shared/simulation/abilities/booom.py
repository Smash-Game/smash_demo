"""Booom remote blast damage and player impact effects."""
import math

from smash_demo.shared.rules.skills import (
    BOOOM_BLAST_DURATION,
    BOOOM_BLAST_RADIUS_PER_STACK,
    BOOOM_CASTLE_ATK_RATIO_PER_STACK,
    BOOOM_FLINCH_DURATION,
    BOOOM_MAX_KNOCKBACK,
    BOOOM_MAX_STACKS,
    BOOOM_MAX_STACK_BLAST_MULTIPLIER,
    BOOOM_STACK_EFFECT_RATIO,
    BOOOM_STAMINA_DAMAGE_PER_STACK,
)
from smash_demo.shared.rules.player import STAMINA_REGEN_DELAY


def detonate_booom(ball, players) -> None:
  """Apply Booom's stored blast against opponents and nearby castle."""
  if ball.booom_owner is None:
    return
  stacks, side, owner = ball.booom_stacks, ball.booom_side, ball.booom_owner
  ratio = BOOOM_STACK_EFFECT_RATIO[stacks]
  radius = BOOOM_BLAST_RADIUS_PER_STACK * BOOOM_MAX_STACKS * ratio * ball.scale
  if stacks == BOOOM_MAX_STACKS:
    radius *= BOOOM_MAX_STACK_BLAST_MULTIPLIER
  ball.booom_owner = ball.booom_side = None
  ball.booom_stacks = 0
  ball.booom_remote_requested = False
  ball.booom_blast = [ball.x, ball.y, radius, BOOOM_BLAST_DURATION]
  for player in players:
    if player.side == side:
      continue
    dx, dy = player.x - ball.x, player.y - ball.y
    distance = math.hypot(dx, dy)
    if distance <= radius + player.radius:
      player.consume_stamina(BOOOM_STAMINA_DAMAGE_PER_STACK * BOOOM_MAX_STACKS * ratio)
      player.booom_forced_delay = max(
          player.booom_forced_delay, STAMINA_REGEN_DELAY * 2
      )
      player.booom_flinch_timer = max(player.booom_flinch_timer, BOOOM_FLINCH_DURATION)
      nx, ny = (
          (dx / distance, dy / distance)
          if distance
          else ((1.0 if side == 1 else -1.0), 0.0)
      )
      player.booom_knockback_x += nx * BOOOM_MAX_KNOCKBACK * ratio * ball.scale
      player.booom_knockback_y += ny * BOOOM_MAX_KNOCKBACK * ratio * ball.scale
  castle_x = ball.geometry.field_right if side == 1 else ball.geometry.field_left
  target = next((player for player in players if player.side != side), None)
  attacker = next((player for player in players if player.pid == owner), None)
  if target is not None and attacker is not None and abs(castle_x - ball.x) <= radius:
    damage = math.ceil(
        attacker.current_atk * BOOOM_CASTLE_ATK_RATIO_PER_STACK * BOOOM_MAX_STACKS * ratio
    )
    damage = target.absorb_damage(damage)
    if damage > 0 and target.hp > 0:
      popup_x = castle_x - 80 if side == 1 else castle_x + 80
      ball.damage_popups.append([popup_x, ball.y, damage, 0.0])
    target.hp = max(0, target.hp - damage)
