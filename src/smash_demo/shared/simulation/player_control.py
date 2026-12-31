"""CPU・キー・スティックからPlayerの移動意図を決める。"""
import random


def resolve_move_input(player, dt, keys, ball, stick, move_override):
  if player.is_cpu:
    if getattr(player, "uses_ex_control", False):
      # EX schedules its own delayed inputs on the simulation clock.
      # EX returns a displacement in pixels. Convert it to a fraction of
      # this tick's travel so a nearby target cannot be overshot.
      dx, dy = player._cpu_get_move(ball)
      stride = player.current_speed * dt
      if stride <= 0:
        return 0.0, 0.0
      dx, dy = player.steer_beginner_input(dx / stride, dy / stride, dt)
      return player.limit_contact_input(dx, dy)
    player.cpu_move_timer -= dt
    if player.cpu_move_timer <= 0:
      player.cpu_move_timer = (0.30, 0.20, 0.10, 0.0)[player.cpu_level - 1]
      dx, dy = player._cpu_get_move(ball)
      if player.cpu_level < 4:
        dy += random.uniform(-1, 1) * (45, 28, 12)[player.cpu_level - 1]
      player.cpu_move = (dx, dy)
    dx, dy = player.cpu_move
    return player._cpu_conserve_stamina(ball, dx, dy)
  if move_override is not None:
    return move_override

  dx, dy = 0.0, 0.0
  if keys[player.key_map["up"]]:
    dy -= 1.0
  if keys[player.key_map["down"]]:
    dy += 1.0
  if keys[player.key_map["left"]]:
    dx -= 1.0
  if keys[player.key_map["right"]]:
    dx += 1.0
  dx += stick[0]
  dy += stick[1]
  return dx, dy
