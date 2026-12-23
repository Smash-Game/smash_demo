"""Booomキャラクターの固定スキル効果・チャージ進行・リモート起爆処理。"""
import math

from smash_demo.shared.rules.skills import (
    BOOOM_BLAST_DURATION,
    BOOOM_BLAST_RADIUS_PER_STACK,
    BOOOM_CASTLE_MAX_ATK_MULTIPLIER,
    BOOOM_FLINCH_DURATION,
    BOOOM_MAX_KNOCKBACK,
    BOOOM_MAX_STACKS,
    BOOOM_MAX_STACK_BLAST_MULTIPLIER,
    BOOOM_REMOTE_DELAY,
    BOOOM_STACK_EFFECT_RATIO,
    BOOOM_STACK_INTERVAL,
    BOOOM_STAMINA_DAMAGE,
    BOOOM_DELAY_MULTIPLIER,
    FIXED_COOLDOWNS,
)
from smash_demo.shared.simulation.player_stamina import regen_delay


def apply_booom_skill(player, special: bool, ball) -> tuple[bool, float | None]:
  """Apply Booom's bomb-attach main skill or regen-delay sub skill."""
  if special:
    if player.booom_stacks == 0 or ball.booom_owner is not None:
      return False, None
    ball.booom_owner = player.pid
    ball.booom_side = player.side
    ball.booom_stacks = player.booom_stacks
    player.booom_stacks = 0
    player.booom_charge = 0.0
  else:
    ball.booom_basic_events.append(player.side)
  return True, None


def request_booom_remote(player, slot_idx: int, skill: str, ball) -> bool:
  """Handle Booom's second main-skill press without entering generic activation."""
  if slot_idx != 2 or skill != "Booom" or ball.booom_owner != player.pid:
    return False
  if (
      not player.is_broken
      and player.slot_cooldowns[2] <= FIXED_COOLDOWNS[2] - BOOOM_REMOTE_DELAY
  ):
    ball.booom_remote_requested = True
  return True


def advance_booom_charge(player, dt: float, old_special_cooldown: float) -> None:
  """Advance Booom's passive stack charging while main cooldown is ready."""
  if (
      not player.fixed_team
      or player.fixed_team[2] != "Booom"
      or player.booom_stacks >= BOOOM_MAX_STACKS
  ):
    return
  if old_special_cooldown > 0 and player.slot_cooldowns[2] == 0:
    player.booom_stacks = max(1, player.booom_stacks)
  player.booom_charge += max(0.0, dt - old_special_cooldown)
  while (
      player.booom_charge >= BOOOM_STACK_INTERVAL
      and player.booom_stacks < BOOOM_MAX_STACKS
  ):
    player.booom_charge -= BOOOM_STACK_INTERVAL
    player.booom_stacks += 1
  if player.booom_stacks == BOOOM_MAX_STACKS:
    player.booom_charge = 0.0


def detonate_booom(ball, players, origin=None) -> None:
  """Apply Booom's stored blast against opponents and nearby castle."""
  if ball.booom_owner is None:
    return
  x,y = origin if origin is not None else (ball.x,ball.y)
  stacks, side, owner = ball.booom_stacks, ball.booom_side, ball.booom_owner
  ratio = BOOOM_STACK_EFFECT_RATIO[stacks]
  radius = BOOOM_BLAST_RADIUS_PER_STACK * BOOOM_MAX_STACKS * ratio * ball.scale
  if stacks == BOOOM_MAX_STACKS:
    radius *= BOOOM_MAX_STACK_BLAST_MULTIPLIER
  ball.booom_owner = ball.booom_side = None
  ball.booom_stacks = 0
  ball.booom_remote_requested = False
  ball.booom_contact_delay = None
  ball.booom_blast = [x, y, radius, BOOOM_BLAST_DURATION]
  for player in players:
    if player.side == side:
      continue
    dx, dy = player.x - x, player.y - y
    distance = math.hypot(dx, dy)
    if distance <= radius + player.radius:
      player.consume_stamina(BOOOM_STAMINA_DAMAGE[stacks])
      player.booom_forced_delay = max(
          player.booom_forced_delay,
          regen_delay(ball.progress) * BOOOM_DELAY_MULTIPLIER[stacks],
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
  if target is not None and attacker is not None and abs(castle_x - x) <= radius:
    damage = math.ceil(
        attacker.current_atk * BOOOM_CASTLE_MAX_ATK_MULTIPLIER * ratio
    )
    damage = target.absorb_damage(damage)
    actual_damage = min(target.hp, max(0, damage))
    if damage > 0 and target.hp > 0:
      popup_x = castle_x - 80 if side == 1 else castle_x + 80
      ball.damage_popups.append([popup_x, y, damage, 0.0])
    target.hp = max(0, target.hp - damage)
    from smash_demo.shared.simulation.abilities.grim_reaper import heal_from_damage, record_hp_loss
    record_hp_loss(target, actual_damage)
    heal_from_damage(attacker, target, actual_damage)
    from smash_demo.shared.simulation.abilities.poisoner import poison_attack
    poison_attack(ball,attacker,target)

