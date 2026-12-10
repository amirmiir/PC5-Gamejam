"""Placeholder art behind the text scenes, from the Penpot board "Estilo · V3 Diálogo".

Flat rectangles in palette indices, so every mood recolors them. The view behind the counter
(0,0 480×254) is the stage's; until game/stage.py is wired in, `shop` stands in for it.
The wide layout: a thin counter, and the dialogue box across the whole bench (no parts tray).
"""

import pygame

from game.uikit import INK, LIGHT, MID, SHADOW

VIEW = pygame.Rect(0, 0, 480, 254)        # what the stage draws: the street and the speaker's bust
COUNTER = pygame.Rect(0, 254, 480, 6)
BENCH_TOP = 260
PLANK_PITCH = 24                          # ink plank lines from y236

WINDOW = pygame.Rect(200, 68, 256, 96)
FENCE_POSTS = (214, 236, 258, 280, 372, 394, 416, 438)
GUARD_HUT = pygame.Rect(350, 121, 18, 40)


def shop(canvas, p) -> None:
    """The workshop wall with a ceiling shadow, and a window on the checkpoint's fence."""
    canvas.fill(p[SHADOW], VIEW)
    canvas.fill(p[INK], (0, 0, VIEW.w, 10))
    canvas.fill(p[INK], WINDOW)
    canvas.fill(p[LIGHT], WINDOW.inflate(-6, -6))
    canvas.fill(p[INK], (WINDOW.x, 112, WINDOW.w, 3))       # transom
    canvas.fill(p[INK], (326, WINDOW.y, 3, WINDOW.h))       # mullion
    for x in FENCE_POSTS:
        canvas.fill(p[SHADOW], (x, 139, 4, 22))
    canvas.fill(p[SHADOW], GUARD_HUT)
    canvas.fill(p[SHADOW], (WINDOW.x + 3, 143, WINDOW.w - 6, 1))  # wire


def planks(canvas, p, top: int) -> None:
    """Ink plank lines every 24 px, lined up with the bench's (y236, 260, …)."""
    first = 236 - (236 - top) // PLANK_PITCH * PLANK_PITCH
    for y in range(first, canvas.get_height(), PLANK_PITCH):
        canvas.fill(p[INK], (0, y, canvas.get_width(), 1))


def counter_and_bench(canvas, p) -> None:
    """The counter (light top edge, ink bottom edge) and the bench below it, in shadow."""
    canvas.fill(p[MID], COUNTER)
    canvas.fill(p[LIGHT], (COUNTER.x, COUNTER.y, COUNTER.w, 1))
    canvas.fill(p[INK], (COUNTER.x, COUNTER.bottom - 1, COUNTER.w, 1))
    canvas.fill(p[SHADOW], (0, BENCH_TOP, canvas.get_width(), canvas.get_height() - BENCH_TOP))
    planks(canvas, p, BENCH_TOP + 1)


def bench_only(canvas, p) -> None:
    """The whole screen is the bench: the newspaper lies on it."""
    canvas.fill(p[SHADOW])
    planks(canvas, p, 0)
