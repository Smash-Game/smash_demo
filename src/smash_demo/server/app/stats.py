"""サーバーの送受信パケット数・tick負荷・遅延統計の集計と定期ログ出力。"""
import time


class ServerStats:
  def __init__(self, enabled: bool, interval: float, tick_rate: int):
    self.enabled = enabled
    self.interval = interval
    self.tick_budget_ms = 1000.0 / tick_rate
    self.started = time.monotonic()
    self.counters = {
        "sent_packets": 0,
        "sent_bytes": 0,
        "send_errors": 0,
        "received_packets": 0,
        "received_bytes": 0,
        "ticks": 0,
        "tick_work_ms": 0.0,
        "max_tick_work_ms": 0.0,
        "late_ticks": 0,
        "max_tick_lag_ms": 0.0,
    }

  def record_recv(self, size: int) -> None:
    if self.enabled:
      self.counters["received_packets"] += 1
      self.counters["received_bytes"] += size

  def record_send(self, size: int) -> None:
    if self.enabled:
      self.counters["sent_packets"] += 1
      self.counters["sent_bytes"] += size

  def record_send_error(self) -> None:
    if self.enabled:
      self.counters["send_errors"] += 1

  def record_tick(self, now: float, scheduled_tick: float, tick_started: float, rooms) -> None:
    if not self.enabled:
      return
    tick_work_ms = (time.perf_counter() - tick_started) * 1000.0
    tick_lag_ms = max(0.0, now - scheduled_tick) * 1000.0
    self.counters["ticks"] += 1
    self.counters["tick_work_ms"] += tick_work_ms
    self.counters["max_tick_work_ms"] = max(
        self.counters["max_tick_work_ms"], tick_work_ms
    )
    self.counters["late_ticks"] += tick_work_ms > self.tick_budget_ms
    self.counters["max_tick_lag_ms"] = max(
        self.counters["max_tick_lag_ms"], tick_lag_ms
    )
    elapsed = time.monotonic() - self.started
    if elapsed < self.interval:
      return
    ticks = self.counters["ticks"]
    average_tick_ms = self.counters["tick_work_ms"] / ticks if ticks else 0.0
    active_rooms = sum(room["phase"] == "playing" for room in rooms.values())
    print(
        f"[stats] {elapsed:.1f}s "
        f"recv={self.counters['received_packets'] / elapsed:.1f}pps/"
        f"{self.counters['received_bytes'] / elapsed / 1024:.1f}KiB/s "
        f"send={self.counters['sent_packets'] / elapsed:.1f}pps/"
        f"{self.counters['sent_bytes'] / elapsed / 1024:.1f}KiB/s "
        f"send_errors={self.counters['send_errors']} "
        f"tick_avg={average_tick_ms:.3f}ms "
        f"tick_max={self.counters['max_tick_work_ms']:.3f}ms "
        f"late_ticks={self.counters['late_ticks']}/{ticks} "
        f"max_lag={self.counters['max_tick_lag_ms']:.3f}ms "
        f"active_rooms={active_rooms}",
        flush=True,
    )
    for key in self.counters:
      self.counters[key] = 0
    self.started = time.monotonic()
