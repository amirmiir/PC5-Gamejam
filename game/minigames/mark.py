"""Mark: engrave the rebel's mark on Khalil's plate, from memory (Penpot M3b), out of four plates.

The four plates are the base mark and three near-misses (mirrored, rotated 90°, one stroke
missing). Each run one of the four is the rebel's real mark: he shows it once, on a note, in
D2_REBEL (game/markmodal.py, Penpot M3a), and keeps it. Here the four lie shuffled, with no card
to copy from. The one he showed gives "ok", anything else "bad". The stamp says "MARCA GRABADA"
either way: the checkpoint decides. Dev mode names every plate and marks the real one.

The run's pick is a `Note`, made by the App when a new game starts (main.App.new_mark); a
MarkGame made alone (tests, a jump) makes its own from its rng.
"""

import math
import random
from dataclasses import dataclass

import pygame

from game import audio, config, script, uikit
from game.minigames.base import Minigame

Stroke = list[tuple[float, float]]


def _circle(cx, cy, r, n=24) -> Stroke:
    return [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n))
            for k in range(n + 1)]


# The rebels' mark (placeholder until the real design), in a unit square: y grows downwards.
MARK: list[Stroke] = [
    [(0.5, 0.0), (0.5, 1.0)],      # the post
    _circle(0.5, 0.35, 0.3),       # the eye around its upper half
    [(0.15, 1.0), (0.85, 1.0)],    # the base
]

KINDS = ("base", "mirror", "rotate", "missing")
DEV_LABEL = {"base": "BASE", "mirror": "ESPEJO", "rotate": "GIRADA", "missing": "SIN TRAZO"}


# Transforms, all inside the unit square, around its center.

def _map(strokes: list[Stroke], f) -> list[Stroke]:
    return [[f(x, y) for x, y in stroke] for stroke in strokes]


def mirror_x(strokes):
    return _map(strokes, lambda x, y: (1 - x, y))


def mirror_y(strokes):
    return _map(strokes, lambda x, y: (x, 1 - y))


def mirror_diagonal(strokes):
    return _map(strokes, lambda x, y: (y, x))


def rotate_90(strokes):
    """A quarter turn clockwise (on screen, where y grows downwards)."""
    return _map(strokes, lambda x, y: (1 - y, x))


def rotate_180(strokes):
    return rotate_90(rotate_90(strokes))


def rotate_270(strokes):
    return rotate_90(rotate_180(strokes))


def rotate_45(strokes):
    """An eighth of a turn, shrunk so the corners stay inside the square."""
    c, k = math.cos(math.pi / 4), 1 / math.sqrt(2)
    return _map(strokes, lambda x, y: (0.5 + k * c * ((x - 0.5) - (y - 0.5)),
                                       0.5 + k * c * ((x - 0.5) + (y - 0.5))))


def squash_x(strokes):
    return _map(strokes, lambda x, y: (0.5 + 0.6 * (x - 0.5), y))


def squash_y(strokes):
    return _map(strokes, lambda x, y: (x, 0.5 + 0.6 * (y - 0.5)))


def without(strokes, i):
    return strokes[:i] + strokes[i + 1:]


def halved(strokes, i):
    """Stroke i cut to its first half (for a mark made of a single stroke)."""
    stroke = strokes[i]
    cut = stroke[:max(2, (len(stroke) + 1) // 2)] if len(stroke) > 2 else [
        stroke[0], ((stroke[0][0] + stroke[-1][0]) / 2, (stroke[0][1] + stroke[-1][1]) / 2)]
    return strokes[:i] + [cut] + strokes[i + 1:]


# Do two marks look the same? Both are rasterized on a GRID×GRID board; they match when every
# cell of one lies within one cell of the other (so float noise and line ends don't count).

GRID = 24


def cells(strokes: list[Stroke]) -> set[tuple[int, int]]:
    out = set()
    for stroke in strokes:
        pts = stroke if len(stroke) > 1 else stroke * 2
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            steps = max(1, int(math.hypot(x1 - x0, y1 - y0) * GRID * 4))
            for k in range(steps + 1):
                x, y = x0 + (x1 - x0) * k / steps, y0 + (y1 - y0) * k / steps
                out.add((min(GRID - 1, max(0, int(x * GRID))), min(GRID - 1, max(0, int(y * GRID)))))
    return out


def _covered(a: set, b: set) -> bool:
    return all(any((x + dx, y + dy) in b for dx in (-1, 0, 1) for dy in (-1, 0, 1)) for x, y in a)


def same(a: list[Stroke], b: list[Stroke]) -> bool:
    ca, cb = cells(a), cells(b)
    return _covered(ca, cb) and _covered(cb, ca)


def near_misses(mark: list[Stroke], rng: random.Random) -> dict[str, list[Stroke]]:
    """The three wrong plates. Each kind tries its transforms in order and keeps the first that looks
    different from the mark and from the plates already made. A mark symmetric under a mirror falls
    to the next mirror (then the diagonal), one symmetric under a quarter turn to the other turns;
    the shared extras (an eighth of a turn, a squash) are the last resort."""
    order = list(range(len(mark)))
    rng.shuffle(order)
    extras = [rotate_45(mark), squash_x(mark), squash_y(mark)]
    tries = {
        "mirror": [mirror_x(mark), mirror_y(mark), mirror_diagonal(mark)],
        "rotate": [rotate_90(mark), rotate_270(mark), rotate_180(mark)],
        "missing": ([without(mark, i) for i in order if len(mark) > 1]
                    + [halved(mark, i) for i in order]),
    }
    chosen: dict[str, list[Stroke]] = {}
    for kind in ("mirror", "rotate", "missing"):
        for candidate in tries[kind] + extras:
            if candidate and not any(same(candidate, other) for other in [mark, *chosen.values()]):
                chosen[kind] = candidate
                break
        else:
            raise ValueError(f"no visible '{kind}' near-miss for this mark")
    return chosen


def deal(rng: random.Random, mark: list[Stroke] = MARK) -> list[tuple[str, list[Stroke]]]:
    """The four plates, shuffled: (kind, strokes), exactly one of them the "base" mark."""
    plates = [("base", mark), *near_misses(mark, rng).items()]
    rng.shuffle(plates)
    return plates


@dataclass(frozen=True)
class Note:
    """One run's mark: the four plate designs by kind, the one the rebel shows (`real`), and the
    order the plates lie in on the bench. M3a draws `strokes`; M3b draws `plates()`."""
    designs: dict
    real: str
    order: tuple[str, ...]

    @property
    def strokes(self) -> list[Stroke]:
        return self.designs[self.real]

    def plates(self) -> list[tuple[str, list[Stroke]]]:
        return [(kind, self.designs[kind]) for kind in self.order]


def new_note(rng: random.Random, mark: list[Stroke] = MARK) -> Note:
    """A new run's mark: which of the four alternatives is the real one, and the plates' order."""
    designs = {"base": mark, **near_misses(mark, rng)}
    real = rng.choice(KINDS)
    order = list(KINDS)
    rng.shuffle(order)
    return Note(designs, real, tuple(order))


# The layout, from the Penpot board "M3b · Grabar la marca" ÷ 3. Everything is below the
# board's top band (y 0–87, the HUD chips), on ink.
WORK_Y = 87                                   # a 1 px shadow line: the work area starts under it
TITLE = pygame.Rect(8, 92, 0, 20)             # accent plate, story font; as wide as its text + 10
TAG_RIGHT, TAG_Y = 472, 96                    # "PLACA DE KHALIL // MEMORIA": ink, shadow border, 12 high
PROMPT = pygame.Rect(8, 114, 464, 46)         # the scene's text (script.MARK_PROMPT), story font
ROWS = [pygame.Rect(8 + (i % 2) * 182, 188 + (i // 2) * 54, 178, 50) for i in range(4)]
# Inside a row, from its top-left: the key, the brass plate, its face, the strokes, the labels.
KEY = (5, 19, 12)
BRASS = (21, 5, 56, 40)
FACE = (25, 9, 48, 32)
GLYPH = (37, 13, 24)
LABEL = (81, 17)
BURIN_PANEL = pygame.Rect(376, 188, 96, 104)
# The burin, 48×64 at (400,208) on the board: (x, y, w, h, palette index).
BURIN = [
    (418, 212, 12, 24, uikit.SHADOW), (415, 215, 3, 18, uikit.INK), (430, 215, 3, 18, uikit.INK),
    (418, 212, 12, 3, uikit.INK), (418, 236, 12, 6, uikit.ACCENT), (415, 236, 3, 6, uikit.INK),
    (430, 236, 3, 6, uikit.INK), (421, 242, 6, 18, uikit.LIGHT), (418, 242, 3, 18, uikit.INK),
    (427, 242, 3, 18, uikit.INK), (421, 260, 6, 3, uikit.MID), (424, 263, 3, 3, uikit.LIGHT),
    (421, 263, 3, 3, uikit.INK), (427, 263, 3, 3, uikit.INK), (424, 266, 3, 3, uikit.INK),
]
STAMP = pygame.Rect(328, 321, 144, 22)        # "MARCA GRABADA", once a plate is engraved
LETTERS = "ABCD"


def wrap(text: str, font, width: int) -> list[str]:
    lines, line = [], ""
    for word in text.split():
        candidate = f"{line} {word}".strip()
        if line and font.width(candidate) > width:
            lines.append(line)
            line = word
        else:
            line = candidate
    return lines + [line] if line else lines


def box(canvas, rect: pygame.Rect, p, border: int = uikit.SHADOW, fill: int = uikit.INK) -> None:
    """The board's boxes: a fill and a 1 px border inside the rect."""
    canvas.fill(p[fill], rect)
    pygame.draw.rect(canvas, p[border], rect, 1)


class MarkGame(Minigame):
    def __init__(self, state, scene, rng: random.Random | None = None, note: Note | None = None):
        super().__init__(state, scene)
        self.note = note or new_note(rng or random.Random(config.RANDOM_SEED))
        self.plates = self.note.plates()
        self.rects = [r.copy() for r in ROWS]
        self.selected: int | None = None   # keys or hover; nothing at first, so nothing nudges
        self.picked: int | None = None

    @property
    def copy_index(self) -> int:
        """The plate that copies what the rebel showed: the only one that gives "ok"."""
        return next(i for i, (kind, _) in enumerate(self.plates) if kind == self.note.real)

    def key_for(self, i: int) -> str:
        return "ok" if self.plates[i][0] == self.note.real else "bad"

    def select(self, i: int) -> None:
        if not self.busy and i != self.selected:
            self.selected = i
            audio.cue("ui_select")

    def pick(self, i: int) -> None:
        if self.busy:
            return
        self.selected = self.picked = i
        # Never a verdict here: the same stamp for every plate.
        self.finish(self.key_for(i), "MARCA GRABADA", sound="sfx_engrave_stroke")

    def handle_key(self, key):
        """[1-4] Elegir, [ESPACIO] Grabar (ENTER too). The arrows move the choice on the 2×2."""
        if pygame.K_1 <= key <= pygame.K_4:
            self.select(key - pygame.K_1)
        elif key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_UP, pygame.K_DOWN):
            if self.selected is None:
                self.select(0)
            else:  # 2×2: left/right flip the column, up/down the row
                self.select(self.selected ^ (1 if key in (pygame.K_LEFT, pygame.K_RIGHT) else 2))
        elif key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER) and self.selected is not None:
            self.pick(self.selected)

    def handle_mouse(self, kind, point, pressed):
        hit = next((i for i, r in enumerate(self.rects) if r.collidepoint(point)), None)
        if hit is None:
            return
        if kind == "move":
            self.select(hit)
        elif kind == "down":
            self.pick(hit)

    def dev_info(self):
        names = "  ".join(f"{i + 1} {DEV_LABEL[k].lower()}" for i, (k, _) in enumerate(self.plates))
        return f"marca: la del rebelde es la placa {self.copy_index + 1}   ({names})"

    # Drawing.

    @staticmethod
    def engrave(canvas, strokes, box: pygame.Rect, groove, lip, width: int) -> None:
        """The strokes cut into metal: a light lip one pixel down-right, the dark groove on top."""
        for color, off in ((lip, 1), (groove, 0)):
            for stroke in strokes:
                pts = [(box.x + x * box.w + off, box.y + y * box.h + off) for x, y in stroke]
                if len(pts) > 1:
                    pygame.draw.lines(canvas, color, False, pts, width)

    def draw(self, canvas, ui, c):
        p = self.palette()
        on = p[uikit.on_accent(p)]
        canvas.fill(p[uikit.INK])
        ui.draw_chips(canvas, self.scene, self.state, p)  # the HUD again, on the board's ink band
        canvas.fill(p[uikit.SHADOW], (0, WORK_Y, canvas.get_width(), 1))

        # The header: the title plate and the plate's tag, then the prompt in its box.
        title = TITLE.copy()
        title.w = ui.story.width("GRABAR LA MARCA") + 10
        box(canvas, title, p, uikit.INK, uikit.ACCENT)
        ui.story.draw(canvas, "GRABAR LA MARCA", on, title.x + 5, title.y + 2, 16)
        tag = f"PLACA DE {script.ELDER_NAME.upper()} // MEMORIA"
        tag_rect = pygame.Rect(0, TAG_Y, ui.body.width(tag) + 10, 12)
        tag_rect.right = TAG_RIGHT
        box(canvas, tag_rect, p)
        ui.body.draw(canvas, tag, p[uikit.MID], tag_rect.x + 5, tag_rect.y + 2, 8)
        box(canvas, PROMPT, p)
        prompt = script.resolve(script.SCENES[self.scene].text, self.state)
        for i, line in enumerate(wrap(prompt, ui.story, PROMPT.w - 10)[:2]):
            ui.story.draw(canvas, line, p[uikit.LIGHT], PROMPT.x + 5, PROMPT.y + 5 + i * 18, 18)

        # The four plates, one to a row: key, brass plate with the strokes engraved, labels.
        for i, (rect, (kind, strokes)) in enumerate(zip(self.rects, self.plates)):
            chosen = i == self.selected
            box(canvas, rect, p, uikit.ACCENT if chosen else uikit.SHADOW)
            kx, ky, ks = KEY
            key = pygame.Rect(rect.x + kx, rect.y + ky, ks, ks)
            box(canvas, key, p, uikit.INK, uikit.ACCENT if chosen else uikit.MID)
            digit = str(i + 1)
            ui.body.draw(canvas, digit, p[uikit.INK], key.centerx - ui.body.width(digit) // 2, key.y + 2, 8)
            box(canvas, pygame.Rect(rect.x + BRASS[0], rect.y + BRASS[1], *BRASS[2:]), p, uikit.INK, uikit.MID)
            box(canvas, pygame.Rect(rect.x + FACE[0], rect.y + FACE[1], *FACE[2:]), p, uikit.INK, uikit.ACCENT)
            gx, gy, gs = GLYPH
            self.engrave(canvas, strokes, pygame.Rect(rect.x + gx, rect.y + gy, gs, gs),
                         p[uikit.INK], p[uikit.LIGHT], 2)
            lx, ly = rect.x + LABEL[0], rect.y + LABEL[1]
            ui.body.draw(canvas, f"PLACA {LETTERS[i]}", p[uikit.LIGHT], lx, ly, 8)
            if not self.dev:
                ui.body.draw(canvas, "TRAZO FIRME", p[uikit.MID], lx, ly + 9, 8)
            elif kind == self.note.real:  # dev: the real one on an accent plate, the rest named
                uikit.plate(canvas, ui.body, f"MARCA · {DEV_LABEL[kind]}", lx, ly + 9, p, height=9, pad=2)
            else:
                ui.body.draw(canvas, DEV_LABEL[kind], p[uikit.MID], lx, ly + 9, 8)

        # The burin, on its own panel.
        box(canvas, BURIN_PANEL, p)
        for text, y in (("BURIL DE GRABADO", 193), ("ACERO TEMPLADO", 279)):
            ui.body.draw(canvas, text, p[uikit.MID], BURIN_PANEL.centerx - ui.body.width(text) // 2, y, 8)
        for x, y, w, h, index in BURIN:
            canvas.fill(p[index], (x, y, w, h))

        # The stamp, bottom right, once a plate is engraved: the same words for every plate.
        if self._stamp:
            text = self._stamp[0]
            stamp = STAMP.copy()
            stamp.w = max(STAMP.w, ui.story.width(text) + 18)
            stamp.right = STAMP.right
            box(canvas, stamp, p, uikit.INK, uikit.ACCENT)
            ui.story.draw(canvas, text, on, stamp.centerx - ui.story.width(text) // 2, stamp.y + 3, 16)

        uikit.bar(canvas, ui.body, [("[1-4] Elegir", True), ("    ", False), ("[ESPACIO] Grabar", False)], p,
                  right="FIXER // TALLER", right_index=uikit.ACCENT)
