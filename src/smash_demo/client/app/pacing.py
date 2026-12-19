"""Local fixed ticks and reusable presentation buffers."""
from collections import deque
import csv
from pathlib import Path


class LocalClock:
  def __init__(self, fps):
    self.step = 1 / fps
    self.reset()

  def reset(self):
    self.credit = 0.5

  def ticks(self, elapsed):
    # Round to the nearest tick, carrying the error across frames.
    self.credit += min(2.0, elapsed / self.step)
    count = int(self.credit + 1e-9)
    self.credit -= count
    return count


class Presenter:
  def __init__(self):
    self.buffer = None

  def draw(self, pg, canvas, display):
    w, h = display.get_size()
    cw, ch = canvas.get_size()
    if (cw, ch) == (w, h):
      display.blit(canvas, (0, 0))
      return
    scale = min(w / cw, h / ch)
    size = max(1, round(cw * scale)), max(1, round(ch * scale))
    if size != (w, h):
      display.fill((0, 0, 0))
    if self.buffer is None or self.buffer.get_size() != size:
      self.buffer = pg.transform.scale(canvas, size)
    else:
      pg.transform.scale(canvas, size, self.buffer)
    display.blit(self.buffer, self.buffer.get_rect(center=(w // 2, h // 2)))


class Spikes:
  def __init__(self):
    self.rows = deque(maxlen=256)

  def record(self, frame, start, inputs, physics, field, hud, scaled, flipped, end):
    if end - start < 0.025:
      return
    times = start, inputs, physics, field, hud, scaled, flipped, end
    self.rows.append([frame, round(1000 * (end - start), 3)] + [
        round(1000 * (b - a), 3) for a, b in zip(times, times[1:])
    ])

  def save(self, path):
    if not self.rows:
      return
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', newline='', encoding='utf8') as out:
      writer = csv.writer(out)
      writer.writerow('frame total_ms input_ms update_ms field_ms hud_overlay_ms scale_ms flip_ms wait_ms'.split())
      writer.writerows(self.rows)


def render_limit(value):
  try:
    return min(240, max(60, int(value)))
  except (TypeError, ValueError):
    return 60


def positions(state):
  return [(p.x, p.y) for p in (state.p1, state.p2, *state.extra_players, state.ball)]


def blend(previous, current, alpha):
  # Never draw a sweep across a teleport.
  return [
      (x + (a - x) * alpha, y + (b - y) * alpha)
      if (a - x)**2 + (b - y)**2 < 100**2 else (a, b)
      for (x, y), (a, b) in zip(previous, current)
  ]


class Countdown:
  def __init__(self, tasks):
    self.tasks = iter(tasks)
    self.elapsed = 0.0
    self.ready = False
    self.labels = {}

  def advance(self, dt):
    self.elapsed += dt
    if not self.ready:
      try:
        next(self.tasks)
      except StopIteration:
        self.ready = True
    return self.elapsed < 3.0 or not self.ready

  def draw(self, pg, screen, font, remaining):
    import math
    digit = str(max(1, math.ceil(remaining))) if remaining > 0 else "START!"
    if digit not in self.labels:
      text = font.render(digit, True, (255, 249, 219))
      label = pg.Surface((text.get_width() + 52, text.get_height() + 26), pg.SRCALPHA)
      pg.draw.rect(label, (10, 19, 39, 222), label.get_rect(), border_radius=18)
      pg.draw.rect(label, (92, 223, 255), label.get_rect(), 2, border_radius=18)
      label.blit(text, text.get_rect(center=label.get_rect().center))
      self.labels[digit] = label
    label = self.labels[digit]
    x, y = screen.get_rect().center
    screen.blit(label, label.get_rect(center=(x, y if remaining > 0 else y - 115)))
