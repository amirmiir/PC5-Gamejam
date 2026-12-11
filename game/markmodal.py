"""The mark modal (Penpot M3a): the rebel holds up a note with the run's mark, once, in D2_REBEL.

Over the dimmed dialogue: a paper modal with "LA MARCA" and "INSPECCIÓN", a dark card with a
gloved hand holding the note, and his words in an ink band. SPACE, ENTER or a click memorizes
it and the dialogue goes on (main.App.close_mark_modal). The mark is the run's real one
(minigames/mark.Note.strokes), the same strokes the mark minigame engraves on one of its plates.
Coordinates are the board's ÷ 3.
"""

import pygame

from game import script, uikit
from game.uikit import ACCENT, INK, LIGHT, MID, SHADOW

SCENE = "D2_REBEL"  # the page of it that holds script.MARK_CUE opens the modal
SHADE = (110, 110, 110)  # what's behind is multiplied by this, as inside the dialogue box (textui.BOX_SHADE)
MODAL = pygame.Rect(123, 127, 234, 180)   # shadow fill, 1 px ink border
INNER = pygame.Rect(125, 129, 230, 176)   # mid fill, light bevel top-left, shadow bottom-right
LABEL_Y = 138                             # "LA MARCA" at x 134 (accent), "INSPECCIÓN" right edge 346 (ink)
CARD = pygame.Rect(180, 156, 120, 100)    # ink: the hand and the note
NOTE_GLYPH = pygame.Rect(226, 187, 40, 40)  # the mark, inside the note's paper (215,171 62×72)
QUOTE = pygame.Rect(134, 264, 212, 32)    # ink band with his words, story font
# The gloved hand and the note, from the board (x, y, w, h, palette index), drawn in order.
HAND = [
    (187, 223, 24, 32, SHADOW), (187, 223, 24, 3, MID), (208, 223, 3, 32, INK),
    (203, 211, 18, 26, SHADOW), (203, 211, 3, 26, INK), (206, 208, 12, 3, MID),
    (215, 171, 62, 72, LIGHT),                                    # the paper
    *[(265, 231 + i, 12 - i, 1, MID) for i in range(12)],         # the folded corner, mid
    *[(277 - i, 231 + i, i, 1, INK) for i in range(1, 12)],       # and what's behind it, ink
    (214, 170, 64, 2, INK), (214, 170, 2, 74, INK), (276, 170, 2, 62, INK), (214, 242, 52, 2, INK),
    (265, 231, 12, 2, INK), (265, 231, 2, 12, INK),               # the paper's edge and the fold
    (209, 191, 12, 7, SHADOW), (209, 191, 12, 2, MID),            # three fingers over its edge
    (209, 202, 14, 7, SHADOW), (209, 202, 14, 2, MID),
    (209, 213, 12, 7, SHADOW), (209, 213, 12, 2, MID),
]
QUOTE_TEXT = f"«{script.MARK_CUE}: no te la dejo.»"
HINT = [("[ESPACIO]", True), ("Memorizar", False)]


def draw(canvas: pygame.Surface, ui, p, strokes) -> None:
    """The modal over whatever is on the canvas (the dialogue), in palette `p`."""
    canvas.fill(p[INK], uikit.STRIP)  # the dialogue's "ENTER o clic para continuar": the bar says it now
    canvas.fill(SHADE, special_flags=pygame.BLEND_RGB_MULT)
    canvas.fill(p[SHADOW], MODAL)
    pygame.draw.rect(canvas, p[INK], MODAL, 1)
    canvas.fill(p[MID], INNER)
    canvas.fill(p[LIGHT], (INNER.x, INNER.y, INNER.w, 1))
    canvas.fill(p[LIGHT], (INNER.x, INNER.y, 1, INNER.h))
    canvas.fill(p[SHADOW], (INNER.x, INNER.bottom - 1, INNER.w, 1))
    canvas.fill(p[SHADOW], (INNER.right - 1, INNER.y, 1, INNER.h))

    label = pygame.Rect(134, LABEL_Y, ui.body.width("LA MARCA") + 10, 12)
    canvas.fill(p[ACCENT], label)
    pygame.draw.rect(canvas, p[INK], label, 1)
    ui.body.draw(canvas, "LA MARCA", p[uikit.on_accent(p)], label.x + 5, label.y + 2, 8)
    word = "INSPECCIÓN"
    tag = pygame.Rect(0, LABEL_Y + 1, ui.body.width(word) + 8, 10)
    tag.right = QUOTE.right
    canvas.fill(p[INK], tag)
    ui.body.draw(canvas, word, p[LIGHT], tag.x + 4, tag.y + 1, 8)

    canvas.fill(p[INK], CARD)
    for x, y, w, h, index in HAND:
        canvas.fill(p[index], (x, y, w, h))
    for stroke in strokes:  # the mark in ink on the note
        pts = [(NOTE_GLYPH.x + x * NOTE_GLYPH.w, NOTE_GLYPH.y + y * NOTE_GLYPH.h) for x, y in stroke]
        if len(pts) > 1:
            pygame.draw.lines(canvas, p[INK], False, pts, 3)

    canvas.fill(p[INK], QUOTE)
    ui.story.draw(canvas, QUOTE_TEXT, p[LIGHT], QUOTE.centerx - ui.story.width(QUOTE_TEXT) // 2,
                  QUOTE.y + 7, 18)
    uikit.bar(canvas, ui.body, HINT, p, right="LA MARCA")
