"""Bench: assemble the arm by steering a point across the blueprint, Potion Craft style.

Each tool pushes the point along its own curve: rivets in a saw, solder in a wave, the nerve
wiring in a zigzag like lightning. The file pulls it straight back toward the raw piece.
Hold to charge how far the hit goes, between the tool's minimum and maximum, and release to
apply it. The charge starts very slow and speeds up the longer you hold, up to a speed too fast
to stop where you want: short hits are precise, long ones a gamble. Every hit burns 1 coal. A hit that ends inside the circle finishes the arm;
running out of coal before that cracks it.

The model has no pygame, so tests and the solver (bench_solver.py) use it directly.
"""

import math
import random
from dataclasses import dataclass

import pygame

from game import art, audio, config, cues, flow, hud, script, uikit
from game.minigames.base import H, W, Minigame
from game.uikit import ACCENT, INK, LIGHT, MID, SHADOW, on_accent

SIZE = 10.0  # the blueprint goes from 0 to SIZE on both axes
TARGET = (7.5, 7.0)
TARGET_RADIUS = 0.6
START = (1.5, 1.5)        # the raw piece
SPARE_START = (4.0, 3.6)  # the worn arm is already half assembled
START_JITTER = 0.5        # each run starts somewhere within this distance of its start
SPARE_JITTER = 0.4
# The charge's speed, in sweeps a second (one sweep: from a tool's minimum to its maximum).
# It grows by e^GROWTH each second held, from START to TOP: the first sweep takes about 1.4 s
# and ends at 1.5 sweeps a second; past about 2.4 s it runs at TOP, a sweep every 0.2 s.
CHARGE_START = 0.25
CHARGE_GROWTH = 1.25
CHARGE_TOP = 5.0


def wave(u: float) -> float:
    return math.sin(2 * math.pi * u)


def saw(u: float) -> float:
    return 2 * ((u + 0.5) % 1.0) - 1  # 0 at the start, rises, then drops sharply


BOLT = (0.0, 1.0, -0.4, 0.7, -1.0, 0.3, 0.0)  # one period of the lightning zigzag


def bolt(u: float) -> float:
    x = (u % 1.0) * (len(BOLT) - 1)
    i = int(x)
    return BOLT[i] + (BOLT[i + 1] - BOLT[i]) * (x - i)


def line(u: float) -> float:
    return 0.0


@dataclass(frozen=True)
class Tool:
    label: str
    direction: tuple[float, float] | None  # None pulls toward the start
    shape: object                           # lateral offset in [-1, 1] along the path
    reach: tuple[float, float]              # minimum and maximum progress of one hit
    amplitude: float = 0.0
    wavelength: float = 1.0


DIAGONAL = (math.sqrt(0.5), math.sqrt(0.5))
TOOLS = {
    "rivet": Tool("Remachar", (1.0, 0.0), saw, (1.5, 3.5), 0.6, 1.6),
    "solder": Tool("Soldar", DIAGONAL, wave, (1.5, 3.5), 0.7, 2.4),
    "wire": Tool("Cablear nervios", (0.0, 1.0), bolt, (1.5, 3.5), 0.6, 2.0),
    "file": Tool("Limar", None, line, (0.5, 1.5)),
}
ORDER = ("rivet", "solder", "wire", "file")


def clamp(p: tuple[float, float]) -> tuple[float, float]:
    return (min(max(p[0], 0.0), SIZE), min(max(p[1], 0.0), SIZE))


def distance(a, b) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def top_speed_at() -> float:
    """Seconds of holding until the charge reaches its top speed."""
    return math.log(CHARGE_TOP / CHARGE_START) / CHARGE_GROWTH


def charge_speed(seconds: float) -> float:
    """Sweeps a second after holding for `seconds`."""
    return min(CHARGE_TOP, CHARGE_START * math.exp(CHARGE_GROWTH * seconds))


def sweeps(seconds: float) -> float:
    """How many sweeps the charge has run after holding for `seconds` (the speed's integral)."""
    t = min(seconds, top_speed_at())
    run = CHARGE_START / CHARGE_GROWTH * (math.exp(CHARGE_GROWTH * t) - 1)
    return run + CHARGE_TOP * max(0.0, seconds - top_speed_at())


def charge_progress(tool: str, seconds: float) -> float:
    """How far a hit goes after holding for `seconds`: min to max and back, faster and faster."""
    lo, hi = TOOLS[tool].reach
    phase = sweeps(seconds) % 2.0
    return lo + (phase if phase <= 1 else 2 - phase) * (hi - lo)


def random_start(spare: bool, rng: random.Random) -> tuple[float, float]:
    cx, cy = SPARE_START if spare else START
    r = (SPARE_JITTER if spare else START_JITTER) * math.sqrt(rng.random())
    a = rng.random() * 2 * math.pi
    return (cx + r * math.cos(a), cy + r * math.sin(a))


class BenchModel:
    """The bench's rules, without drawing. Its result is the key of a scene option."""

    def __init__(self, coal: int, spare: bool = False, start: tuple[float, float] | None = None):
        self.spare = spare
        self.start_coal = coal
        self.coal = coal
        self.start = start or (SPARE_START if spare else START)
        self.point = self.start
        self.trail = [self.point]   # every sampled point of every hit, for drawing
        self.hits: list[tuple[str, float]] = []
        self.done = False
        self.cracked = False

    @property
    def finished(self) -> bool:
        return self.done or self.cracked

    @property
    def used(self) -> int:
        return self.start_coal - self.coal

    def axes(self, tool: str, origin=None):
        """The tool's forward direction and its sideways direction, from `origin`."""
        origin = origin or self.point
        d = TOOLS[tool].direction
        if d is None:
            dx, dy = self.start[0] - origin[0], self.start[1] - origin[1]
            n = math.hypot(dx, dy)
            d = (dx / n, dy / n) if n > 1e-9 else (0.0, 0.0)
        return d, (-d[1], d[0])

    def can_use(self, tool: str) -> bool:
        if self.finished or self.coal <= 0:
            return False
        return TOOLS[tool].direction is not None or distance(self.point, self.start) > 0.05

    def at(self, tool: str, progress: float, origin=None) -> tuple[float, float]:
        """Where `tool` takes the point after `progress` along its curve."""
        origin = origin or self.point
        t = TOOLS[tool]
        (dx, dy), (nx, ny) = self.axes(tool, origin)
        side = t.amplitude * t.shape(progress / t.wavelength)
        return clamp((origin[0] + progress * dx + side * nx, origin[1] + progress * dy + side * ny))

    def path(self, tool: str, upto: float, steps: int = 32, frm: float = 0.0):
        return [self.at(tool, frm + (upto - frm) * i / steps) for i in range(steps + 1)]

    def hit(self, tool: str, progress: float) -> None:
        if not self.can_use(tool):
            return
        lo, hi = TOOLS[tool].reach
        progress = min(max(progress, lo), hi)
        self.trail += self.path(tool, progress)[1:]
        self.point = self.at(tool, progress)
        self.hits.append((tool, progress))
        self.coal -= 1
        if distance(self.point, TARGET) <= TARGET_RADIUS:
            self.done = True
        elif self.coal == 0:
            self.cracked = True

    def result_key(self) -> str | None:
        if not self.finished:
            return None
        if self.cracked:
            return "crack"
        if self.spare:
            return "ok" if self.used <= config.SPARE_COAL_NEEDED else "ok_slow"
        return {3: "perfect", 2: "decent", 1: "sloppy", 0: "exhausted"}[min(self.coal, 3)]


def time_for(tool: str, progress: float) -> float:
    """How long to hold for `progress` on the first sweep (sweeps, inverted); tests use it to
    time a hit."""
    lo, hi = TOOLS[tool].reach
    phase = (progress - lo) / (hi - lo)
    if phase <= sweeps(top_speed_at()):
        return math.log(1 + phase * CHARGE_GROWTH / CHARGE_START) / CHARGE_GROWTH
    return top_speed_at() + (phase - sweeps(top_speed_at())) / CHARGE_TOP


# The screen, from the Penpot board "M1 · Armar el brazo" at a third of its 1440×1080 (style guide
# §3, "Bench"). The top band (y 0–90) holds the HUD chips, the rules line and the client strip; the
# bench, the brazier and the tools sit under it, and the controls bar runs along the bottom.
RULES_LINE = pygame.Rect(16, 44, 448, 12)     # the rules, between the chips and the client strip
SURFACE = pygame.Rect(8, 91, 292, 252)        # the bench: its header, then the iron plate
HEADER = pygame.Rect(13, 96, 282, 22)         # the title and the piece chip
IRON = pygame.Rect(13, 122, 282, 216)         # the arm's card and the calibration plate, on iron
ARM_CARD = pygame.Rect(20, 125, 120, 210)
CALIBRATION = pygame.Rect(144, 125, 144, 210)
STATUS_RIGHT, STATUS_Y = 283, 130             # "LISTO": its right edge and top
GRID = pygame.Rect(149, 159, 134, 142)        # the plane's frame; a press anywhere in it charges
PLANE = pygame.Rect(151, 165, 130, 130)       # the blueprint, 13 px a unit
READOUT = pygame.Rect(149, 316, 134, 14)      # DESVÍO
BRAZIER = pygame.Rect(304, 91, 168, 44)
POT = pygame.Rect(309, 96, 34, 34)
COAL_X, COAL_Y = 347, 105                     # "CARBÓN: n", then a lump per coal 10 px apart
LUMP_Y, LUMP_W, LUMP_H, LUMP_PITCH = 115, 8, 6, 10
HEARTH = pygame.Rect(434, 106, 33, 14)
TOOLBOX = pygame.Rect(304, 139, 168, 204)
SKIP = pygame.Rect(309, 157, 158, 11)         # forge 2 only: "[5] No reparar"
ROW_X, ROW_Y, ROW_W, ROW_H, ROW_PITCH = 309, 170, 158, 38, 42
BAR = uikit.BAR                               # the controls bar (uikit.bar), 480×13 at (0,347)
BAR_RIGHT = uikit.BAR.right - 8
# The result: a record card from "M1 · Sellos de resultado", centred where the bench was.
CARD = pygame.Rect(125, 91, 230, 252)
CARD_HEADER = pygame.Rect(130, 96, 220, 18)
MAT = pygame.Rect(130, 118, 220, 220)
STAMP_CENTER = (240, 220)

RULES = "Lleva el punto al círculo. Cada golpe gasta 1 carbón; si se acaba antes, se agrieta."
TOOL_NOTES = {"rivet": "GOLPE SECO", "solder": "UNIÓN TÉRMICA", "wire": "PULSO FINO", "file": "AJUSTE SUAVE"}
# 16×16 icons from the board, as (x, y, w, h, palette index).
TOOL_ICONS = {
    "rivet": ((3, 3, 10, 4, LIGHT), (7, 7, 2, 6, LIGHT)),
    "solder": ((2, 11, 6, 3, LIGHT), (8, 4, 5, 5, ACCENT), (10, 2, 2, 2, ACCENT)),
    "wire": ((2, 12, 4, 2, LIGHT), (6, 7, 4, 5, LIGHT), (10, 3, 4, 4, LIGHT)),
    "file": ((3, 10, 10, 3, LIGHT), (5, 8, 6, 2, ACCENT)),
}
POT_PIXELS = ((7, 17, 20, 10, SHADOW), (9, 27, 4, 4, SHADOW), (21, 27, 4, 4, SHADOW), (5, 15, 24, 3, MID),
              (9, 12, 16, 3, ACCENT), (11, 10, 12, 2, ACCENT), (13, 7, 2, 2, LIGHT), (19, 7, 2, 2, ACCENT))
LOOSE_RIVETS = ((29, 134, 4, 2, MID), (33, 137, 2, 2, LIGHT), (30, 317, 3, 3, MID), (127, 322, 4, 2, MID),
                (131, 166, 2, 2, LIGHT))
# The crack, from the worn arm's (104 wide): x from the arm's centre, y from its top. Drawn only on
# the arm's own pixels, so it follows either arm.
CRACK = ((0, 34, 3, 12), (-3, 46, 3, 9), (0, 55, 3, 15), (3, 70, 3, 12), (0, 82, 3, 9), (-6, 91, 6, 6),
         (-9, 97, 3, 18), (-6, 115, 3, 12), (6, 64, 6, 3), (12, 67, 3, 9))
ASH = ((20, 211, 180, 8, INK), (32, 205, 156, 6, SHADOW), (50, 199, 120, 6, INK), (62, 201, 96, 4, SHADOW),
       (44, 209, 12, 4, INK), (164, 207, 15, 4, INK))  # from the mat's top-left: the coal ran out


@dataclass(frozen=True)
class Record:
    """The result stamp's record card: what the stamp says, and how it looks."""
    title: str          # the stamp, in the story font
    line: str | None    # under it, in the body font
    kind: str           # "done", "crack" or "skip"
    chip: str           # the header's chip


RECORD_CHIPS = {"done": "VERIFICADO", "crack": "FALLO CRÍTICO", "skip": "SIN REPARAR"}


def record(key: str, spare: bool, used: int) -> Record:
    """The stamp for a result key: the texts the bench always gave, on the M1 record card."""
    if key == "crack":
        return Record("SE AGRIETÓ", None, "crack", RECORD_CHIPS["crack"])
    if key == "skip":
        return Record("GUARDAS EL CARBÓN", None, "skip", RECORD_CHIPS["skip"])
    return Record("REPARADO" if spare else "BRAZO ARMADO", f"{used} de carbón", "done", RECORD_CHIPS["done"])


def stamp_text(rec: Record) -> str:
    """The one-line stamp (Minigame.finish), as before the record card."""
    return f"{rec.title} · {rec.line}" if rec.line else rec.title


def box(canvas, font, rect, text, p, fill, border, color, line=None):
    """A filled box with a 1 px border and its text centred: the board's chips and keys."""
    canvas.fill(p[fill], rect)
    pygame.draw.rect(canvas, p[border], rect, 1)
    font.draw(canvas, text, p[color], rect.centerx - font.width(text) // 2, rect.y, line or rect.h)


def bevel(canvas, rect, p):
    """Light on the top and left, shadow on the bottom and right, 1 px inside `rect`."""
    r = rect.inflate(-2, -2)
    canvas.fill(p[LIGHT], (r.x, r.y, r.w, 1))
    canvas.fill(p[LIGHT], (r.x, r.y, 1, r.h))
    canvas.fill(p[SHADOW], (r.x, r.bottom - 1, r.w, 1))
    canvas.fill(p[SHADOW], (r.right - 1, r.y, 1, r.h))


def pixels(canvas, x, y, spec, p, remap=None):
    for dx, dy, w, h, index in spec:
        canvas.fill(p[remap.get(index, index) if remap else index], (x + dx, y + dy, w, h))


class BenchGame(Minigame):
    def __init__(self, state, scene, start=None):
        super().__init__(state, scene)
        spare = scene == "FORGE_2"
        start = start or random_start(spare, random.Random(config.RANDOM_SEED))
        self.model = BenchModel(state.coal, spare, start)
        self.tool = ORDER[0]
        self.charging = False
        self.charge_time = 0.0
        self.charge_cue = "sfx_charge"  # the loop that plays while charging (the wire hums)
        self.plane = PLANE.copy()
        self.scale = self.plane.w / SIZE
        self.buttons = [(t, pygame.Rect(ROW_X, ROW_Y + i * ROW_PITCH, ROW_W, ROW_H)) for i, t in enumerate(ORDER)]
        self.skip_rect = SKIP.copy() if spare else None
        self.record: Record | None = None
        self._arms: dict = {}

    # Input: pick a tool, hold to charge, release to hit.

    @property
    def progress(self) -> float:
        return charge_progress(self.tool, self.charge_time)

    def select(self, tool: str) -> None:
        if not self.busy and not self.charging:
            self.tool = tool

    def press(self) -> None:
        if not self.busy and not self.charging and self.model.can_use(self.tool):
            self.charging, self.charge_time = True, 0.0
            self.charge_cue = "sfx_wire_hum" if self.tool == "wire" else "sfx_charge"
            audio.loop(self.charge_cue)

    def release(self) -> None:
        if not self.charging:
            return
        self.charging = False
        audio.stop_loop(self.charge_cue)
        self.model.hit(self.tool, self.progress)
        audio.cue(cues.TOOL_CUES[self.tool])
        audio.cue("sfx_coal_burn", delay=0.15)  # every hit burns a coal
        if self.tool == "wire":
            audio.cue("sfx_nerve_twitch", delay=0.35)  # the nerve answers
        if self.model.finished:
            key = self.model.result_key()
            self.record = record(key, self.model.spare, self.model.used)
            if key == "crack":
                self.finish(key, stamp_text(self.record), bad=True, sound="sfx_bench_crack")
            else:
                self.finish(key, stamp_text(self.record), sound="sfx_bench_done")

    def skip(self) -> None:
        if self.model.spare and self.model.used == 0 and not self.busy and not self.charging:
            self.record = record("skip", True, 0)
            self.finish("skip", stamp_text(self.record))

    def update(self, dt):
        super().update(dt)
        if self.charging:
            self.charge_time += dt

    def handle_key(self, key):
        if pygame.K_1 <= key <= pygame.K_4:
            self.select(ORDER[key - pygame.K_1])
        elif key == pygame.K_SPACE:
            self.press()
        elif key == pygame.K_5:
            self.skip()

    def handle_key_up(self, key):
        if key == pygame.K_SPACE:
            self.release()

    def handle_mouse(self, kind, point, pressed):
        if kind == "up":
            self.release()
        if kind != "down":
            return
        for tool, rect in self.buttons:
            if rect.collidepoint(point):
                self.select(tool)
                return
        if self.skip_rect and self.skip_rect.collidepoint(point):
            self.skip()
        elif GRID.collidepoint(point):
            self.press()

    def hud_coal(self):
        return self.model.coal

    def dev_info(self):
        x, y = self.model.point
        d = distance(self.model.point, TARGET)
        hit = f"  golpe {self.progress:.2f}" if self.charging else ""
        return (f"banco: punto ({x:.1f},{y:.1f})  distancia {d:.2f}  carbón usado {self.model.used}"
                f"{hit}  resultado {self.model.result_key()}")

    # What the labels say, from the game.

    @property
    def day(self) -> int:
        return flow.CLOCK.get(self.scene, (1, ""))[0]

    def title(self) -> str:
        return "REPARAR EL BRAZO USADO" if self.model.spare else "ARMAR EL BRAZO"

    def piece(self) -> str:
        return "PIEZA: USADA" if self.model.spare else "PIEZA: NUEVA"

    def deviation(self) -> str:
        return f"{distance(self.model.point, TARGET):.2f} mm"

    def status(self) -> str:
        return "CARGA" if self.charging else "LISTO"

    def hint_parts(self) -> list[tuple[str, str]]:
        """(key, what it does) for the controls bar."""
        parts = [("1-4", "Herramienta"), ("ESPACIO", "Mantén y suelta")]
        if self.skip_rect:
            parts.append(("5", "No reparar"))
        return parts + [("ESC", "Pausa")]

    def bar_label(self) -> str:
        place = "BANCO DE INSPECCIÓN" if self.record else "TALLER AUTOMAIL"
        return f"{place} // TURNO {self.day:02d}"

    def card_title(self) -> str:
        return f"REGISTRO #{self.day:02d}-{'B' if self.model.spare else 'A'}"

    # Drawing.

    def to_screen(self, p):
        return (round(self.plane.x + p[0] * self.scale), round(self.plane.bottom - p[1] * self.scale))

    def lines(self, canvas, color, points, width=1, dotted=False):
        pts = [self.to_screen(p) for p in points]
        if dotted:
            for a, b in list(zip(pts, pts[1:]))[::2]:
                pygame.draw.line(canvas, color, a, b, width)
        elif len(pts) > 1:
            pygame.draw.lines(canvas, color, False, pts, width)

    def thumbnail(self, canvas, tool, box_rect, color):
        """The tool's own curve, from the point to its maximum, in its real direction (the file pulls
        down and left, back toward the start), fitted into `box_rect`."""
        t = TOOLS[tool]
        d = t.direction or (-math.sqrt(0.5), -math.sqrt(0.5))
        n = (-d[1], d[0])
        hi = t.reach[1]
        rel = [(q * d[0] + t.amplitude * t.shape(q / t.wavelength) * n[0],
                q * d[1] + t.amplitude * t.shape(q / t.wavelength) * n[1])
               for q in (hi * i / 24 for i in range(25))]
        xs, ys = [p[0] for p in rel], [p[1] for p in rel]
        k = min((box_rect.w - 5) / max(max(xs) - min(xs), 1e-6), (box_rect.h - 5) / max(max(ys) - min(ys), 1e-6))
        cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
        pts = [(round(box_rect.centerx + (x - cx) * k), round(box_rect.centery - (y - cy) * k)) for x, y in rel]
        pygame.draw.lines(canvas, color, False, pts, 1)

    def backdrop(self, canvas, p):
        """Ink everywhere but the HUD chips TextUI.draw_frame has just drawn (the board's dark room):
        the chips keep their pixels, so nothing about them changes across the fade."""
        ink = p[INK]
        band = hud.COINS
        canvas.fill(ink, (0, 0, W, band.y))
        canvas.fill(ink, (0, band.bottom, W, H - band.bottom))
        chips = []
        if self.scene not in flow.NO_HUD_SCENES:
            chips = [hud.COINS, hud.COAL, hud.FAMILY] + ([hud.CLOCK] if flow.clock(self.scene) else [])
            chips += [pygame.Rect(x, band.y, hud.VOICE_W, band.h) for x in hud.VOICE_X]
        x = 0
        for chip in sorted(chips, key=lambda r: r.x):
            canvas.fill(ink, (x, band.y, chip.x - x, band.h))
            x = chip.right
        canvas.fill(ink, (x, band.y, W - x, band.h))

    def arm(self, cracked: bool = False):
        """The forge's arm (the new one, or the worn spare), with the crack drawn on its own pixels."""
        key = cracked
        if key not in self._arms:
            mood = script.resolve(script.SCENES[self.scene].mood, self.state)
            image = art.load("arm_old" if self.model.spare else "arm_new", mood)
            if image is not None and cracked:
                image = image.copy()
                ink, keyed = self.palette()[INK], image.get_colorkey()
                mid = image.get_width() // 2
                for dx, y0, w, h in CRACK:
                    for x in range(mid + dx, mid + dx + w):
                        for y in range(y0, y0 + h):
                            if 0 <= x < image.get_width() and 0 <= y < image.get_height() \
                                    and tuple(image.get_at((x, y)))[:3] != tuple(keyed or (-1,))[:3]:
                                image.set_at((x, y), ink)
            self._arms[key] = image
        return self._arms[key]

    def draw_arm(self, canvas, p, center_x, top, cracked=False):
        image = self.arm(cracked)
        if image is not None:
            canvas.blit(image, (center_x - image.get_width() // 2, top))
        else:  # no art file: a plain steel limb
            canvas.fill(p[MID], (center_x - 12, top + 20, 24, 150))
            canvas.fill(p[LIGHT], (center_x - 12, top + 20, 4, 150))

    def draw(self, canvas, ui, c):
        p = self.palette()
        body = ui.body
        self.backdrop(canvas, p)
        if not self.record:  # the rules go with the strip once the stamp shows
            body.draw(canvas, RULES, p[LIGHT], RULES_LINE.x, RULES_LINE.y, RULES_LINE.h)
        self.client_strip(canvas, ui)
        self.draw_bench(canvas, ui, p)
        self.draw_brazier(canvas, body, p)
        self.draw_tools(canvas, body, p)
        if self.record:
            self.draw_record(canvas, ui, p)
        self.draw_bar(canvas, body, p)

    def draw_bench(self, canvas, ui, p):
        body = ui.body
        canvas.fill(p[SHADOW], SURFACE)
        pygame.draw.rect(canvas, p[INK], SURFACE, 1)
        canvas.fill(p[INK], HEADER)
        pygame.draw.rect(canvas, p[SHADOW], HEADER, 1)
        ui.story.draw(canvas, self.title(), p[LIGHT], HEADER.x + 5, HEADER.y + 2, 18)
        piece = self.piece()
        chip = pygame.Rect(0, HEADER.y + 5, body.width(piece) + 10, 12)
        chip.right = HEADER.right - 5
        box(canvas, body, chip, piece, p, ACCENT, INK, on_accent(p))
        canvas.fill(p[SHADOW], IRON)
        pygame.draw.rect(canvas, p[INK], IRON, 1)
        for x in (IRON.x + 4, IRON.right - 7):
            for y in (IRON.y + 4, IRON.bottom - 7):
                canvas.fill(p[INK], (x, y, 3, 3))

        # The arm on its dark card.
        canvas.fill(p[INK], ARM_CARD)
        pygame.draw.rect(canvas, p[MID], ARM_CARD, 1)
        pixels(canvas, 0, 0, LOOSE_RIVETS, p)
        self.draw_arm(canvas, p, ARM_CARD.centerx, ARM_CARD.y + 5)

        # The calibration plate: the blueprint.
        canvas.fill(p[MID], CALIBRATION)
        pygame.draw.rect(canvas, p[INK], CALIBRATION, 1)
        body.draw(canvas, "PLACA DE CALIBRACIÓN", p[INK], CALIBRATION.x + 5, CALIBRATION.y + 7, 8)
        status = self.status()
        rect = pygame.Rect(0, STATUS_Y, body.width(status) + 8, 12)
        rect.right = STATUS_RIGHT
        if self.charging:
            box(canvas, body, rect, status, p, ACCENT, INK, on_accent(p))
        elif self.model.can_use(self.tool) and not self.busy:
            box(canvas, body, rect, status, p, LIGHT, INK, INK)
        else:
            box(canvas, body, rect, status, p, MID, SHADOW, SHADOW)
        canvas.fill(p[INK], (CALIBRATION.x + 5, CALIBRATION.y + 19, CALIBRATION.w - 10, 1))
        self.draw_plane(canvas, p)
        canvas.fill(p[SHADOW], READOUT)
        pygame.draw.rect(canvas, p[INK], READOUT, 1)
        body.draw(canvas, "DESVÍO:", p[LIGHT], READOUT.x + 5, READOUT.y + 3, 8)
        value = self.deviation()
        body.draw(canvas, value, p[ACCENT], READOUT.right - 5 - body.width(value), READOUT.y + 3, 8)

    def draw_plane(self, canvas, p):
        canvas.fill(p[INK], GRID)
        pygame.draw.rect(canvas, p[SHADOW], GRID, 1)
        for i in range(int(SIZE) + 1):
            x = round(self.plane.x + i * self.scale)
            y = round(self.plane.bottom - i * self.scale)
            pygame.draw.line(canvas, p[SHADOW], (x, self.plane.y), (x, self.plane.bottom))
            pygame.draw.line(canvas, p[SHADOW], (self.plane.x, y), (self.plane.right, y))

        cx, cy = self.to_screen(TARGET)
        pygame.draw.circle(canvas, p[LIGHT], (cx, cy), round(TARGET_RADIUS * self.scale), 1)
        canvas.fill(p[LIGHT], (cx - 5, cy, 11, 1))
        canvas.fill(p[LIGHT], (cx, cy - 5, 1, 11))
        sx, sy = self.to_screen(self.model.start)
        pygame.draw.rect(canvas, p[MID], pygame.Rect(sx - 2, sy - 2, 5, 5), 1)
        self.lines(canvas, p[MID], self.model.trail, width=2)

        # The preview: where the selected tool can take the point (minimum to maximum).
        if self.model.can_use(self.tool) and not self.busy:
            lo, hi = TOOLS[self.tool].reach
            self.lines(canvas, p[MID], self.model.path(self.tool, lo, 16), dotted=True)
            self.lines(canvas, p[LIGHT], self.model.path(self.tool, hi, 32, frm=lo), dotted=not self.charging)
            if self.charging:
                q = self.progress
                self.lines(canvas, p[ACCENT], self.model.path(self.tool, q, 32), width=2)
                pygame.draw.circle(canvas, p[ACCENT], self.to_screen(self.model.at(self.tool, q)), 4, 1)
        px, py = self.to_screen(self.model.point)
        canvas.fill(p[INK], (px - 3, py - 3, 7, 7))
        canvas.fill(p[ACCENT], (px - 2, py - 2, 5, 5))

    def draw_brazier(self, canvas, body, p):
        canvas.fill(p[SHADOW], BRAZIER)
        pygame.draw.rect(canvas, p[INK], BRAZIER, 1)
        canvas.fill(p[INK], POT)
        pixels(canvas, POT.x, POT.y, POT_PIXELS, p)
        x = COAL_X + body.draw(canvas, "CARBÓN: ", p[LIGHT], COAL_X, COAL_Y, 8)
        body.draw(canvas, str(self.model.coal), p[ACCENT], x, COAL_Y, 8)
        for k in range(min(self.model.coal, (HEARTH.x - 4 - COAL_X) // LUMP_PITCH)):
            lump = pygame.Rect(COAL_X + k * LUMP_PITCH, LUMP_Y, LUMP_W, LUMP_H)
            canvas.fill(p[INK], lump)
            canvas.fill(p[MID], (lump.x, lump.y, lump.w, 1))
            canvas.fill(p[MID], (lump.x, lump.y, 1, lump.h))
        box(canvas, body, HEARTH, "HOGAR", p, INK, MID, ACCENT)

    def draw_tools(self, canvas, body, p):
        canvas.fill(p[SHADOW], TOOLBOX)
        pygame.draw.rect(canvas, p[INK], TOOLBOX, 1)
        body.draw(canvas, "HERRAMIENTAS", p[LIGHT], TOOLBOX.x + 5, TOOLBOX.y + 5, 8)
        body.draw(canvas, "[1-4]", p[ACCENT], TOOLBOX.right - 5 - body.width("[1-4]"), TOOLBOX.y + 5, 8)
        canvas.fill(p[INK], (TOOLBOX.x + 5, TOOLBOX.y + 15, TOOLBOX.w - 10, 1))
        if self.skip_rect:
            enabled = self.model.used == 0 and not self.busy
            box(canvas, body, self.skip_rect, "[5] No reparar: guardar el carbón", p, INK,
                MID if enabled else SHADOW, LIGHT if enabled else MID)
        for i, (tool, rect) in enumerate(self.buttons):
            chosen, usable = tool == self.tool, self.model.can_use(tool)
            if chosen:    # the accent fill; its name dims when the tool can't be used now
                fill, name, note = ACCENT, on_accent(p) if usable else SHADOW, SHADOW
            elif usable:
                fill, name, note = MID, INK, SHADOW
            else:         # no coal, or the file at the start
                fill, name, note = SHADOW, MID, MID
            canvas.fill(p[fill], rect)
            pygame.draw.rect(canvas, p[INK], rect, 1)
            bevel(canvas, rect, p)
            name, note = p[name], p[note]
            icon = pygame.Rect(rect.x + 5, rect.y + 11, 16, 16)
            canvas.fill(p[INK], icon)
            pixels(canvas, icon.x, icon.y, TOOL_ICONS[tool], p, None if usable else {LIGHT: MID, ACCENT: MID})
            body.draw(canvas, f"[{i + 1}] {TOOLS[tool].label}", name, rect.x + 25, rect.y + 11, 8)
            body.draw(canvas, TOOL_NOTES[tool], note, rect.x + 25, rect.y + 19, 8)
            curve = pygame.Rect(rect.right - 37, rect.y + 11, 32, 16)
            canvas.fill(p[INK], curve)
            self.thumbnail(canvas, tool, curve, p[ACCENT] if usable else p[SHADOW])

    def bar_parts(self) -> list[tuple[str, bool]]:
        """The controls bar's (text, is_key) parts for uikit.bar; the record card's place label instead."""
        if self.record:
            return [(self.bar_label(), False)]
        parts = []
        for key, what in self.hint_parts():
            parts += [(f"[{key}]", True), (f"{what}   ", False)]
        return parts

    def draw_bar(self, canvas, body, p):
        """The boards' bottom bar (uikit.bar): the keys on the left, the workshop and day on the right."""
        uikit.bar(canvas, body, self.bar_parts(), p, right=None if self.record else self.bar_label())

    def draw_record(self, canvas, ui, p):
        """The result stamp: the bench gives way to its record card (the dark room around it, as on the
        board), with the arm and the stamp on the card's mat."""
        body, rec = ui.body, self.record
        canvas.fill(p[INK], (0, SURFACE.y, W, BAR.y - SURFACE.y))
        canvas.fill(p[MID], CARD)
        bevel(canvas, CARD.inflate(2, 2), p)
        canvas.fill(p[LIGHT], CARD_HEADER)
        pygame.draw.rect(canvas, p[INK], CARD_HEADER, 1)
        body.draw(canvas, self.card_title(), p[INK], CARD_HEADER.x + 5, CARD_HEADER.y + 5, 8)
        fill, color = {"done": (ACCENT, on_accent(p)), "crack": (SHADOW, LIGHT), "skip": (MID, INK)}[rec.kind]
        chip = pygame.Rect(0, CARD_HEADER.y + 3, body.width(rec.chip) + 8, 12)
        chip.right = CARD_HEADER.right - 5
        box(canvas, body, chip, rec.chip, p, fill, INK, color)
        canvas.fill(p[SHADOW], MAT)
        pygame.draw.rect(canvas, p[INK], MAT, 1)
        if rec.kind == "crack":
            pixels(canvas, MAT.x, MAT.y, ASH, p)
        self.draw_arm(canvas, p, MAT.centerx, MAT.y + 10, cracked=rec.kind == "crack")

        # The stamp: the title in the story font, its line under it in the body font.
        fill, color, ring = {"done": (ACCENT, on_accent(p), ACCENT), "crack": (SHADOW, LIGHT, INK),
                             "skip": (LIGHT, INK, INK)}[rec.kind]
        width = max(ui.story.width(rec.title), body.width(rec.line) if rec.line else 0) + 18
        plate = pygame.Rect(0, 0, width, 32 if rec.line else 22)
        plate.center = STAMP_CENTER
        pygame.draw.rect(canvas, p[ring], plate.inflate(4, 4), 1)
        canvas.fill(p[fill], plate)
        pygame.draw.rect(canvas, p[INK], plate, 1)
        ui.story.draw(canvas, rec.title, p[color], plate.centerx - ui.story.width(rec.title) // 2, plate.y + 2, 18)
        if rec.line:
            body.draw(canvas, rec.line, p[color], plate.centerx - body.width(rec.line) // 2, plate.y + 20, 10)
