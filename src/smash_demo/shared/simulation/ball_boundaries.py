"""Ballの城側境界反射と城ダメージ処理。"""


def resolve_horizontal_boundary(ball, players, left_player, right_player) -> None:
  """Resolve a Ball crossing either castle boundary in one physics step."""
  geom = ball.geometry
  if ball.x - ball.radius <= geom.field_left:
    ball.detonate_booom(players)
    ball.x = geom.field_left + ball.radius
    ball.vx = abs(ball.vx)
    attacker = next(
        (p for p in players if p.pid == ball.last_touch_pid and p.side == 2),
        right_player,
    )
    ball._damage_castle(target_player=left_player, attacker=attacker)
    ball.clear_haste_boost()
    ball.clear_smash()
    ball.curve_rate = 0.0
    ball.rubbing = {player.pid: 0.0 for player in players}
  elif ball.x + ball.radius >= geom.field_right:
    ball.detonate_booom(players)
    ball.x = geom.field_right - ball.radius
    ball.vx = -abs(ball.vx)
    attacker = next(
        (p for p in players if p.pid == ball.last_touch_pid and p.side == 1),
        left_player,
    )
    ball._damage_castle(target_player=right_player, attacker=attacker)
    ball.clear_haste_boost()
    ball.clear_smash()
    ball.curve_rate = 0.0
    ball.rubbing = {player.pid: 0.0 for player in players}
