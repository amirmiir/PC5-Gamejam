"""Screen transitions: cover the screen with ink, switch what's behind it, uncover it.

    fade = Fade(on_covered=lambda: app.enter("D1_NEWS"))   # 0.4 s out, 0.2 s held, 0.4 s back in
    fade.update(dt)                                          # every frame, with the frame's seconds
    fade.draw(canvas, ink)                                   # after the scene, before dev overlays
    if fade.done: ...

Other shapes of the same effect:
    Fade(out=0, hold=0, back=0.6)        # only a fade in (on_covered runs on the first update)
    Fade(out=0.3, hold=0.5, back=0.3)    # a slower beat between two days

The cover is an ordered (Bayer 4×4) dither of the ink, not alpha: every pixel is either the
scene's own or ink, so the screen stays in the palette (my-docs/style-guide.md §4: no alpha
blending), and it reads like the print grain the art already has. Time comes from dt only, so the
fade lasts the same at 60 or 144 fps.
"""

from dataclasses import dataclass
from typing import Callable

import pygame

from game import config

BAYER = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))
LEVELS = 16  # 0 = clear, 16 = all ink

_masks: dict[tuple, pygame.Surface] = {}


@dataclass
class Fade:
    out: float = 0.4    # seconds from clear to covered
    hold: float = 0.2   # seconds fully covered
    back: float = 0.4   # seconds from covered to clear
    on_covered: Callable[[], None] | None = None  # runs once, when the screen is first all ink
    t: float = 0.0
    covered_once: bool = False

    @property
    def length(self) -> float:
        return self.out + self.hold + self.back

    @property
    def done(self) -> bool:
        return self.t >= self.length

    def update(self, dt: float) -> None:
        """Advance by dt seconds. A long frame that jumps past the covered moment still runs
        on_covered, once."""
        self.t += max(dt, 0.0)
        if not self.covered_once and self.t >= self.out:
            self.covered_once = True
            if self.on_covered:
                self.on_covered()

    def cover(self) -> float:
        """How much of the screen is ink, 0 to 1."""
        if self.t < self.out:
            return self.t / self.out
        if self.t < self.out + self.hold:
            return 1.0
        if self.back <= 0:
            return 0.0
        return max(0.0, 1.0 - (self.t - self.out - self.hold) / self.back)

    def draw(self, canvas: pygame.Surface, ink) -> None:
        level = round(self.cover() * LEVELS)
        if level >= LEVELS:
            canvas.fill(ink)
        elif level > 0:
            canvas.blit(mask(tuple(ink)[:3], level, canvas.get_size()), (0, 0))


def mask(ink: tuple[int, int, int], level: int, size: tuple[int, int]) -> pygame.Surface:
    """The ink at `level` of 16: a pixel is ink where the Bayer threshold is under the level,
    see-through elsewhere. Built once per ink, level and size."""
    key = (ink, level, size)
    if key not in _masks:
        clear = config.TRANSPARENT_RGB
        tile = pygame.Surface((4, 4))
        tile.fill(clear)
        for y, row in enumerate(BAYER):
            for x, threshold in enumerate(row):
                if threshold < level:
                    tile.set_at((x, y), ink)
        strip = pygame.Surface((size[0], 4))
        for x in range(0, size[0], 4):
            strip.blit(tile, (x, 0))
        surface = pygame.Surface(size)
        for y in range(0, size[1], 4):
            surface.blit(strip, (0, y))
        surface.set_colorkey(clear)
        _masks[key] = surface
    return _masks[key]
