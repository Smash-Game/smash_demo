"""Windows fallback for SDL game controllers when pygame._sdl2 is unavailable."""
import ctypes
from pathlib import Path
import sys


class SDLControllerBackend:
  """Expose the subset of pygame's controller API used by ControllerManager."""

  def __init__(self, pygame_module, library):
    self.pygame = pygame_module
    self.library = library
    signatures = {
        "SDL_InitSubSystem": ([ctypes.c_uint32], ctypes.c_int),
        "SDL_NumJoysticks": ([], ctypes.c_int),
        "SDL_IsGameController": ([ctypes.c_int], ctypes.c_int),
        "SDL_GameControllerOpen": ([ctypes.c_int], ctypes.c_void_p),
        "SDL_GameControllerClose": ([ctypes.c_void_p], None),
        "SDL_GameControllerGetAttached": ([ctypes.c_void_p], ctypes.c_int),
        "SDL_GameControllerGetAxis": ([ctypes.c_void_p, ctypes.c_int], ctypes.c_int16),
        "SDL_GameControllerGetButton": ([ctypes.c_void_p, ctypes.c_int], ctypes.c_uint8),
        "SDL_GetError": ([], ctypes.c_char_p),
    }
    for name, (argtypes, result) in signatures.items():
      function = getattr(library, name)
      function.argtypes = argtypes
      function.restype = result

  def init(self):
    if self.library.SDL_InitSubSystem(0x00002000) != 0:
      message = self.library.SDL_GetError()
      raise self.pygame.error(message.decode("utf-8", "replace") if message else "SDL controller initialization failed")

  def get_count(self):
    return self.library.SDL_NumJoysticks()

  def is_controller(self, index):
    return bool(self.library.SDL_IsGameController(index))

  def Controller(self, index):
    handle = self.library.SDL_GameControllerOpen(index)
    if not handle:
      message = self.library.SDL_GetError()
      raise self.pygame.error(message.decode("utf-8", "replace") if message else "SDL controller open failed")
    return _SDLController(self.library, handle)


class _SDLController:
  def __init__(self, library, handle):
    self.library = library
    self.handle = handle

  def attached(self):
    return bool(self.handle and self.library.SDL_GameControllerGetAttached(self.handle))

  def get_axis(self, axis):
    return self.library.SDL_GameControllerGetAxis(self.handle, axis)

  def get_button(self, button):
    return bool(self.library.SDL_GameControllerGetButton(self.handle, button))

  def quit(self):
    if self.handle:
      self.library.SDL_GameControllerClose(self.handle)
      self.handle = None


def create_sdl_controller_backend(pygame_module):
  """Use pygame's already-loaded SDL DLL, without importing pygame._sdl2.video."""
  if sys.platform != "win32":
    return None
  library_path = Path(pygame_module.__file__).resolve().parent / "SDL2.dll"
  return SDLControllerBackend(pygame_module, ctypes.CDLL(str(library_path)))
