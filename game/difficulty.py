"""The TITLE scene as a modal in two pages: the intro, then the choice of Normal or Duro
(my-docs/style-guide.md §3, "Difficulty modal"). From the Penpot boards "S1b · Selección de
dificultad · pág. 1 de 2" and "S1c · … pág. 2 de 2" (page "Stitch · Pantallas FIXER") ÷ 3.

The scene's text and options stay in script.py. Its 3 sentences page like any dialogue
(dialogue.beats, the story font, 2 lines a page: the "title" box in dialogue.BOXES), so page 1
holds the first two sentences and page 2 the last one with the options. main.py turns the pages
and picks the options as in any scene: this file only draws a page and says where the rows are.

Behind: the main menu's street, dimmed one step (game/mainmenu.py). The box keeps the dialogue
box's bottom (y 328) and grows upward with its page.
"""

import pygame

from game import config, mainmenu, uikit
from game.uikit import LIGHT

BOX_X, BOX_W, BOX_BOTTOM = 16, 448, 328
PAD = 14                       # from the box's edge to its text, on every side
ROW_H, ROW_PITCH = uikit.STORY_ROW_H, uikit.STORY_ROW_PITCH
ROW_GAP = 8                    # between the page's last line and the first row


def text_width() -> int:
    return BOX_W - 2 * PAD


def box_rect(lines: int, options: int, fonts) -> pygame.Rect:
    """The box holds the page's lines and rows, and grows upward from y 328."""
    height = 2 * PAD + lines * fonts.story.line
    if options:
        height += ROW_GAP + (options - 1) * ROW_PITCH + ROW_H
    return pygame.Rect(BOX_X, BOX_BOTTOM - height, BOX_W, height)


def rows(box: pygame.Rect, lines: int, options: int, fonts) -> list[pygame.Rect]:
    top = box.y + PAD + lines * fonts.story.line + ROW_GAP
    return [pygame.Rect(box.x + PAD, top + i * ROW_PITCH, text_width(), ROW_H) for i in range(options)]


def draw(canvas: pygame.Surface, fonts, mood: str, page: list[str], shown: list[str], labels: list[str],
         selected: int, show_rows: bool, show_cursor: bool) -> list[pygame.Rect]:
    """The dimmed street, the framed box with the page (`shown` is the part typed so far) and the
    last page's options once it has typed out, then the hint. The box has its full size from the
    first letter, so it never jumps. Returns the option rows on screen, for the mouse."""
    p = config.PALETTES[mood]
    mainmenu.draw_background(canvas, fonts, p, masthead=False)
    mainmenu.dim(canvas, p)
    box = box_rect(len(page), len(labels), fonts)
    uikit.frame(canvas, box, p, fill=False)  # transparent, like the dialogue box
    x, y = box.x + PAD, box.y + PAD
    for i, line in enumerate(shown):
        fonts.story.draw(canvas, line, p[LIGHT], x, y + i * fonts.story.line)
    if show_cursor:
        uikit.text_cursor(canvas, fonts.story, shown, x, y, p)
    row_rects = rows(box, len(page), len(labels), fonts) if show_rows else []
    for i, (row, label) in enumerate(zip(row_rects, labels)):
        uikit.story_row(canvas, fonts.story, row, i + 1, label, i == selected, p)
    uikit.hint(canvas, fonts.body, hint_parts(len(row_rects)), p, align="center")
    return row_rects


def hint_parts(options: int) -> list[tuple[str, bool]]:
    if options:
        return [(f"↑↓ + ENTER, 1–{options}", True), (" o clic para elegir", False)]
    return [("ENTER", True), (" o clic para continuar", False)]
