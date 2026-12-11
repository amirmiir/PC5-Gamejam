"""The main menu: what `uv run main.py` opens on (my-docs/style-guide.md §3, "Main menu").

    Comenzar             -> the TITLE scene (the difficulty modal, game/difficulty.py)
    Finales alcanzados   -> a page: the 7 endings as cards, reached ones named (game/progress.py)
    Créditos             -> a page: CREDITS_TEXT
    Ajustes              -> the options menu (main.py); closing it comes back here

It is a screen of the App (main.py), not a scene of flow.py: the game's flow and its tests don't
change. This file holds what the menu says and draws it; main.py handles the keys and clicks.

It follows the Penpot boards "S1 · Menú principal", "S2 / S2b · Finales alcanzados" and "S3 ·
Créditos" (page "Stitch · Pantallas FIXER") at a third of their 1440×1080 size, with their text
rule: everything the player reads or picks is in the story font; only plates, hints and small
labels ("FINAL 3 / 7") are in the body font. Behind: the code-drawn street (game/stage.py) in
night, empty; the pages dim it a step. The painted bg_street.png is too busy behind text.
"""

import pygame

from game import art, backdrop, config, progress, stage, uikit
from game.uikit import ACCENT, INK, LIGHT, MID, SHADOW

MENU, ENDINGS, CREDITS = "menu", "endings", "credits"  # the pages
START, SETTINGS = "start", "settings"                    # the items that leave the menu

ITEMS = (
    (START, "Comenzar"),
    (ENDINGS, "Finales alcanzados"),
    (CREDITS, "Créditos"),
    (SETTINGS, "Ajustes"),
)
HEADINGS = {ENDINGS: "Finales alcanzados", CREDITS: "Créditos"}
NO_ENDINGS = "Todavía no has alcanzado ningún final."

# The names on the "Finales alcanzados" cards, shown once an ending is reached. They are the V12d
# card's (Layouts Fixer): in the game the four losses are all "Perdiste". Only the name: a line
# about each ending doesn't fit a card in the story font.
ENDING_CARDS = {
    "win_marked": "Señalado",
    "win_dark": "A oscuras",
    "win_bitter": "A medias",
    "lose_caught": "Atrapado",
    "lose_family": "Familia",
    "lose_gov": "Gobierno",
    "lose_kin": "Familiares",
}
SECTIONS = (("Victorias", progress.WINS), ("Derrotas", progress.LOSSES))

# The credits, top to bottom: (role, lines). Sound: once files land in assets/audio/, add each
# one's author and license here too (assets/audio/README.md also asks for them in CREDITS.md).
CREDITS_TEXT = (
    ("Dirección artística & programación", ("Amir Canto Gamboa",)),
    ("Curso", ("Computación Gráfica - 2026-2",)),
    ("Fuentes", ("Tiny5 (SIL Open Font License)", "Jacquarda Bastarda 9 (SIL Open Font License)")),
    ("Hecho con", ("Python · pygame",)),
    ("Recursos adicionales", ("Baldur's Gate 3, Felvidek, Papers Please & Potion Craft",)),
)

MOOD = "night"                              # the TITLE scene's palette

# The menu (S1).
MASTHEAD = config.TITLE.upper()             # "FIXER" in blackletter, 52 px (2× the 26 px face: crisp)
MASTHEAD_POS = (12, 26)                     # the line box's top left: the letters span about x 16–272, y 40–88
BOX = pygame.Rect(16, 98, 199, 109)         # the menu's frame, under the masthead
ROWS_TOP, ROWS_X = 109, 29                  # the first row's top left; rows are 174 × 20, 22 apart
ROW_W = 174

# The pages (S2 / S2b / S3).
HEADING_POS = (16, 28)                      # the heading plate: 16 high, the body font in ink on accent
HEADING_H, HEADING_PAD, HEADING_GAP = 16, 6, 8   # height, side padding, gap before the counter
FRAME = pygame.Rect(16, 52, 448, 260)       # the page's frame, over the dimmed street
SECTION_X, SECTION_GAP = 28, 8              # "VICTORIAS" and its counter "1 / 3", story font
SECTION_Y = (72, 166)                       # the two sections' title lines
CARD_TOP = (94, 188)                        # their rows of cards
CARD_H, CARD_GAP = 60, 8                    # 3 cards 136 wide, then 4 cards 100 wide, from x 28 to 452
CARD_PAD = 6                                # inside a card: "FINAL n / 7" (body) at +6, the name at +16
CARD_NAME_Y = 16
DASH = (10, 2)                              # the mark of an ending not reached yet, at the card's center
EMPTY_Y = 277                               # "Todavía no has alcanzado ningún final.", centered
CREDIT_GAP = 8                              # after a credits section, on top of the story line (18)
DIM = ((1, 0), (2, 1), (3, 2), (ACCENT, 1))  # one step darker, in this order so nothing moves twice

_streets: dict[str, pygame.Surface] = {}


def street(mood: str = MOOD) -> pygame.Surface:
    """The code-drawn street of game/stage.py in `mood`, empty, with its props. Cached."""
    if mood not in _streets:
        p = config.PALETTES[mood]
        surface = pygame.Surface(stage.STAGE_RECT.size)
        surface.fill(p[SHADOW])
        for layer in stage.street_index():
            surface.blit(art.recolor(layer, mood), (0, 0))
        for prop in sorted(stage.street_props(), key=lambda prop: (sum(prop.tile), prop.tile[0])):
            x, y = stage.to_screen(*prop.tile)
            surface.blit(art.recolor(prop.surface, mood), (round(x) - prop.anchor[0], round(y) - prop.anchor[1]))
        _streets[mood] = surface
    return _streets[mood]


def rows() -> list[pygame.Rect]:
    """The four menu rows."""
    return [pygame.Rect(ROWS_X, ROWS_TOP + i * uikit.STORY_ROW_PITCH, ROW_W, uikit.STORY_ROW_H)
            for i in range(len(ITEMS))]


def draw_background(canvas: pygame.Surface, fonts, p, masthead: bool = True) -> None:
    """The street, the counter and the bench, and on the menu the masthead: light with an ink
    outline, over the street."""
    if config.BACKDROP == "black":
        canvas.fill(config.BLACK)
    else:
        canvas.blit(street(MOOD), stage.STAGE_RECT.topleft)
        backdrop.counter_and_bench(canvas, p)
    if masthead:
        x, y = MASTHEAD_POS
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            fonts.masthead_large.draw(canvas, MASTHEAD, p[INK], x + dx, y + dy)
        fonts.masthead_large.draw(canvas, MASTHEAD, p[LIGHT], x, y)


def dim(canvas: pygame.Surface, p) -> None:
    """Every palette index one step darker (no alpha: the page stays in the 5 colors)."""
    pixels = pygame.PixelArray(canvas)
    for old, new in DIM:
        pixels.replace(p[old], p[new])
    del pixels


def draw_menu(canvas: pygame.Surface, fonts, selected: int, p) -> list[pygame.Rect]:
    uikit.frame(canvas, BOX, p)
    row_rects = rows()
    for i, (row, (_, label)) in enumerate(zip(row_rects, ITEMS)):
        uikit.story_row(canvas, fonts.story, row, i + 1, label, i == selected, p)
    return row_rects


# The pages.

def heading(canvas: pygame.Surface, fonts, text: str, count: str, p) -> pygame.Rect:
    """The accent plate above the frame: the page's name, and a counter after it if any."""
    width = fonts.body.width(text) + (HEADING_GAP + fonts.body.width(count) if count else 0)
    rect = pygame.Rect(HEADING_POS, (width + 2 * HEADING_PAD, HEADING_H))
    canvas.fill(p[ACCENT], rect)
    on = p[uikit.on_accent(p)]
    x = fonts.body.draw(canvas, text, on, rect.x + HEADING_PAD, rect.y, HEADING_H) + rect.x + HEADING_PAD
    if count:
        fonts.body.draw(canvas, count, on, x + HEADING_GAP, rect.y, HEADING_H)
    return rect


def count(reached: dict[str, int], endings) -> str:
    return f"{sum(1 for end in endings if end in reached)} / {len(endings)}"


def cards() -> list[tuple[str, pygame.Rect]]:
    """(ending, rect) for the 7 cards in page order: each section's cards share its row evenly."""
    out = []
    for (_, endings), top in zip(SECTIONS, CARD_TOP):
        inner = FRAME.w - 2 * (SECTION_X - FRAME.x)
        width = (inner - CARD_GAP * (len(endings) - 1)) // len(endings)
        out += [(end, pygame.Rect(SECTION_X + i * (width + CARD_GAP), top, width, CARD_H))
                for i, end in enumerate(endings)]
    return out


def draw_card(canvas: pygame.Surface, fonts, number: int, ending: str, rect: pygame.Rect,
              reached: dict[str, int], p) -> None:
    """A reached ending: light border, its number in accent, its name in light. One not reached
    yet: a mid border, its number in mid, and a dash."""
    got = ending in reached
    pygame.draw.rect(canvas, p[LIGHT if got else MID], rect, 1)
    x = rect.x + CARD_PAD
    fonts.body.draw(canvas, f"FINAL {number} / {len(progress.ENDINGS)}", p[ACCENT if got else MID], x, rect.y + 6)
    if got:
        fonts.story.draw(canvas, ENDING_CARDS[ending], p[LIGHT], x, rect.y + CARD_NAME_Y)
    else:
        canvas.fill(p[MID], (rect.centerx - DASH[0] // 2, rect.centery, *DASH))


def draw_endings(canvas: pygame.Surface, fonts, reached: dict[str, int], p) -> None:
    for (title, endings), y in zip(SECTIONS, SECTION_Y):
        width = fonts.story.draw(canvas, title.upper(), p[ACCENT], SECTION_X, y)
        fonts.story.draw(canvas, count(reached, endings), p[MID], SECTION_X + width + SECTION_GAP, y)
    for number, (ending, rect) in enumerate(cards(), start=1):
        draw_card(canvas, fonts, number, ending, rect, reached, p)
    if not any(end in reached for end in progress.ENDINGS):
        fonts.story.draw(canvas, NO_ENDINGS, p[MID], FRAME.centerx - fonts.story.width(NO_ENDINGS) // 2, EMPTY_Y)


def credit_lines(fonts) -> list[tuple[str, int, int]]:
    """(text, palette index, y) for each credit line: the role in accent, its lines in light,
    a story line apart, 8 px more after a section, the whole block centered in the frame."""
    out, y = [], 0
    for role, lines in CREDITS_TEXT:
        for text, index in ((role.upper(), ACCENT), *((line, LIGHT) for line in lines)):
            out.append((text, index, y))
            y += fonts.story.line
        y += CREDIT_GAP
    top = FRAME.centery - (y - CREDIT_GAP) // 2
    return [(text, index, top + dy) for text, index, dy in out]


def draw_credits(canvas: pygame.Surface, fonts, p) -> None:
    for text, index, y in credit_lines(fonts):
        fonts.story.draw(canvas, text, p[index], FRAME.centerx - fonts.story.width(text) // 2, y)


def draw_page(canvas: pygame.Surface, fonts, page: str, reached: dict[str, int], p) -> pygame.Rect:
    """The dimmed street, the heading plate and the frame, then the page's own content."""
    dim(canvas, p)
    heading(canvas, fonts, HEADINGS[page].upper(), count(reached, progress.ENDINGS) if page == ENDINGS else "", p)
    uikit.frame(canvas, FRAME, p)
    if page == ENDINGS:
        draw_endings(canvas, fonts, reached, p)
    else:
        draw_credits(canvas, fonts, p)
    return FRAME


def hint_parts(page: str) -> list[tuple[str, bool]]:
    if page == MENU:
        return [(f"↑↓ + ENTER, 1–{len(ITEMS)}", True), (" o clic para elegir", False)]
    if page == CREDITS:
        return [("ESC", True), (" o clic para volver", False)]
    return [("ESC", True), (" o clic afuera para volver", False)]


def draw(canvas: pygame.Surface, fonts, page: str, selected: int,
         reached: dict[str, int] | None = None) -> tuple[list[pygame.Rect], pygame.Rect]:
    """The menu or one of its pages. `fonts` is anything with .body, .story and .masthead_large
    (the TextUI); `reached` is game/progress.py's {ending: times}. Returns (the option rows, for
    hover and clicks; the frame on screen)."""
    p = config.PALETTES[MOOD]
    draw_background(canvas, fonts, p, masthead=page == MENU)
    if page == MENU:
        row_rects, frame = draw_menu(canvas, fonts, selected, p), BOX
    else:
        row_rects, frame = [], draw_page(canvas, fonts, page, reached or {}, p)
    uikit.hint(canvas, fonts.body, hint_parts(page), p, align="center" if page == CREDITS else "left")
    return row_rects, frame
