"""Drawing pieces shared by the text scenes (my-docs/style-guide.md §3).

Colors are palette indices, so a palette swap restyles the UI with the art.
A palette here is a list of RGB tuples from config.PALETTES.
"""

import pygame

from game.fonts import Font

INK, SHADOW, MID, LIGHT, ACCENT = range(5)

ROW_H = 12          # an option row
STRIP = pygame.Rect(16, 332, 448, 12)  # the hint strip
CLIENT_STRIP = pygame.Rect(16, 60, 448, 24)  # a minigame's client strip, under the HUD
CLIENT_PAD = 6      # the speaker plate's inset, and the gap between it and the line
OBJECTIVE_RIGHT = 462  # the objective plate's right edge


def luminance(rgb) -> float:
    def channel(c):
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (channel(c) for c in rgb[:3])
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b) -> float:
    """The WCAG 2 contrast ratio of two colors."""
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def on_accent(p) -> int:
    """The text index on an accent fill: ink where the accent is a light (day, night),
    light where it is an ink (consequence)."""
    return INK if contrast(p[INK], p[ACCENT]) >= contrast(p[LIGHT], p[ACCENT]) else LIGHT


def frame(canvas: pygame.Surface, rect: pygame.Rect, p, fill: bool = True) -> None:
    """The 9-slice dialogue frame, drawn in code: ink ring, steel ring, bevel (light on top and
    left, shadow on bottom and right), ink inside, and four 2×2 rivets 5 px in. With fill=False
    the inside is left as it is (the transparent text boxes): only the rings and the rivets."""
    pygame.draw.rect(canvas, p[INK], rect, 1)
    pygame.draw.rect(canvas, p[MID], rect.inflate(-2, -2), 1)
    bevel = rect.inflate(-4, -4)
    pygame.draw.rect(canvas, p[SHADOW], bevel, 1)
    canvas.fill(p[LIGHT], (bevel.x, bevel.y, bevel.w - 1, 1))
    canvas.fill(p[LIGHT], (bevel.x, bevel.y, 1, bevel.h - 1))
    if fill:
        canvas.fill(p[INK], rect.inflate(-6, -6))
    for x in (rect.x + 5, rect.right - 7):
        for y in (rect.y + 5, rect.bottom - 7):
            canvas.fill(p[MID], (x, y, 2, 2))


def plate(canvas, font: Font, text: str, x: int, y: int, p, height: int = 11, pad: int = 4) -> pygame.Rect:
    """An accent plate with its text in the on-accent index (the name plate, "SE DICE")."""
    rect = pygame.Rect(x, y, font.width(text) + 2 * pad, height)
    canvas.fill(p[ACCENT], rect)
    font.draw(canvas, text, p[on_accent(p)], x + pad, y, height)
    return rect


def page_arrow(canvas, box: pygame.Rect, p) -> None:
    """▼ 5×3 at the box's bottom right: there is more. Accent where the accent is a light."""
    color = p[ACCENT] if on_accent(p) == INK else p[LIGHT]
    x, y = box.right - 16, box.bottom - 9
    for i, width in enumerate((5, 3, 1)):
        canvas.fill(color, (x + i, y + i, width, 1))


def marker(canvas, color, x: int, y: int) -> None:
    """▸ 3×5, the selected row's mark."""
    for i, height in enumerate((5, 3, 1)):
        canvas.fill(color, (x + i, y + i, 1, height))


def label_offset(font: Font, count: int) -> int:
    """Where the labels start in their rows: +22, or past the widest "N ·" when N has two digits."""
    return max(22, 10 + font.width(f"{count} ·") + 4)


def option_row(canvas, font: Font, row: pygame.Rect, number: int, label: str, chosen: bool, p,
               label_x: int = 22) -> None:
    """Normal: "N ·" in mid, the label in light. Chosen (or hovered): accent fill, ▸ and text in ON."""
    if chosen:
        canvas.fill(p[ACCENT], row)
        on = p[on_accent(p)]
        marker(canvas, on, row.x + 3, row.y + 3)
        number_color = label_color = on
    else:
        number_color, label_color = p[MID], p[LIGHT]
    font.draw(canvas, f"{number} ·", number_color, row.x + 10, row.y, ROW_H)
    font.draw(canvas, label, label_color, row.x + label_x, row.y, ROW_H)


def hint(canvas, font: Font, parts: list[tuple[str, bool]], p, align: str = "left") -> None:
    """The hint strip: (text, is_key) parts; the keys in light, the rest in mid. `align` is left,
    center or right (4 px in from the strip's ends)."""
    canvas.fill(p[INK], STRIP)
    width = sum(font.width(text) for text, _ in parts)
    x = {"left": STRIP.x + 4, "center": STRIP.centerx - width // 2, "right": STRIP.right - 4 - width}[align]
    for text, key in parts:
        x += font.draw(canvas, text, p[LIGHT] if key else p[MID], x, STRIP.y, STRIP.h)


BAR = pygame.Rect(0, 347, 480, 13)  # the bottom bar of the Penpot boards M3a / M3b
BAR_TEXT = (8, 350, 8)              # its text: x, y and line height


def bar(canvas, font: Font, parts: list[tuple[str, bool]], p, right: str | None = None,
        right_index: int = MID) -> None:
    """The boards' bottom bar (M3a, M3b): ink, a 1 px shadow line on top, the text 8 high at
    (8, 350). Parts are (text, is_key): a key on an accent plate in the on-accent index, the rest
    in light. `right` is a label 8 px in from the right end, in `right_index`."""
    canvas.fill(p[INK], BAR)
    canvas.fill(p[SHADOW], (BAR.x, BAR.y, BAR.w, 1))
    x, y, h = BAR_TEXT
    for text, key in parts:
        if key:
            x = plate(canvas, font, text, x, y, p, height=h, pad=1).right + 2
        else:
            x += font.draw(canvas, text, p[LIGHT], x, y, h)
    if right:
        font.draw(canvas, right, p[right_index], BAR.right - 8 - font.width(right), y, h)


# The Penpot boards' text rule (2026-12-11): every row the player picks is in the story font,
# 20 high and 22 apart; only plates, hints and small labels stay in the body font.

STORY_ROW_H, STORY_ROW_PITCH = 20, 22
STORY_MARKER_X, STORY_TEXT_X = 6, 18      # inside a row: the ▸, then "1 · label"
CURSOR = (8, 14)                          # the blinking block after a page's last letter
CURSOR_GAP, CURSOR_DROP = 4, 2


def story_row(canvas, font: Font, row: pygame.Rect, number: int, label: str, chosen: bool, p) -> None:
    """Chosen (keys or hover): accent fill, ▸ and "N · label" in ON. Otherwise "N ·" in mid and
    the label in light."""
    lead = f"{number} · "
    x = row.x + STORY_TEXT_X
    if chosen:
        canvas.fill(p[ACCENT], row)
        on = p[on_accent(p)]
        font.draw(canvas, "▸", on, row.x + STORY_MARKER_X, row.y, row.h)
        font.draw(canvas, lead + label, on, x, row.y, row.h)
        return
    x += font.draw(canvas, lead, p[MID], x, row.y, row.h)
    font.draw(canvas, label, p[LIGHT], x, row.y, row.h)


def text_cursor(canvas, font: Font, lines: list[str], x: int, y: int, p) -> None:
    """The accent block right after the last letter shown (lines drawn from (x, y), font.line apart):
    the page goes on. It replaces the ▼ page arrow."""
    if lines:
        last = len(lines) - 1
        canvas.fill(p[ACCENT], (x + font.width(lines[last]) + CURSOR_GAP, y + last * font.line + CURSOR_DROP,
                                *CURSOR))


def tag(canvas, font: Font, text: str, x: int, y: int, p, height: int = 11, pad: int = 4) -> pygame.Rect:
    """A quiet label on a box's top edge, for a place or a moment ("Taller", "Decisión"): shadow
    fill, 1 px mid border, light text. Never the accent: it must not read as a speaker's name."""
    rect = pygame.Rect(x, y, font.width(text) + 2 * pad, height)
    canvas.fill(p[MID], rect)
    canvas.fill(p[SHADOW], rect.inflate(-2, -2))
    font.draw(canvas, text, p[LIGHT], x + pad, y, height)
    return rect


def client_width(font: Font, speaker: str, line: str) -> int:
    """How far the client strip's speaker plate and line reach from the strip's left edge."""
    return CLIENT_PAD + font.width(speaker.upper()) + 8 + CLIENT_PAD + font.width(line)


def client_strip(canvas, font: Font, p, reaction: tuple[str, str] | None = None,
                 objective: str | None = None) -> pygame.Rect | None:
    """The minigame's client strip (style guide §3), or nothing when it has nothing to show.
    Ink fill with a 1 px shadow border, like the HUD chips. `reaction` is (speaker, line) from
    script.reaction: the speaker on an accent name plate, uppercase as on the dialogue box, then
    the line in light, 6 px after it, one row. `objective` is a quiet tag (not the accent: it
    isn't a speaker) whose right edge is at x 462, for what the player makes and for whom."""
    if reaction is None and objective is None:
        return None
    s = CLIENT_STRIP
    canvas.fill(p[INK], s)
    pygame.draw.rect(canvas, p[SHADOW], s, 1)
    y = s.y + (s.h - 11) // 2
    if reaction is not None:
        speaker, line = reaction
        name = plate(canvas, font, speaker.upper(), s.x + CLIENT_PAD, y, p)
        font.draw(canvas, line, p[LIGHT], name.right + CLIENT_PAD, y, 11)
    if objective is not None:
        tag(canvas, font, objective, OBJECTIVE_RIGHT - font.width(objective) - 8, y, p)
    return s
