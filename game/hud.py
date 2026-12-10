"""The HUD of the text scenes as the chips of "Estilo · V3 Diálogo" (style guide §3, HUD):
ink chips with a shadow border at y16, and the rumor line at y44. It shows what the old HUD
showed: coins, coal, family and the clock (an icon and the value), the three voices (their
names, until the faces exist) and the rumor.
"""

from dataclasses import dataclass

import pygame

from game.fonts import Font
from game.uikit import ACCENT, INK, LIGHT, MID, SHADOW, on_accent, plate

COINS = pygame.Rect(16, 16, 52, 24)
COAL = pygame.Rect(72, 16, 52, 24)
FAMILY = pygame.Rect(128, 16, 80, 24)
CLOCK = pygame.Rect(212, 16, 96, 24)
VOICE_X, VOICE_W = (312, 364, 416), 48
RUMOR = pygame.Rect(16, 44, 448, 12)
TEXT_X = 21  # a chip's value, after its 12×12 icon at (+5,+6)


@dataclass(frozen=True)
class Info:
    coins: int
    coal: int
    family: str               # enferma, grave or crítica
    clock: str                # "Día 2 · 15:00", or "" when the scene has none
    voices: list[str]         # names of the voices against you, in the order they spoke
    rumor: str | None = None  # the sentence on the rumor line, when the scene shows it
    said: bool = False        # True: "SE DICE" (people say it); False: "LA VERDAD"


def chip(canvas, font: Font, rect: pygame.Rect, text: str, p, border: int = SHADOW, fill: int = INK,
         color: int = LIGHT) -> None:
    canvas.fill(p[fill], rect)
    pygame.draw.rect(canvas, p[border], rect, 1)
    font.draw(canvas, text, p[color], rect.x + TEXT_X, rect.y, rect.h)


# Icons, from the Penpot chips: indices 0–3 only, the accent is kept for states.

def coin_icon(canvas, x: int, y: int, p, color: int = LIGHT) -> None:
    pygame.draw.ellipse(canvas, p[color], (x + 6, y + 7, 10, 10))
    canvas.fill(p[MID], (x + 10, y + 9, 2, 6))


def coal_icon(canvas, x: int, y: int, p, color: int = LIGHT) -> None:
    canvas.fill(p[MID], (x + 6, y + 12, 10, 5))
    canvas.fill(p[MID], (x + 8, y + 9, 6, 3))
    canvas.fill(p[color], (x + 9, y + 10, 2, 1))
    canvas.fill(p[INK], (x + 11, y + 13, 1, 3))


def family_icon(canvas, x: int, y: int, p, color: int = LIGHT) -> None:
    for rect in ((6, 6, 3, 3), (5, 10, 5, 8), (13, 10, 3, 3), (12, 14, 5, 4)):  # a parent and the girl
        canvas.fill(p[color], (x + rect[0], y + rect[1], rect[2], rect[3]))


def clock_icon(canvas, x: int, y: int, p, color: int = LIGHT) -> None:
    pygame.draw.ellipse(canvas, p[color], (x + 5, y + 6, 12, 12), 1)
    canvas.fill(p[color], (x + 11, y + 9, 1, 4))
    canvas.fill(p[color], (x + 11, y + 12, 3, 1))


def family_chip(canvas, font: Font, status: str, p) -> None:
    """enferma (the start: she is already sick): light text; grave: an accent border; crítica: an accent plate."""
    if status == "crítica":
        on = on_accent(p)
        chip(canvas, font, FAMILY, status, p, border=ACCENT, fill=ACCENT, color=on)
        family_icon(canvas, FAMILY.x, FAMILY.y, p, on)
    else:
        chip(canvas, font, FAMILY, status, p, border=ACCENT if status == "grave" else SHADOW)
        family_icon(canvas, FAMILY.x, FAMILY.y, p)


def voice_chips(canvas, font: Font, voices: list[str], p) -> None:
    """Three slots that fill in order with whoever speaks against you."""
    for i, x in enumerate(VOICE_X):
        rect = pygame.Rect(x, COINS.y, VOICE_W, COINS.h)
        if i < len(voices):
            canvas.fill(p[ACCENT], rect)
            name = voices[i]
            font.draw(canvas, name, p[on_accent(p)], rect.centerx - font.width(name) // 2, rect.y, rect.h)
        else:  # empty: a hollow balloon, nobody has spoken yet
            canvas.fill(p[INK], rect)
            pygame.draw.rect(canvas, p[SHADOW], rect, 1)
            pygame.draw.rect(canvas, p[MID], (x + 26, rect.y + 5, 18, 11), 1)
            canvas.fill(p[MID], (x + 24, rect.y + 13, 3, 1))


def rumor_line(canvas, font: Font, sentence: str, said: bool, p) -> None:
    canvas.fill(p[INK], RUMOR)
    if said:
        x = plate(canvas, font, "SE DICE", RUMOR.x + 1, RUMOR.y + 1, p, height=10, pad=3).right + 4
    else:
        x = RUMOR.x + 4 + font.draw(canvas, "LA VERDAD", p[MID], RUMOR.x + 4, RUMOR.y + 1, 10) + 4
    font.draw(canvas, f"«{sentence}»", p[LIGHT], x, RUMOR.y + 1, 10)


def draw(canvas, font: Font, info: Info, p) -> None:
    chip(canvas, font, COINS, str(info.coins), p)
    coin_icon(canvas, COINS.x, COINS.y, p)
    chip(canvas, font, COAL, str(info.coal), p)
    coal_icon(canvas, COAL.x, COAL.y, p)
    family_chip(canvas, font, info.family, p)
    if info.clock:
        chip(canvas, font, CLOCK, info.clock, p)
        clock_icon(canvas, CLOCK.x, CLOCK.y, p)
    voice_chips(canvas, font, info.voices, p)
    if info.rumor is not None:
        rumor_line(canvas, font, info.rumor, info.said, p)
