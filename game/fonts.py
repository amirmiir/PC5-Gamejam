"""The game's fonts, chosen in one place (my-docs/style-guide.md §2).

Option A, as in the Penpot mockups: Tiny5 for body, UI and headlines, Jacquarda Bastarda 9
for the masthead. The story text in the dialogue boxes is Tiny5 at twice the body size.
Option B is Pixel Operator (CC0): copy its files into assets/font/ (see assets/font/README.md)
and set CHOICE = "B".

Text is always rendered with antialias off, at these sizes only, and never scaled.
"""

from dataclasses import dataclass
from pathlib import Path

import pygame

FONT_DIR = Path(__file__).resolve().parent.parent / "assets" / "font"


@dataclass(frozen=True)
class Face:
    file: str
    size: int
    line: int  # line height in px


OPTIONS = {
    "A": {
        "body": Face("Tiny5-Regular.ttf", 8, 11),
        "story": Face("Tiny5-Regular.ttf", 16, 18),
        "headline": Face("Tiny5-Regular.ttf", 16, 19),
        "masthead": Face("JacquardaBastarda9-Regular.ttf", 26, 31),
        "masthead_large": Face("JacquardaBastarda9-Regular.ttf", 52, 62),  # 2× 26: still crisp
    },
    "B": {
        "body": Face("PixelOperator8.ttf", 8, 11),
        "story": Face("PixelOperator.ttf", 16, 18),
        "headline": Face("PixelOperator-Bold.ttf", 16, 16),
        "masthead": Face("JacquardaBastarda9-Regular.ttf", 26, 31),
        "masthead_large": Face("JacquardaBastarda9-Regular.ttf", 52, 62),  # 2× 26: still crisp
    },
}
CHOICE = "A"  # the one line to change for option B
CACHE_SIZE = 2048  # rendered strings kept per font


class Font:
    """A pixel font at one size: renders without antialias, on a steady baseline."""

    def __init__(self, face: Face):
        self.path = FONT_DIR / face.file
        self.font = pygame.font.Font(self.path, face.size)
        self.line = face.line
        self._rise: dict[str, int] = {}
        self._surfaces: dict[tuple, pygame.Surface] = {}

    def width(self, text: str) -> int:
        return self.font.size(text)[0]

    def rise(self, text: str) -> int:
        """How far SDL_ttf pushes the baseline down for this text: accented capitals poke above
        the ascent, and the rendered surface grows at the top by that much."""
        if text not in self._rise:
            tops = [m[3] for m in self.font.metrics(text) if m]
            self._rise[text] = max(0, max(tops, default=0) - self.font.get_ascent())
        return self._rise[text]

    def render(self, text: str, color) -> pygame.Surface:
        """Antialias off. Cached: the same few strings are drawn every frame, and this
        font file renders slowly (about 0.15 ms a string)."""
        key = (text, tuple(color))
        if key not in self._surfaces:
            if len(self._surfaces) >= CACHE_SIZE:
                self._surfaces.clear()
            self._surfaces[key] = self.font.render(text, False, color)
        return self._surfaces[key]

    def draw(self, canvas: pygame.Surface, text: str, color, x: int, y: int, line: int | None = None) -> int:
        """Draw `text` in a line box `line` px high (the font's own by default) whose top is y.
        Returns the drawn width."""
        if not text:
            return 0
        surf = self.render(text, color)
        top = y + ((line or self.line) - self.font.get_height() + 1) // 2 - self.rise(text)
        canvas.blit(surf, (x, top))
        return surf.get_width()


def load(role: str) -> Font:
    """The font for a role: "body", "story" (the dialogue boxes' text), "headline" or "masthead"."""
    return Font(OPTIONS[CHOICE][role])
