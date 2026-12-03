"""城へのダメージ計算・腐食カウントダウン・ポップアップ装飾・勝敗判定。"""
import math

from smash_demo.shared.rules.constants import (
    CASTLE_DAMAGE_COOLDOWN,
    CORROSION_COUNTDOWN_SECONDS,
    CORROSION_HOLD_SECONDS,
    DOUBLES_DAMAGE_MULTIPLIER,
    HASTE_DAMAGE_BONUS,
)


def apply_castle_damage(ball, target_player, attacker) -> None:
  """Apply authoritative castle hit damage, shield absorption, and popup spawn."""
  if ball.castle_damage_cooldowns[target_player.pid] > 0:
    return
  dmg = attacker.current_atk
  if ball.smash_owner == attacker.pid:
    dmg *= 2
    dmg += ball.smash_mag_bonus
  dmg *= 1.0 + HASTE_DAMAGE_BONUS * ball.haste_strength()
  dmg = math.ceil(dmg)
  if target_player.doubles:
    dmg = math.ceil(dmg * DOUBLES_DAMAGE_MULTIPLIER)
  dmg = target_player.absorb_damage(dmg)
  if dmg > 0 and target_player.hp > 0:
    popup_x = (
        ball.geometry.field_left + 80
        if target_player.side == 1
        else ball.geometry.field_right - 80
    )
    ball.damage_popups.append([popup_x, ball.y, dmg, 0.0])
  target_player.hp = max(0, target_player.hp - dmg)
  ball.castle_damage_cooldowns[target_player.pid] = CASTLE_DAMAGE_COOLDOWN


def damage_popup_style(damage: float) -> tuple[float, tuple[int, int, int]]:
  size = (0.78 + min(max(damage, 0.0), 150.0) / 150.0) * 0.5
  color = (
      (255, 95, 175)
      if damage >= 100
      else (255, 145, 65)
      if damage >= 60
      else (255, 225, 105)
      if damage >= 35
      else (245, 250, 255)
  )
  return size, color


def corrosion_countdown(hold_time: float) -> int | None:
  remaining = CORROSION_HOLD_SECONDS - hold_time
  if remaining <= 0 or remaining > CORROSION_COUNTDOWN_SECONDS + 1e-9:
    return None
  return max(
      1,
      min(3, math.ceil(remaining / (CORROSION_COUNTDOWN_SECONDS / 3) - 1e-9)),
  )


def determine_winner(p1, p2) -> int | None:
  if p1.hp <= 0:
    return 2
  if p2.hp <= 0:
    return 1
  return None
