"""Player preferences (window size, fullscreen, sound) and how the 480×360 canvas fits the screen.

The canvas is always scaled by a whole number, so pixel art stays crisp. The window is one of
the standard sizes below; inside it, or inside the monitor in fullscreen, the canvas goes at
the largest whole scale that fits, centred with black bars.
Preferences are saved to a small JSON file when the game runs for real (not in tests).
"""

import json
from pathlib import Path

from game import config

W, H = config.VIRTUAL_W, config.VIRTUAL_H
TITLE_BAR = 80  # room left for the desktop's panels and the window's title bar
# The window sizes on offer: 4:3 (the canvas's own shape), 16:9 and 16:10.
SIZES = (
    (480, 360), (640, 480), (800, 600), (960, 720), (1024, 768),
    (1280, 960), (1440, 1080), (1600, 1200), (1920, 1440),
    (1280, 720), (1366, 768), (1600, 900), (1920, 1080), (2560, 1440),
    (1280, 800), (1440, 900), (1680, 1050), (1920, 1200), (2560, 1600),
)
DEFAULTS = {"fullscreen": False, "window": [W * config.WINDOW_SCALE, H * config.WINDOW_SCALE],
            "sound": config.SOUND_LEVELS[0]}


def window_sizes(desktop: tuple[int, int]) -> list[tuple[int, int]]:
    """The standard sizes whose window fits on this desktop, by width then height (at least 480×360)."""
    fits = {s for s in SIZES if s[0] <= desktop[0] and s[1] <= desktop[1] - TITLE_BAR}
    return sorted(fits | {(W, H)})


def fit_window(size, desktop: tuple[int, int]) -> tuple[int, int]:
    """`size` if it is a standard size that fits; otherwise the biggest whole multiple of the canvas that does."""
    sizes = window_sizes(desktop)
    if isinstance(size, (list, tuple)) and tuple(size) in sizes:
        return sizes[sizes.index(tuple(size))]
    return max(s for s in sizes if s[0] % W == 0 and s[1] == s[0] // W * H)


def view(screen: tuple[int, int]) -> tuple[tuple[int, int, int, int], int]:
    """Where the canvas goes on a screen of this size: (x, y, width, height) and the scale."""
    scale = max(1, min(screen[0] // W, screen[1] // H))
    w, h = W * scale, H * scale
    return ((screen[0] - w) // 2, (screen[1] - h) // 2, w, h), scale


def load(path: Path | None) -> dict:
    prefs = dict(DEFAULTS)
    if path and path.is_file():
        try:
            saved = json.loads(path.read_text())
            if "window" not in saved and isinstance(saved.get("scale"), int):  # a file from before the size list
                saved["window"] = [W * saved["scale"], H * saved["scale"]]
            prefs.update({k: saved[k] for k in DEFAULTS if k in saved})
        except (OSError, ValueError, TypeError, AttributeError):
            pass  # a broken file just means the defaults
    return prefs


def save(path: Path | None, prefs: dict) -> None:
    if path:
        try:
            path.write_text(json.dumps({k: prefs[k] for k in DEFAULTS}, indent=2))
        except OSError:
            pass  # read-only folder: the preference lasts until the game closes
