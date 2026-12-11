"""The frame rate: match the monitor, between 60 and 144 fps.

pygame 2.6 can't read the monitor's refresh rate, but the SDL library it bundles can
(SDL_GetCurrentDisplayMode). If that fails for any reason, the game runs at FPS_MIN.
Everything that moves is timed by elapsed seconds (dt), so the game plays the same at
any frame rate; a higher one only makes motion smoother and input timing finer.
"""

import ctypes
import glob
import os

from game import config


class _DisplayMode(ctypes.Structure):
    _fields_ = [("format", ctypes.c_uint32), ("w", ctypes.c_int), ("h", ctypes.c_int),
                ("refresh_rate", ctypes.c_int), ("driverdata", ctypes.c_void_p)]


def _sdl_library_paths() -> list[str]:
    import pygame
    here = os.path.dirname(pygame.__file__)
    patterns = [
        os.path.join(here, "..", "pygame.libs", "libSDL2-*.so*"),  # Linux wheels
        os.path.join(here, "SDL2.dll"),                             # Windows wheels
        os.path.join(here, ".dylibs", "libSDL2*.dylib"),            # macOS wheels
    ]
    return [path for pattern in patterns for path in glob.glob(pattern)]


def monitor_refresh_rate() -> int | None:
    """The main monitor's refresh rate in Hz, or None if it can't be read."""
    try:
        for path in _sdl_library_paths():
            mode = _DisplayMode()
            if ctypes.CDLL(path).SDL_GetCurrentDisplayMode(0, ctypes.byref(mode)) == 0 and mode.refresh_rate > 0:
                return mode.refresh_rate
    except (OSError, AttributeError):
        pass
    return None


def target_fps(requested: int | None = None) -> int:
    """The requested rate (or the monitor's), kept between FPS_MIN and FPS_MAX."""
    fps = requested or config.FPS or monitor_refresh_rate() or config.FPS_MIN
    return max(config.FPS_MIN, min(config.FPS_MAX, fps))
