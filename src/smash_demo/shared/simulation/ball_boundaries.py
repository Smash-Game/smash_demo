"""Ballのフィールド境界反射と城ダメージ処理。"""
from smash_demo.shared.simulation.abilities.haste import clear_haste_smash_seals


def resolve_vertical_boundary(ball) -> None:
  """Reflect Ball from the top or bottom field wall."""
  geom = ball.geometry
  if ball.y - ball.radius <= geom.field_top:
    ball.y = geom.field_top + ball.radius
    ball.vy = abs(ball.vy)
  elif ball.y + ball.radius >= geom.field_bottom:
    ball.y = geom.field_bottom - ball.radius
    ball.vy = -abs(ball.vy)


def resolve_horizontal_boundary(ball, players, left_player, right_player, *, defer_booom=False):
  """Resolve a Ball crossing either castle boundary in one physics step."""
  geom = ball.geometry
  if ball.x - ball.radius <= geom.field_left:
    clear_haste_smash_seals(players)
    origin = (ball.x, ball.y)
    ball.x = geom.field_left + ball.radius
    ball.vx = abs(ball.vx)
    attacker = next(
        (p for p in players if p.pid == ball.last_touch_pid and p.side == 2),
        right_player,
    )
    ball._damage_castle(target_player=left_player, attacker=attacker)
    if not defer_booom:
      ball.detonate_booom(players, origin=origin)
    ball.rub_speed.cancel()
    ball.clear_haste_boost()
    ball.clear_smash()
    ball.curve_rate = 0.0
    ball.spin_distance = 0.0
    ball.rubbing = {player.pid: 0.0 for player in players}
    return origin
  elif ball.x + ball.radius >= geom.field_right:
    clear_haste_smash_seals(players)
    origin = (ball.x, ball.y)
    ball.x = geom.field_right - ball.radius
    ball.vx = -abs(ball.vx)
    attacker = next(
        (p for p in players if p.pid == ball.last_touch_pid and p.side == 1),
        left_player,
    )
    ball._damage_castle(target_player=right_player, attacker=attacker)
    if not defer_booom:
      ball.detonate_booom(players, origin=origin)
    ball.rub_speed.cancel()
    ball.clear_haste_boost()
    ball.clear_smash()
    ball.curve_rate = 0.0
    ball.spin_distance = 0.0
    ball.rubbing = {player.pid: 0.0 for player in players}
    return origin

