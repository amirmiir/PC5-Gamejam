"""The morning newspaper: the scenes whose speaker is "Periódico" (D1_NEWS, D2_NEWS, D3_NEWS).

The text comes from script.py and is parsed, never changed: the first «…» line is the headline,
the next «…» lines are the subhead, and a "[Foto: …]" line is the photo's caption. The sheet
follows my-docs/style-guide.md §3 (Newspaper, the V2 sheet); every offset is from its corner.
"""

from dataclasses import dataclass

import pygame

from game import dialogue
from game.fonts import Font
from game.uikit import ACCENT, INK, LIGHT, MID, SHADOW, contrast

SPEAKER = "Periódico"
MASTHEAD = "La Voz del Estado"   # the style guide's placeholder: not confirmed yet
DATELINE = "DÍA {day} · EDICIÓN DE LA MAÑANA"
PRICE = "UNA MONEDA"

SHEET = pygame.Rect(16, 60, 448, 268)
INSET = 12
WIDE = SHEET.w - 2 * INSET          # 424: the masthead, rules, dateline and headline
HEADLINE_Y, HEADLINE_LINES = 56, 2
PHOTO = pygame.Rect(INSET, 104, 160, 100)
CAPTION_Y = 207
COLUMN_X, COLUMN_W = 188, 248       # the right column: the subhead, then the greeked copy
DIVIDER_X = 180
COPY_BOTTOM = 256                   # the last greeked bar starts here
BAR_H, BAR_PITCH = 3, 6


@dataclass(frozen=True)
class Story:
    headline: str
    subhead: list[str]
    caption: str


@dataclass(frozen=True)
class Layout:
    headline_role: str        # "headline" (16 px), or "body" when it doesn't fit in 2 lines
    headline: list[str]
    subhead: list[str]
    caption: list[str]


def unquote(line: str) -> str:
    """The paper prints its own words: drop the «» the script puts around them."""
    if line.startswith("«") and line.endswith("»"):
        return line[1:-1].strip()
    return line


def caption_of(line: str) -> str:
    """"[Foto: un hombre…]" -> "Un hombre…": the bracketed line stands in for the photo."""
    inner = line[1:-1].strip()
    label, sep, rest = inner.partition(":")
    text = rest.strip() if sep and label.strip().lower() == "foto" else inner
    return text[:1].upper() + text[1:]


def parse(text: str) -> Story:
    quotes, caption = [], ""
    for line in (raw.strip() for raw in text.split("\n")):
        if line.startswith("[") and line.endswith("]"):
            caption = caption_of(line)
        elif line:
            quotes.append(unquote(line))
    return Story(quotes[0] if quotes else "", quotes[1:], caption)


def layout(story: Story, body: Font, headline: Font) -> Layout:
    role, lines = "headline", dialogue.wrap(story.headline, headline, WIDE)
    if len(lines) > HEADLINE_LINES:
        role, lines = "body", dialogue.wrap(story.headline, body, WIDE)
    subhead = [line for paragraph in story.subhead for line in dialogue.wrap(paragraph, body, COLUMN_W)]
    caption = dialogue.wrap(story.caption, body, PHOTO.w) if story.caption else []
    return Layout(role, lines, subhead, caption)


def masthead_color(p):
    """Accent where it reads on paper (4.5:1 or more), otherwise ink: day's brass does not."""
    return p[ACCENT] if contrast(p[ACCENT], p[LIGHT]) >= 4.5 else p[INK]


def bars(canvas, p, x: int, y: int, bottom: int, width: int) -> None:
    """Greeked copy: 3 px bars on a 6 px pitch, every fifth one a paragraph's short last line."""
    short = (0.7, 0.75, 0.6, 0.65)
    for i, top in enumerate(range(y, bottom + 1, BAR_PITCH)):
        w = round(width * short[i // 5 % len(short)]) if i % 5 == 4 else width
        canvas.fill(p[MID], (x, top, w, BAR_H))


def hatch(canvas, p, rect: pygame.Rect) -> None:
    """The photo's placeholder: mid, with shadow diagonals. No picture until the art exists."""
    canvas.fill(p[MID], rect)
    clip = canvas.get_clip()
    canvas.set_clip(rect)
    for x in range(rect.x - rect.h, rect.right, 8):
        pygame.draw.line(canvas, p[SHADOW], (x, rect.bottom - 1), (x + rect.h - 1, rect.y))
    canvas.set_clip(clip)


# `fonts` below is anything with .body, .headline and .masthead (game.fonts.Font): the TextUI.

def draw_sheet(canvas, p, fonts) -> None:
    """Paper, ink border, ink shadow at (+2,+2), and the masthead centered between the top and its rule."""
    canvas.fill(p[INK], SHEET.move(2, 2))
    canvas.fill(p[LIGHT], SHEET)
    pygame.draw.rect(canvas, p[INK], SHEET, 1)
    surf = fonts.masthead.render(MASTHEAD, masthead_color(p))
    ink = surf.get_bounding_rect()
    room_top, room_bottom = SHEET.y + 3, SHEET.y + 35
    y = room_top + (room_bottom - room_top - ink.h) // 2 - ink.y
    canvas.blit(surf, (SHEET.centerx - surf.get_width() // 2, y))


def draw_header(canvas, p, fonts, day: int) -> None:
    """The double rule, the dateline with the price, and the rule under them."""
    x, y = SHEET.x + INSET, SHEET.y
    canvas.fill(p[INK], (x, y + 35, WIDE, 2))
    canvas.fill(p[INK], (x, y + 38, WIDE, 1))
    fonts.body.draw(canvas, DATELINE.format(day=day), p[SHADOW], x, y + 41, 10)
    fonts.body.draw(canvas, PRICE, p[SHADOW], x + WIDE - fonts.body.width(PRICE), y + 41, 10)
    canvas.fill(p[INK], (x, y + 52, WIDE, 1))


def draw_headline(canvas, p, fonts, page: Layout) -> None:
    font = fonts.headline if page.headline_role == "headline" else fonts.body
    x, y = SHEET.x + INSET, SHEET.y + HEADLINE_Y
    for i, line in enumerate(page.headline):
        font.draw(canvas, line, p[INK], x, y + i * font.line)
    canvas.fill(p[INK], (x, SHEET.y + 98, WIDE, 1))


def draw_photo_column(canvas, p, fonts, page: Layout) -> None:
    """The left column: the photo frame, its caption, and greeked copy under them."""
    frame = PHOTO.move(SHEET.x, SHEET.y)
    canvas.fill(p[LIGHT], frame)
    pygame.draw.rect(canvas, p[INK], frame, 1)
    hatch(canvas, p, frame.inflate(-4, -4))
    y = SHEET.y + CAPTION_Y
    for line in page.caption:
        fonts.body.draw(canvas, line, p[SHADOW], frame.x, y, 11)
        y += 11
    top = y + 3 if page.caption else frame.bottom + 6
    bars(canvas, p, frame.x, top, SHEET.y + COPY_BOTTOM, PHOTO.w)


def draw_story_column(canvas, p, fonts, page: Layout) -> None:
    """The divider, then the right column: the subhead, its rule, and greeked copy."""
    canvas.fill(p[MID], (SHEET.x + DIVIDER_X, SHEET.y + PHOTO.y, 1, 158))
    x, y = SHEET.x + COLUMN_X, SHEET.y + PHOTO.y
    for line in page.subhead:
        fonts.body.draw(canvas, line, p[INK], x, y)
        y += fonts.body.line
    if page.subhead:
        canvas.fill(p[MID], (x, y + 4, COLUMN_W, 1))
        y += 10
    bars(canvas, p, x, y, SHEET.y + COPY_BOTTOM, COLUMN_W)


def draw(canvas, p, fonts, page: Layout, day: int) -> None:
    draw_sheet(canvas, p, fonts)
    draw_header(canvas, p, fonts, day)
    draw_headline(canvas, p, fonts, page)
    draw_photo_column(canvas, p, fonts, page)
    draw_story_column(canvas, p, fonts, page)
