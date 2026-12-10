"""Exercise the Windows SDL fallback with a virtual game controller."""
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import unittest


@unittest.skipUnless(sys.platform == "win32" and importlib.util.find_spec("pygame"),
                     "Windows and pygame are required")
class SDLControllerIntegrationTests(unittest.TestCase):
  def test_virtual_stick_and_button_reach_controller_manager(self):
    environment = os.environ.copy()
    environment["SDL_VIDEODRIVER"] = "dummy"
    environment["SDL_AUDIODRIVER"] = "dummy"
    script = r'''
import ctypes
import pygame
from smash_demo.client.input.controller import ControllerManager
from smash_demo.client.input.sdl_controller import create_sdl_controller_backend

pygame.init()
backend = create_sdl_controller_backend(pygame)
backend.init()
sdl = backend.library
for name, args, result in (
    ("SDL_JoystickAttachVirtual", [ctypes.c_int] * 4, ctypes.c_int),
    ("SDL_JoystickOpen", [ctypes.c_int], ctypes.c_void_p),
    ("SDL_JoystickSetVirtualAxis", [ctypes.c_void_p, ctypes.c_int, ctypes.c_int16], ctypes.c_int),
    ("SDL_JoystickSetVirtualButton", [ctypes.c_void_p, ctypes.c_int, ctypes.c_uint8], ctypes.c_int),
    ("SDL_JoystickUpdate", [], None),
    ("SDL_JoystickClose", [ctypes.c_void_p], None),
    ("SDL_JoystickDetachVirtual", [ctypes.c_int], ctypes.c_int),
):
  function = getattr(sdl, name)
  function.argtypes, function.restype = args, result
index = sdl.SDL_JoystickAttachVirtual(1, 6, 15, 1)
assert index >= 0 and backend.is_controller(index)
joystick = sdl.SDL_JoystickOpen(index)
assert joystick
pygame.event.pump()
instance = pygame.joystick.Joystick(index).get_instance_id()
manager = ControllerManager(pygame, backend)
try:
  manager.poll()
  assert sdl.SDL_JoystickSetVirtualAxis(joystick, 0, 20000) == 0
  assert sdl.SDL_JoystickSetVirtualButton(joystick, 0, 1) == 0
  sdl.SDL_JoystickUpdate()
  pygame.event.pump()
  inputs = manager.poll()[instance]
  assert inputs["stick"][0] > 0.4, inputs
  assert inputs["confirm_edge"], inputs
  assert not manager.poll()[instance]["confirm_edge"]
finally:
  for device in manager.devices.values():
    device.quit()
  sdl.SDL_JoystickClose(joystick)
  sdl.SDL_JoystickDetachVirtual(index)
  pygame.quit()
'''
    result = subprocess.run(
        [sys.executable, "-c", script], cwd=Path(__file__).resolve().parents[2],
        env=environment, capture_output=True, text=True, timeout=20,
    )
    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
  unittest.main()
