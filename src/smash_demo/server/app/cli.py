"""サーバー起動時の CLI 引数解析と Windows 高分解能タイマー制御。"""
import argparse
import ctypes
import math
import os


def parse_args(argv=None):
  parser = argparse.ArgumentParser(description="Air Hockey Skill Battle online server")
  parser.add_argument("--host", default="0.0.0.0")
  parser.add_argument("--port", type=int, default=8765)
  parser.add_argument(
      "--stats",
      action="store_true",
      help="Print network and tick statistics periodically",
  )
  parser.add_argument(
      "--stats-interval",
      type=float,
      default=10.0,
      help="Seconds between statistics reports (default: 10)",
  )
  parser.add_argument(
      "--high-resolution-timer",
      action="store_true",
      help="Request 1 ms timer resolution on Windows",
  )
  args = parser.parse_args(argv)
  if not math.isfinite(args.stats_interval) or args.stats_interval <= 0:
    parser.error("--stats-interval must be a finite number greater than zero")
  if args.high_resolution_timer and os.name != "nt":
    parser.error("--high-resolution-timer is only available on Windows")
  return args


class WindowsTimerResolution:
  """Context manager for optional 1 ms Windows multimedia timer resolution."""

  def __init__(self, enabled: bool):
    self.enabled = enabled
    self.active = False

  def __enter__(self):
    if self.enabled:
      result = ctypes.windll.winmm.timeBeginPeriod(1)
      if result != 0:
        raise OSError(f"timeBeginPeriod failed with code {result}")
      self.active = True
      print("Requested 1 ms Windows timer resolution")
    return self

  def __exit__(self, exc_type, exc, tb):
    if self.active:
      result = ctypes.windll.winmm.timeEndPeriod(1)
      if result != 0:
        print(f"Warning: timeEndPeriod failed with code {result}")
      self.active = False
