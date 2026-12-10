"""The dialogue box's layout: which box a scene uses, how its text splits into pages, how a
page types itself out, and where the option rows go (my-docs/style-guide.md §3).

A page holds at most two sentences, and one tone: when the text turns from narration to speech
(«…») or back, a new page starts. The text is big (the "story" font, 16 px), and each page
writes itself fast, a letter at a time, with a beat after each sentence and phrase.

Only measures text, never draws, so the tests can check that every variant fits.
"""

import re
from bisect import bisect_right
from dataclasses import dataclass

import pygame

from game.fonts import Font
from game import uikit

PAD = 10             # inside the frame on every side: the text is the box width − 20
LINES_PER_PAGE = 5   # the guide's limit, even where the box could hold more
SENTENCES = 2        # a page holds at most two sentences
# Option rows by box: (height, pitch, gap under the page's last line). Every box uses the story
# font's rows (the Penpot text rule), except the night's: its up to 12 choices only show as rows
# in the dev "minigames as menus" mode, and wouldn't fit its 288 px column in the story font.
STORY_ROWS = (uikit.STORY_ROW_H, uikit.STORY_ROW_PITCH, 6)
ROWS = {"night": (uikit.ROW_H, 14, 3)}
TOP_LIMIT = 60       # a box that grows for its options stays under the rumor line (y44–56)

BOXES = {
    "dialogue": pygame.Rect(16, 254, 448, 74),    # wide: 3 story lines of 428 px, from the counter down
    "night": pygame.Rect(168, 250, 288, 74),      # V9b's column, 3 story lines high
    "tiger": pygame.Rect(32, 256, 416, 68),       # V11c
    # TITLE (game/difficulty.py): only its text metrics, 420 wide and 2 lines a page; the box
    # drawn around it is 448 wide and grows with the page.
    "title": pygame.Rect(20, 264, 440, 64),
}
SCENE_BOX = {"TITLE": "title", "TIGER": "tiger", "NIGHT_1": "night", "NIGHT_2": "night", "NIGHT_3": "night"}


@dataclass(frozen=True)
class Layout:
    kind: str                 # a key of BOXES
    pages: list[list[str]]    # the wrapped lines of each page
    labels: list[str]         # the options, shown on the last page


def box_kind(scene: str) -> str:
    return SCENE_BOX.get(scene, "dialogue")


def text_width(kind: str) -> int:
    return BOXES[kind].w - 2 * PAD


def lines_per_page(kind: str, line: int) -> int:
    return min(LINES_PER_PAGE, (BOXES[kind].h - 2 * PAD) // line)


def split_word(word: str, font: Font, width: int) -> list[str]:
    """A word wider than the line, cut into pieces that fit (never happens in the script today)."""
    pieces, piece = [], ""
    for char in word:
        if piece and font.width(piece + char) > width:
            pieces.append(piece)
            piece = ""
        piece += char
    return pieces + [piece]


def wrap(paragraph: str, font: Font, width: int) -> list[str]:
    """One paragraph, wrapped at spaces to `width` px."""
    lines, line = [], ""
    for word in paragraph.split(" "):
        candidate = f"{line} {word}" if line else word
        if font.width(candidate) <= width:
            line = candidate
            continue
        if line:
            lines.append(line)
        *full, line = split_word(word, font, width)
        lines += full
    return lines + [line]


# A sentence ends at . ! ? or … (maybe closed by » or a quote), before a space and a capital,
# ¿, ¡ or «. "Son... piezas" goes on: a lowercase word follows.
SENTENCE_END = re.compile(r"(?:(?<=[.!?…])|(?<=[.!?…][»”\")]))\s+(?=[«¿¡“\"A-ZÁÉÍÓÚÑÜ0-9])")
SPEECH = ("«", "“", "\"", "—")  # a paragraph that opens with one of these is someone talking


def sentences(paragraph: str) -> list[str]:
    return [s for s in SENTENCE_END.split(paragraph.strip()) if s]


def tone(paragraph: str) -> str:
    return "speech" if paragraph.lstrip().startswith(SPEECH) else "narration"


def runs(items: list[str]) -> list[list[str]]:
    """A paragraph's sentences in the fewest pages of at most two, as even in length as possible:
    with an odd count, the one page of a single sentence goes where it evens them out best."""
    if len(items) <= SENTENCES:
        return [items]
    count = -(-len(items) // SENTENCES)
    singles = range(count) if len(items) % SENTENCES else [None]
    best = None
    for single in singles:
        groups, i = [], 0
        for page in range(count):
            size = 1 if page == single else SENTENCES
            groups.append(items[i:i + size])
            i += size
        cost = max(len(" ".join(g)) for g in groups)
        if best is None or cost < best[0]:
            best = (cost, groups)
    return best[1]


def balance(texts: list[str]) -> list[str]:
    """A quote cut across pages closes at the end of one and opens again on the next."""
    out, open_quote = [], False
    for text in texts:
        if open_quote:
            text = "«" + text
        open_quote = text.count("«") > text.count("»")
        out.append(text + "»" if open_quote else text)
    return out


def beats(text: str) -> list[list[str]]:
    """The text's pages before wrapping, each a list of paragraphs. A page holds at most two
    sentences of one tone. A one-sentence paragraph joins the page before it when that page is
    of its tone and has one sentence; a longer paragraph never shares a page."""
    pages = []  # [tone, sentences, paragraphs]
    for paragraph in text.split("\n"):
        paragraph = paragraph.strip()
        if not paragraph:
            continue
        groups = runs(sentences(paragraph))
        texts = balance([" ".join(g) for g in groups])
        kind = tone(paragraph)
        if len(groups) == 1 and pages and pages[-1][0] == kind and pages[-1][1] + len(groups[0]) <= SENTENCES:
            pages[-1][1] += len(groups[0])
            pages[-1][2].append(texts[0])
            continue
        pages += [[kind, len(g), [t]] for g, t in zip(groups, texts)]
    return [page[2] for page in pages] or [[""]]


def paginate(text: str, font: Font, width: int, per_page: int) -> list[list[str]]:
    """The wrapped lines of each page (see beats). A page too long for the box splits into a
    sentence a page, and a sentence longer than the box fills whole pages (a safety net: the
    script never needs it)."""
    pages = []
    for beat in beats(text):
        lines = [line for paragraph in beat for line in wrap(paragraph, font, width)]
        if len(lines) <= per_page:
            pages.append(lines)
            continue
        for paragraph in beat:
            for sentence in balance(sentences(paragraph)):
                lines = wrap(sentence, font, width)
                pages += [lines[i:i + per_page] for i in range(0, len(lines), per_page)]
    return pages


# Typing: fast, a letter at a time, with a beat where a sentence or a phrase ends.

TYPE_SPEED = 75        # characters a second
SENTENCE_BEAT = 0.2    # extra seconds after . ! ? … (once, after the last mark)
PHRASE_BEAT = 0.06     # after , ; :
SENTENCE_MARKS, PHRASE_MARKS = ".!?…»", ",;:"


def reveal_times(lines: list[str]) -> list[float]:
    """When each character of a page appears, in seconds from the page's start. The page's
    characters are its lines joined by one space each (the space a wrap took out)."""
    flat = " ".join(lines)
    times, t = [], 0.0
    for i, char in enumerate(flat):
        t += 1 / TYPE_SPEED
        times.append(t)
        after = flat[i + 1] if i + 1 < len(flat) else ""
        if after == " " and char in SENTENCE_MARKS:
            t += SENTENCE_BEAT
        elif after == " " and char in PHRASE_MARKS:
            t += PHRASE_BEAT
    return times


def typed(times: list[float], seconds: float) -> int:
    """How many characters of the page show after `seconds`."""
    return bisect_right(times, seconds)


def visible(lines: list[str], shown: int) -> list[str]:
    """The page's lines cut to the first `shown` characters (each line break counts as one)."""
    out = []
    for line in lines:
        if shown <= 0:
            break
        out.append(line[:shown])
        shown -= len(line) + 1
    return out


def layout(kind: str, text: str, labels: list[str], font: Font) -> Layout:
    per_page = lines_per_page(kind, font.line)
    return Layout(kind, paginate(text, font, text_width(kind), per_page), labels)


def row_metrics(kind: str) -> tuple[int, int, int]:
    """(row height, pitch, gap under the text) for the box's option rows."""
    return ROWS.get(kind, STORY_ROWS)


def box_rect(kind: str, lines: int, options: int, line: int) -> pygame.Rect:
    """The box for one page: the base box, grown upward to hold the page's lines and its option
    rows (Penpot D3: 2 lines and 2 rows make it 104 high)."""
    base = BOXES[kind]
    if not options:
        return base.copy()
    row_h, pitch, gap = row_metrics(kind)
    need = 2 * PAD + lines * line + gap + (options - 1) * pitch + row_h
    height = max(base.h, need)
    return pygame.Rect(base.x, base.bottom - height, base.w, height)


def option_rows(box: pygame.Rect, count: int, kind: str = "dialogue") -> list[pygame.Rect]:
    """Anchored to the bottom: the last row ends 10 px above the box's bottom edge."""
    row_h, pitch, _ = row_metrics(kind)
    bottom = box.bottom - PAD
    return [pygame.Rect(box.x + PAD, bottom - row_h - (count - 1 - i) * pitch, box.w - 2 * PAD, row_h)
            for i in range(count)]
