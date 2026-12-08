"""Display-only effects for the experimental Domain character."""
import math

from smash_demo.shared.simulation.abilities.domain import domain_bounds, domain_radius, in_domain


def draw_domain_field(pg, screen, player, elapsed):
  """Render the active circle clipped to the permitted domain area."""
  if player.domain_timer <= 0:
    return
  left, right, top, bottom = domain_bounds(player)
  width, height = round(right - left), round(bottom - top)
  if width < 2 or height < 2:
    return
  layer = pg.Surface((width, height), pg.SRCALPHA)
  pulse = 0.5 + 0.5 * math.sin(elapsed * 3.5)
  layer.fill((45, 75, 185, round(31 + 8 * pulse)))
  origin = (round(player.x - left), round(player.y - top))
  for ring in range(3):
    phase = (elapsed * 0.38 + ring / 3) % 1.0
    ring_radius = round(18 + phase * max(width, height) * 0.85)
    pg.draw.circle(layer, (105, 155, 255, round(60 * (1 - phase))),
                   origin, ring_radius, max(1, round(2 * player.scale)))
  pg.draw.circle(layer, (155, 205, 255, 150), origin,
                 max(1, round(domain_radius(player))), 2)
  pg.draw.rect(layer, (115, 165, 255, 105), (0, 0, width, height), 2)
  # The bright front is the actual domain boundary, not an attack hitbox.
  front = width - 2 if player.side == 1 else 1
  inward = -1 if player.side == 1 else 1
  pg.draw.line(layer, (135, 190, 255, 55), (front, 0), (front, height - 1), 7)
  pg.draw.line(layer, (195, 225, 255, 160), (front, 0), (front, height - 1), 2)
  frame = int(elapsed * 10)
  for index in range(9):
    y = round((elapsed * 45 + index * height / 9) % height)
    extent = min(width - 2, 18 + (index * 11 + frame * 7) % 35)
    if extent < 2:
      continue
    points = [(front, y), (front + inward * round(extent * 0.3), y - 5),
              (front + inward * round(extent * 0.48), y + 3),
              (front + inward * round(extent * 0.72), y - 2),
              (front + inward * extent, y + 5)]
    pg.draw.lines(layer, (110, 165, 255, 85), False, points, 5)
    pg.draw.lines(layer, (210, 235, 255, 195), False, points, 1)
  for index in range(18):
    x = round((index * 73 + elapsed * (10 + index % 3 * 5)) % width)
    y = round((index * 97 - elapsed * (8 + index % 4 * 4)) % height)
    alpha = round(35 + 35 * (0.5 + 0.5 * math.sin(elapsed * 3 + index)))
    pg.draw.circle(layer, (170, 205, 255, alpha), (x, y), 1)
  mask = pg.Surface((width, height), pg.SRCALPHA)
  pg.draw.circle(mask, (255, 255, 255, 255), origin, max(1, round(domain_radius(player))))
  layer.blit(mask, (0, 0), special_flags=pg.BLEND_RGBA_MULT)
  screen.blit(layer, (round(left), round(top)))


def draw_domain_charge(pg, screen, ball, players, elapsed):
  """Indicate that a ball is currently inside an active domain."""
  if ball.domain_smash_owner is not None or not any(in_domain(player, ball) for player in players):
    return
  margin = max(5, round(ball.radius * 1.8))
  layer = pg.Surface((margin * 2 + 1, margin * 2 + 1), pg.SRCALPHA)
  orbit = ball.radius + 6
  for index in range(3):
    angle = elapsed * 1.7 + index * math.tau / 3
    points = [(round(margin + orbit * math.cos(angle + step * 0.12)),
               round(margin + orbit * math.sin(angle + step * 0.12)))
              for step in range(7)]
    pg.draw.lines(layer, (145, 195, 255, 95), False, points, 2)
    pg.draw.circle(layer, (210, 235, 255, 150), points[-1], 1)
  screen.blit(layer, (round(ball.x - margin), round(ball.y - margin)))


def draw_domain_smash(pg, screen, ball, elapsed):
  """Draw a charged corona only while the experimental smash is active."""
  if ball.domain_smash_owner is None:
    return
  radius = ball.radius
  margin = max(6, round(radius * 2.1))
  layer = pg.Surface((margin * 2 + 1, margin * 2 + 1), pg.SRCALPHA)
  center = (margin, margin)
  for extra, alpha, width in ((16, 25, 6), (10, 55, 4), (6, 155, 2)):
    pg.draw.circle(layer, (115, 170, 255, alpha), center, radius + extra, width)
  frame = int(elapsed * 12)
  for index in range(7):
    angle = index * math.tau / 7 + frame * 0.27
    tangent = (-math.sin(angle), math.cos(angle))
    radial = (math.cos(angle), math.sin(angle))
    points = []
    for step in range(4):
      distance = radius + 4 + step * 3
      offset = (1 if (step + index + frame) % 2 else -1) * 2
      points.append((round(margin + radial[0] * distance + tangent[0] * offset),
                     round(margin + radial[1] * distance + tangent[1] * offset)))
    pg.draw.lines(layer, (120, 180, 255, 90), False, points, 4)
    pg.draw.lines(layer, (220, 240, 255, 210), False, points, 1)
  screen.blit(layer, (round(ball.x - margin), round(ball.y - margin)))
