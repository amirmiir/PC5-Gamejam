"""Art by id: `assets/art/<id>.png`, recolored per mood and cached.

    art.load("bust_elder", "night")  ->  pygame.Surface, or None

- **None** when the file is missing or can't be read: the caller draws its placeholder.
- **Indexed PNGs** (8-bit, exported with the game's palette, see `assets/art/README.md`) take the
  mood's palette: indices 0-4 become `config.PALETTES[mood][0..4]` and index 5 is transparent
  (keyed on `config.TRANSPARENT_RGB`). Indices above 5 keep the file's own colors.
  A `Tint` pulls indices 0-3 toward one hue (each person has their own, see figures.TINTS): the
  mood still sets how dark each index is, so night stays night.
- **Any other PNG** (RGB or RGBA) is used as it is, in every mood. An RGB one is keyed on
  `config.TRANSPARENT_RGB`, like the indexed ones.

Results are cached per (id, mood, tint); `clear_cache()` forgets them (tests, or new files on disk).
"""

from dataclasses import dataclass
from pathlib import Path

import pygame

from game import config

ART_DIR = Path(__file__).resolve().parent.parent / "assets" / "art"

_files: dict[str, pygame.Surface | None] = {}
_moods: dict[tuple, pygame.Surface | None] = {}


@dataclass(frozen=True)
class Tint:
    """A person's coloring: the hue that indices 0-3 lean toward, how far (0-1), and a
    lightness factor (below 1 darker, above 1 lighter)."""
    rgb: tuple[int, int, int]
    strength: float = 0.6
    brightness: float = 1.0


def clear_cache() -> None:
    _files.clear()
    _moods.clear()


def path(art_id: str) -> Path:
    return ART_DIR / f"{art_id}.png"


def palette(mood: str) -> list[tuple[int, int, int]]:
    """The mood's 6 colors; an unknown mood falls back to day."""
    return config.PALETTES.get(mood, config.PALETTES["day"])


def luma(rgb) -> float:
    return 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]


def tinted(colors: list, tint: Tint | None) -> list:
    """The palette with ink, shadow, mid and light pulled toward the tint's hue. Each keeps its own
    lightness (times the tint's brightness), so the order dark to light never changes. The
    accent and the transparent key stay as they are."""
    if tint is None:
        return list(colors)
    out, hue = list(colors), luma(tint.rgb)
    for i in range(4):
        c = colors[i]
        level = luma(c) * tint.brightness
        target = [v * level / hue for v in tint.rgb]
        out[i] = tuple(round(min(255.0, max(0.0, (1 - tint.strength) * c[k] * tint.brightness
                                             + tint.strength * min(255.0, target[k])))) for k in range(3))
    return out


def _read(art_id: str) -> pygame.Surface | None:
    if art_id not in _files:
        try:
            _files[art_id] = pygame.image.load(str(path(art_id)))
        except (pygame.error, OSError, ValueError):  # missing, unreadable, or not an image
            _files[art_id] = None
    return _files[art_id]


def is_indexed(surface: pygame.Surface) -> bool:
    return surface.get_bitsize() == 8


def recolor(indexed: pygame.Surface, mood: str, tint: Tint | None = None) -> pygame.Surface:
    """An 8-bit surface in the mood's colors (leaning toward `tint`), as a 32-bit surface keyed on
    TRANSPARENT_RGB."""
    swapped = indexed.copy()
    swapped.set_palette(tinted(palette(mood), tint))  # only the first 6 entries change
    swapped.set_colorkey(None)          # copy index 5 as magenta, so the key below catches it
    out = pygame.Surface(indexed.get_size(), 0, 32)
    out.blit(swapped, (0, 0))
    out.set_colorkey(config.TRANSPARENT_RGB)
    return out


def _as_is(surface: pygame.Surface) -> pygame.Surface:
    if not surface.get_flags() & pygame.SRCALPHA:
        surface.set_colorkey(config.TRANSPARENT_RGB)
    return surface


def load(art_id: str, mood: str = "day", tint: Tint | None = None) -> pygame.Surface | None:
    """The art for `art_id` in `mood` (an indexed file leaning toward `tint`), or None if there is
    no usable file."""
    key = (art_id, mood, tint)
    if key not in _moods:
        raw = _read(art_id)
        if raw is None:
            _moods[key] = None
        elif is_indexed(raw):
            _moods[key] = recolor(raw, mood, tint)
        else:
            _moods[key] = _as_is(raw)
    return _moods[key]
