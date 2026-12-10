"""Smoke-test the real client startup without opening a visible window."""
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import unittest


@unittest.skipUnless(importlib.util.find_spec("pygame"), "pygame is not installed")
class ClientStartupTests(unittest.TestCase):
  def test_client_initializes_and_draws_a_frame(self):
    project_root = Path(__file__).resolve().parents[2]
    environment = os.environ.copy()
    environment["SDL_VIDEODRIVER"] = "dummy"
    environment["SDL_AUDIODRIVER"] = "dummy"
    script = (
        "import asyncio, pygame, main\n"
        "pygame.init()\n"
        "pygame.time.set_timer(pygame.QUIT, 1500, loops=1)\n"
        "asyncio.run(main.main())\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", script], cwd=project_root, env=environment,
        capture_output=True, text=True, timeout=20,
    )
    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
  unittest.main()
