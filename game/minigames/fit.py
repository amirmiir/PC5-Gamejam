"""Attach (fit): seat the arm on the customer's studs, then tighten each bolt with the wrench.

1. Align: drag the arm (mouse or arrows) and turn it (Q/E) until the holes of its plate sit on
   the studs of the shoulder port. Each customer has his own stud pattern, asymmetric like a key.
2. Seat (ENTER): the nerve connection. Every stud under a hole engages. A stud left in the air
   is forced: it bleeds, and the customer reacts.
3. Tighten: hold the mouse or SPACE and the wrench turns; when the torque reaches the zone the
   bolt shines and clicks. Release then. Too early: it comes loose, tighten again. Too late, or
   past the limit: too tight, it bleeds.

Pain (each forced stud, each bolt too tight) makes the customer tremble: the shoulder sways
wider and faster, and the wrench is harder to control. One early mistake makes the rest harder.
The result is the same as the old needle: m0..m3 (too-tight or forced bolts), so the rules
and the infection risk don't change.
"""

import math

import pygame

from game import art, audio, figures, rules, script, uikit
from game.minigames.attach import spare_fit
from game.minigames.base import BLOOD, CONTENT_Y, Minigame
from game.uikit import ACCENT, INK, LIGHT, MID, SHADOW

# The customer's port: stud offsets (px) from its center. Asymmetric, like a key: the studs sit
# at clearly different distances from the center (more than SNAP apart), so only one angle
# catches every stud, within about ±11° (the worn spare's two studs fit two ways, 180° apart).
PATTERNS = {
    "soldier": ((0, -26), (-12, 14), (12, 14)),  # the army's standard port: a tall triangle
    "elder": ((0, -28), (-19, 6), (9, 9)),       # older, irregular
    "spare": ((-16, -10), (16, 10)),             # the worn spare's adapter ring
}
PORT = (104, 204)              # the port's center on the canvas
START_POSE = (262, 262, -20.0)  # where the arm lies on the bench: x, y, degrees
SNAP = 5.0                     # px: a hole this close to a stud catches it
SWAY = (1.2, 2.2)              # tremor amplitude in px: base, plus per pain
SWAY_HZ = (0.35, 0.25)         # tremor frequency: base, plus per pain
TORQUE_RATE = (0.8, 0.3)       # torque per second: base, plus per pain
JITTER = (0.015, 0.035)        # wobble of the wrench's reading: base, plus per pain
ZONE_CENTER = 0.72             # the right torque; 1.0 strips the bolt
ZONE = {"good": 0.22, "ok": 0.15, "poor": 0.10}  # the zone's width, from the fit
MOVE_STEP, TURN_STEP = 3, 3.0  # one key press
MOVE_SPEED, TURN_SPEED = 90, 60.0  # holding a key, per second


def rotate(point, degrees):
    a = math.radians(degrees)
    x, y = point
    return (x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a))


class FitModel:
    """The fitting's rules, without pygame. Its result is the key of a scene option."""

    def __init__(self, pattern: str, fit: str | None):
        self.offsets = PATTERNS[pattern]
        self.total = len(self.offsets)
        self.zone = ZONE.get(fit or "poor", ZONE["poor"])
        self.x, self.y, self.angle = START_POSE
        self.t = 0.0
        self.pain = 0
        self.phase = "align"          # align, tighten, done
        self.forced = 0
        self.bolts: dict[int, str | None] = {}  # engaged stud -> None (to do), "clean" or "tight"
        self.torque = 0.0
        self.turning = False

    # The customer trembles more with pain.

    def sway(self) -> tuple[float, float]:
        amp = SWAY[0] + SWAY[1] * self.pain
        w = 2 * math.pi * (SWAY_HZ[0] + SWAY_HZ[1] * self.pain)
        return (amp * math.sin(w * self.t), amp * math.sin(1.37 * w * self.t))

    def port(self) -> tuple[float, float]:
        sx, sy = self.sway()
        return (PORT[0] + sx, PORT[1] + sy)

    def studs(self) -> list[tuple[float, float]]:
        px, py = self.port()
        return [(px + dx, py + dy) for dx, dy in self.offsets]

    def holes(self) -> list[tuple[float, float]]:
        if self.phase != "align":  # seated: the arm moves with the shoulder
            return self.studs()
        return [(self.x + hx, self.y + hy) for hx, hy in (rotate(o, self.angle) for o in self.offsets)]

    def catches(self) -> list[int]:
        """The studs a hole sits on right now (each hole catches one stud at most)."""
        free = list(self.holes())
        caught = []
        for i, stud in enumerate(self.studs()):
            near = [h for h in free if math.dist(h, stud) <= SNAP]
            if near:
                free.remove(min(near, key=lambda h: math.dist(h, stud)))
                caught.append(i)
        return caught

    # Step 1: align.

    def move(self, dx: float, dy: float) -> None:
        if self.phase == "align":
            self.x, self.y = self.x + dx, self.y + dy

    def move_to(self, x: float, y: float) -> None:
        if self.phase == "align":
            self.x, self.y = x, y

    def turn(self, degrees: float) -> None:
        if self.phase == "align":
            self.angle = (self.angle + degrees) % 360

    # Step 2: seat.

    def seat(self) -> int:
        """Push the arm in. Returns how many studs were forced (left in the air)."""
        if self.phase != "align":
            return 0
        caught = self.catches()
        self.forced = self.total - len(caught)
        self.pain += self.forced
        self.bolts = {i: None for i in caught}
        self.phase = "tighten" if caught else "done"
        return self.forced

    # Step 3: tighten.

    @property
    def current(self) -> int | None:
        return next((i for i, state in self.bolts.items() if state is None), None)

    @property
    def rate(self) -> float:
        return TORQUE_RATE[0] + TORQUE_RATE[1] * self.pain

    def reading(self) -> float:
        """What the wrench shows: the torque, wobbling with the customer's tremor."""
        wobble = (JITTER[0] + JITTER[1] * self.pain) * math.sin(2 * math.pi * 3.1 * self.t)
        return self.torque + wobble if self.turning else self.torque

    def zone_bounds(self) -> tuple[float, float]:
        return ZONE_CENTER - self.zone / 2, ZONE_CENTER + self.zone / 2

    def in_zone(self) -> bool:
        lo, hi = self.zone_bounds()
        return self.turning and lo <= self.reading() <= hi

    def press(self) -> None:
        if self.phase == "tighten" and not self.turning:
            self.turning, self.torque = True, 0.0

    def release(self) -> str | None:
        """'clean', 'loose' (tighten again) or 'tight' (it bleeds)."""
        if not self.turning:
            return None
        lo, hi = self.zone_bounds()
        value = self.reading()
        self.turning = False
        if value < lo:
            self.torque = 0.0
            return "loose"
        return self._lock("clean" if value <= hi else "tight")

    def _lock(self, result: str) -> str:
        self.bolts[self.current] = result
        self.torque = 0.0
        self.turning = False
        if result == "tight":
            self.pain += 1
        if self.current is None:
            self.phase = "done"
        return result

    def update(self, dt: float) -> str | None:
        """Advance time. Returns 'tight' if the wrench went past the limit and stripped a bolt."""
        self.t += dt
        if self.turning:
            self.torque += self.rate * dt
            if self.torque >= 1.0:
                return self._lock("tight")
        return None

    # The result.

    @property
    def misses(self) -> int:
        return min(self.forced + sum(1 for s in self.bolts.values() if s == "tight"), self.total)

    @property
    def finished(self) -> bool:
        return self.phase == "done"

    def result_key(self) -> str | None:
        return f"m{self.misses}" if self.finished else None


# The arm as five rectangles along its axis, from the plate: (start, end, half width) in px.
SEGMENTS = (("bíceps", 30, 92, 14), ("codo", 92, 106, 9), ("antebrazo", 106, 166, 11),
            ("muñeca", 166, 174, 6), ("mano", 174, 200, 10))
PLATE_RADIUS = 30

# The look: the Penpot boards "M2 · Acoplar" (page "Stitch · Pantallas FIXER") ÷ 3, in the day
# palette's indices 0–4 and BLOOD. Only the drawing: the hit areas above and in FitGame stay.
BAND_BOTTOM = 153                         # ink from y 0 to 152 (the HUD chips, the strip, the panel)
RULES_POS = (9, 70)                       # the rules line, body font, light
NAME_POS = (9, 92)                        # the customer's name plate (accent)
LINE_BOX = pygame.Rect(9, 107, 321, 24)   # his line, story font, ink on light
PANEL = pygame.Rect(334, 91, 138, 58)     # 1 px mid frame: head, torque, bolts
HEAD = pygame.Rect(339, 96, 48, 48)       # the head crop from his bust
DIAL_CENTER = (430, 126)                  # the torque arc's center (the needle's knob)
DIAL_RADII = (16, 21)                     # the arc's inner and outer radius
NEEDLE = 15
BOLTS_BOX = pygame.Rect(392, 133, 77, 12)  # "PERNOS" and one square per bolt
BOLT_SIZE, BOLT_PITCH = 6, 8
SEAMS = (153, 180, 208, 237, 265, 292, 321)  # the table's 1 px ink seams; planks mid, shadow, ...
TABLE_BOTTOM = uikit.BAR.y                # 347: the controls bar under it
# The arm art (arm_new / arm_old, 100×200, shoulder up, hand down): the point that sits on the
# plate's center, and the shoulder-to-hand direction in degrees (0 = right, 90 = down).
ARM_RIG = {"arm_new": ((62, 23), 106.0), "arm_old": ((79, 23), 107.0)}
ANGLE_STEP = 2                            # the rotated art is cached every 2°
# The stump, relative to the port's center. Khalil: skin tapering into the port, burns in accent.
KHALIL_TOP = ((-140, -38), (-56, -38), (-40, -35))
KHALIL_BOTTOM = ((-50, 30), (-140, 30))
KHALIL_END = {"ring": ((-12, -27), (-12, 24)), "octagon": ((-17, -20), (-17, 19))}
KHALIL_UNDER = 10                         # the underside (shadow) from this row down
BURNS = ((-78, -19, 14, 3), (-70, -16, 10, 3), (-40, -10, 6, 3), (-46, -7, 12, 3))
# The soldier: the uniform sleeve, its cuff and a bandage (x, y, w, h, index).
SOLDIER_STUMP = ((-140, -31, 70, 3, INK), (-140, -28, 70, 56, SHADOW), (-140, 28, 70, 3, INK),
                 (-70, -31, 10, 62, MID), (-70, -31, 10, 3, INK), (-70, 28, 10, 3, INK),
                 (-60, -31, 3, 62, INK),
                 (-57, -28, 45, 3, INK), (-57, -25, 45, 37, LIGHT), (-57, 12, 45, 12, MID), (-57, 24, 45, 3, INK))
# The port: the new arm's round ring (radius, index, painted outside in), the worn spare's octagonal
# adapter (rects, as on the boards).
RING = ((33, INK), (31, SHADOW), (22, INK), (19, SHADOW))
OCTAGON = (((-22, -16, 44, 32), INK), ((-19, -21, 38, 42), INK), ((-15, -26, 30, 52), INK),
           ((-19, -14, 38, 28), MID), ((-17, -19, 34, 38), MID), ((-13, -23, 26, 46), MID),
           ((-15, -12, 30, 24), SHADOW), ((-12, -17, 24, 34), SHADOW))


def dial_angle(value: float) -> float:
    """Where a torque sits on the arc, in degrees: 180 at 0 (left), 90 at ZONE_CENTER (top),
    0 at 1.0, the limit (right)."""
    v = min(max(value, 0.0), 1.0)
    if v <= ZONE_CENTER:
        return 180 - 90 * v / ZONE_CENTER
    return 90 - 90 * (v - ZONE_CENTER) / (1 - ZONE_CENTER)


def on_circle(center, radius: float, degrees: float) -> tuple[int, int]:
    a = math.radians(degrees)
    return (round(center[0] + radius * math.cos(a)), round(center[1] - radius * math.sin(a)))


def arc_band(canvas, color, center, radii, a0: float, a1: float) -> None:
    """A filled band of the arc from a0 down to a1 degrees (no antialias)."""
    steps = max(1, math.ceil(abs(a0 - a1) / 4))
    angles = [a0 + (a1 - a0) * k / steps for k in range(steps + 1)]
    points = [on_circle(center, radii[1], a) for a in angles] + [on_circle(center, radii[0], a) for a in reversed(angles)]
    pygame.draw.polygon(canvas, color, points)


def head_crop(bust: pygame.Surface, size: int = 48) -> pygame.Surface:
    """The head: a size×size square from the top of the bust, centered on the top rows' ink."""
    whole = bust.get_bounding_rect()
    top = whole.top
    rows = bust.subsurface(pygame.Rect(0, top, bust.get_width(), min(28, bust.get_height() - top)))
    cx = rows.get_bounding_rect().centerx if whole.h else bust.get_width() // 2
    crop = pygame.Rect(cx - size // 2, max(0, top - 2), size, size).clamp(bust.get_rect())
    return bust.subsurface(crop).copy()


def pain_cue(who: str | None, misses: int) -> str:
    """sfx_pain_<who> for the first miss, _repeat_ for the second, _strong_ from the third."""
    who = who if who in (rules.ELDER, rules.SOLDIER) else rules.SOLDIER
    kind = "sfx_pain_" if misses <= 1 else "sfx_pain_repeat_" if misses == 2 else "sfx_pain_strong_"
    return kind + who


class FitGame(Minigame):
    def __init__(self, state, scene):
        super().__init__(state, scene)
        self.spare = scene == "ATTACH_2"
        self.who = script.other(state) if self.spare else state.first
        pattern = "spare" if self.spare else (self.who or "soldier")
        self.model = FitModel(pattern, spare_fit(state.spare) if self.spare else state.fit)
        self.drag: tuple[float, float] | None = None
        self.react = 0.0  # seconds left of the customer's reaction
        self.clicked = False  # the wrench already clicked in this turn
        self.seat_rect = pygame.Rect(348, CONTENT_Y, 116, 24)  # a click here seats (not drawn: the panel)
        self.pain_y = CONTENT_Y + 52
        self.arm_id = "arm_old" if self.spare else "arm_new"
        self._rotated: dict[tuple, pygame.Surface] = {}  # (art, mood, angle step) -> rotated arm
        self._head: pygame.Surface | None = None

    # Input.

    def seat(self) -> None:
        if self.busy or self.model.phase != "align":
            return
        forced = self.model.seat()
        audio.cue("sfx_seat")
        audio.cue("sfx_breath_hiss")
        if forced:
            self.hurt()
            audio.cue("sfx_bolt_tight")
        self.check_done()

    def press(self) -> None:
        if not self.busy and self.model.phase == "tighten" and not self.model.turning:
            self.model.press()
            self.clicked = False
            audio.loop("sfx_wrench")

    def release(self) -> None:
        if not self.model.turning:
            return
        audio.stop_loop("sfx_wrench")
        self.after_bolt(self.model.release())

    def after_bolt(self, result: str | None) -> None:
        if result == "clean":
            audio.cue("sfx_bolt_clean")
        elif result == "tight":
            audio.stop_loop("sfx_wrench")
            audio.cue("sfx_bolt_tight")
            self.hurt()
        self.check_done()

    def hurt(self) -> None:
        """The man on the table: a grunt for the first bolt too tight, worse for the next ones."""
        self.react = 0.8
        audio.cue(pain_cue(self.who, self.model.misses))

    def check_done(self) -> None:
        if self.model.finished and not self.busy:
            misses = self.model.misses
            audio.cue("sfx_servo_old" if self.spare else "sfx_servo_new", delay=0.4)
            if not misses:
                audio.cue("sfx_breath_relief", delay=0.8)
            if misses:
                self.finish(self.model.result_key(), f"SANGRA · riesgo {rules.infection_risk(misses)}%", bad=True)
            else:
                self.finish(self.model.result_key(), "SIN SANGRADO")

    def handle_key(self, key):
        m = self.model
        if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self.seat()
        elif key == pygame.K_SPACE:
            self.press()
        elif key == pygame.K_q:
            m.turn(-TURN_STEP)
        elif key == pygame.K_e:
            m.turn(TURN_STEP)
        elif key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_UP, pygame.K_DOWN):
            dx = (key == pygame.K_RIGHT) - (key == pygame.K_LEFT)
            dy = (key == pygame.K_DOWN) - (key == pygame.K_UP)
            m.move(dx * MOVE_STEP, dy * MOVE_STEP)

    def handle_key_up(self, key):
        if key == pygame.K_SPACE:
            self.release()

    def handle_mouse(self, kind, point, pressed):
        m = self.model
        if kind == "down":
            if m.phase == "align":
                if self.seat_rect.collidepoint(point):
                    self.seat()
                else:
                    self.drag = (m.x - point[0], m.y - point[1])
            else:
                self.press()
        elif kind == "move" and self.drag and pressed:
            m.move_to(point[0] + self.drag[0], point[1] + self.drag[1])
        elif kind == "up":
            self.drag = None
            self.release()

    def update(self, dt):
        super().update(dt)
        if self.busy:
            return
        self.react = max(0.0, self.react - dt)
        try:
            keys = pygame.key.get_pressed()  # holding a key keeps moving or turning
        except pygame.error:
            keys = None
        if keys is not None and self.model.phase == "align":
            dx = keys[pygame.K_RIGHT] - keys[pygame.K_LEFT]
            dy = keys[pygame.K_DOWN] - keys[pygame.K_UP]
            self.model.move(dx * MOVE_SPEED * dt, dy * MOVE_SPEED * dt)
            self.model.turn((keys[pygame.K_e] - keys[pygame.K_q]) * TURN_SPEED * dt)
        stripped = self.model.update(dt)
        if stripped:
            self.after_bolt(stripped)
        elif self.model.in_zone() and not self.clicked:
            self.clicked = True
            audio.cue("sfx_torque_click")

    def dev_info(self):
        m = self.model
        lo, hi = m.zone_bounds()
        return (f"acoplar: fase {m.phase}  enganchados {len(m.catches())}/{m.total}  dolor {m.pain}  "
                f"llave {m.reading():.2f} (zona {lo:.2f}-{hi:.2f})  fallas {m.misses}")

    # Drawing (Penpot "M2 · Acoplar"; the constants are above FitGame).

    def mood(self) -> str:
        return script.resolve(script.SCENES[self.scene].mood, self.state)

    def shake(self) -> tuple[int, int]:
        if not self.react:
            return (0, 0)
        return (round(3 * math.sin(self.react * 60)), 0)

    def seated_angle(self) -> float:
        return 0.0  # once seated, the arm hangs from the port in its true orientation

    def arm_pose(self) -> tuple[tuple[float, float], float]:
        """The plate's center on the canvas (with the reaction's shake) and the arm's angle."""
        m = self.model
        origin, angle = ((m.x, m.y), m.angle) if m.phase == "align" else (m.port(), self.seated_angle())
        sx, sy = self.shake()
        return (origin[0] + sx, origin[1] + sy), angle

    def arm_polygon(self, start, end, half):
        """One of the placeholder arm's rectangles (no art file), along the arm's axis."""
        origin, angle = self.arm_pose()
        corners = [(start, -half), (end, -half), (end, half), (start, half)]
        return [(origin[0] + px, origin[1] + py) for px, py in (rotate(c, angle) for c in corners)]

    def arm_sprite(self) -> tuple[pygame.Surface, pygame.Rect] | None:
        """The arm art turned to the arm's angle (nearest neighbour, so the palette stays; cached
        every ANGLE_STEP°) and where it goes, with its rig point on the plate. None without the file."""
        mood = self.mood()
        image = art.load(self.arm_id, mood)
        if image is None:
            return None
        origin, angle = self.arm_pose()
        w, h = image.get_size()
        pivot, axis = ARM_RIG.get(self.arm_id, ((w / 2, 20), 90.0))
        step = round(angle / ANGLE_STEP) * ANGLE_STEP % 360
        turn = axis - step  # pygame turns counterclockwise; the model's angles go clockwise
        key = (self.arm_id, mood, step)
        if key not in self._rotated:
            self._rotated[key] = pygame.transform.rotate(image, turn)
        sprite = self._rotated[key]
        vx, vy = pivot[0] - w / 2, pivot[1] - h / 2
        a = math.radians(turn)
        rx, ry = vx * math.cos(a) + vy * math.sin(a), -vx * math.sin(a) + vy * math.cos(a)
        return sprite, sprite.get_rect(center=(round(origin[0] - rx), round(origin[1] - ry)))

    def head(self) -> pygame.Surface:
        """The customer's head, 48×48, from his bust in the palette's own colors (no tint)."""
        if self._head is None:
            who, mood = self.who or rules.SOLDIER, self.mood()
            image = art.load(f"bust_{who}", mood)
            self._head = head_crop(figures.fit(image) if image is not None else figures.bust(who, mood), HEAD.w)
        return self._head

    def arm_tag(self) -> str:
        return "BRAZO USADO" if self.spare else "BRAZO NUEVO"

    def bolt_states(self) -> list[str]:
        """One per bolt, in stud order: 'pending', 'clean' or 'blood' (too tight, or forced)."""
        m = self.model
        if m.phase == "align":
            return ["pending"] * m.total
        states = []
        for i in range(m.total):
            state = m.bolts[i] if i in m.bolts else "forced"
            states.append("pending" if state is None else "clean" if state == "clean" else "blood")
        return states

    def bolt_rects(self) -> list[pygame.Rect]:
        n = self.model.total
        right = BOLTS_BOX.right - 4 - BOLT_SIZE
        y = BOLTS_BOX.y + (BOLTS_BOX.h - BOLT_SIZE) // 2
        return [pygame.Rect(right - (n - 1 - i) * BOLT_PITCH, y, BOLT_SIZE, BOLT_SIZE) for i in range(n)]

    def bar_parts(self) -> list[tuple[str, bool]]:
        """The controls bar's (text, is_key) parts: the game's real keys."""
        if self.model.phase == "align":
            keys = [("ARRASTRA/FLECHAS", "Mover"), ("Q/E", "Girar"), ("ENTER", "Encajar")]
        else:
            keys = [("ESPACIO/CLIC", "Mantén y suelta con la chispa")]
        parts = []
        for key, what in keys + [("ESC", "Ajustes")]:
            parts += [(f"[{key}]", True), (f"{what}   ", False)]
        return parts

    def client_strip(self, canvas, ui) -> pygame.Rect | None:
        """The board's client strip: the name on an accent plate at (9,92), the line in the story
        font, ink, in a light box under it. Nothing when script.reaction says nothing."""
        self.bark()
        reaction = self.reaction()
        if reaction is None:
            return None
        p = self.palette()
        speaker, line = reaction
        uikit.plate(canvas, ui.body, speaker.upper(), *NAME_POS, p)
        canvas.fill(p[LIGHT], LINE_BOX)
        ui.story.draw(canvas, line, p[INK], LINE_BOX.x + 4, LINE_BOX.y + 3, 18)
        return LINE_BOX

    def draw(self, canvas, ui, c):
        m, p = self.model, self.palette()
        sx, sy = self.shake()
        self.draw_table(canvas, p)

        # The customer's stump and port (they sway with the tremor).
        px, py = m.port()
        cx, cy = round(px) + sx, round(py) + sy
        self.draw_stump(canvas, p, cx, cy)
        if self.react:
            ui.story.draw(canvas, "«¡Ah!»", BLOOD, 8, BAND_BOTTOM + 3, 18)

        # The arm: the art (or the placeholder plate), then the code-drawn plate and holes on top.
        sprite = self.arm_sprite()
        if sprite is not None:
            canvas.blit(*sprite)
        else:
            for _, start, end, half in SEGMENTS:
                poly = self.arm_polygon(start, end, half)
                pygame.draw.polygon(canvas, p[LIGHT], poly)
                pygame.draw.polygon(canvas, p[INK], poly, 1)
        center, _ = self.arm_pose()
        pygame.draw.circle(canvas, p[INK], (round(center[0]), round(center[1])), PLATE_RADIUS, 2)
        self.draw_studs(canvas, p, sx, sy)

        # The UI over the table: the arm, dragged up, passes under it.
        canvas.fill(p[INK], (0, 0, canvas.get_width(), BAND_BOTTOM))
        self.draw_tag(canvas, ui, p)
        who = script.OF.get(self.who, "")
        ui.body.draw(canvas, f"Alinea los agujeros con los pernos {who}. Encajar con uno al aire duele y sangra.",
                     p[LIGHT], *RULES_POS, 11)
        self.client_strip(canvas, ui)
        self.draw_panel(canvas, ui, p)
        ui.draw_chips(canvas, self.scene, self.state, p)
        uikit.bar(canvas, ui.body, self.bar_parts(), p, right="FIXER // TALLER", right_index=ACCENT)
        self.draw_stamp(canvas, ui, c)

    def draw_table(self, canvas, p):
        w = canvas.get_width()
        for i, y in enumerate(SEAMS):
            bottom = SEAMS[i + 1] if i + 1 < len(SEAMS) else TABLE_BOTTOM
            canvas.fill(p[INK], (0, y, w, 1))
            canvas.fill(p[MID if i % 2 == 0 else SHADOW], (0, y + 1, w, bottom - y - 1))

    def draw_stump(self, canvas, p, cx, cy):
        """The shoulder and the upper arm, from the left edge into the port. No torso."""
        port = "octagon" if self.spare else "ring"
        if self.who == rules.ELDER:
            end_top, end_bottom = KHALIL_END[port]
            top = [(cx + x, cy + y) for x, y in KHALIL_TOP + (end_top,)]
            bottom = [(cx + x, cy + y) for x, y in (end_bottom,) + KHALIL_BOTTOM]
            skin = top + bottom
            pygame.draw.polygon(canvas, p[MID], skin)
            clip = canvas.get_clip()
            canvas.set_clip(pygame.Rect(0, cy + KHALIL_UNDER, canvas.get_width(), 60).clip(clip))
            pygame.draw.polygon(canvas, p[SHADOW], skin)
            canvas.set_clip(clip)
            canvas.fill(p[MID], (cx - 71, cy + KHALIL_UNDER, 21, 1))
            for x, y, w, h in BURNS:
                canvas.fill(p[ACCENT], (cx + x, cy + y, w, h))
            pygame.draw.lines(canvas, p[INK], False, top, 2)
            pygame.draw.lines(canvas, p[INK], False, bottom, 2)
        else:
            for x, y, w, h, index in SOLDIER_STUMP:
                canvas.fill(p[index], (cx + x, cy + y, w, h))
        if port == "ring":
            for radius, index in RING:
                pygame.draw.circle(canvas, p[index], (cx, cy), radius)
        else:
            for (x, y, w, h), index in OCTAGON:
                canvas.fill(p[index], (cx + x, cy + y, w, h))

    def draw_studs(self, canvas, p, sx, sy):
        """The port's studs (light, then by bolt: mid to do, light clean, BLOOD tight or forced),
        the plate's holes while aligning, and the bolt being tightened."""
        m = self.model
        for i, stud in enumerate(m.studs()):
            x, y = round(stud[0]) + sx, round(stud[1]) + sy
            if m.phase == "align":
                fill = LIGHT
            elif i not in m.bolts:  # forced: left in the air, it bleeds
                fill = BLOOD
                canvas.fill(BLOOD, (x - 5, y - 6, 1, 1))
                canvas.fill(BLOOD, (x - 6, y - 5, 2, 2))
            else:
                fill = {None: MID, "clean": LIGHT}.get(m.bolts[i], BLOOD)
            canvas.fill(p[INK], (x - 3, y - 3, 6, 6))
            canvas.fill(fill if fill == BLOOD else p[fill], (x - 2, y - 2, 4, 4))
            canvas.fill(p[INK], (x - 1, y - 1, 2, 2))
        if m.phase == "align":
            for hole in m.holes():
                pos = (round(hole[0]) + sx, round(hole[1]) + sy)
                near = any(math.dist(hole, stud) <= SNAP for stud in m.studs())
                pygame.draw.circle(canvas, p[ACCENT] if near else p[INK], pos, 5 if near else 4, 2)

        # The bolt being tightened: a spark when the torque is right.
        if m.phase == "tighten" and m.current is not None:
            stud = m.studs()[m.current]
            pos = (round(stud[0]) + sx, round(stud[1]) + sy)
            pygame.draw.circle(canvas, p[ACCENT], pos, 8, 1)
            if m.in_zone():
                for dx, dy in ((0, -13), (0, 13), (-13, 0), (13, 0), (-9, -9), (9, 9), (-9, 9), (9, -9)):
                    pygame.draw.line(canvas, p[ACCENT], (pos[0] + dx // 2, pos[1] + dy // 2),
                                     (pos[0] + dx, pos[1] + dy), 1)

    def draw_tag(self, canvas, ui, p):
        text = self.arm_tag()
        rect = pygame.Rect(0, 0, ui.body.width(text) + 8, 11)
        canvas.fill(p[LIGHT], rect)
        ui.body.draw(canvas, text, p[INK], rect.x + 4, rect.y, rect.h)

    def draw_panel(self, canvas, ui, p):
        """The right panel: his head (trembling with the pain), the torque arc and the bolts."""
        m = self.model
        pygame.draw.rect(canvas, p[MID], PANEL, 1)
        canvas.fill(p[SHADOW], HEAD)
        clip = canvas.get_clip()
        canvas.set_clip(HEAD.clip(clip))
        sway = m.sway()
        sx, sy = self.shake()
        canvas.blit(self.head(), (HEAD.x + round(sway[0]) + sx, HEAD.y + round(sway[1]) + sy))
        canvas.set_clip(clip)

        # TORQUE: the arc (shadow and mid to the zone, the accent zone on top, BLOOD past it).
        label_x = DIAL_CENTER[0] - ui.body.width("TORQUE") // 2
        ui.body.draw(canvas, "TORQUE", p[LIGHT], label_x, PANEL.y + 3, 9)
        lo, hi = m.zone_bounds()
        radii = (DIAL_RADII[0] - 1, DIAL_RADII[1] + 1)
        arc_band(canvas, p[INK], DIAL_CENTER, radii, 184, -4)
        for v0, v1, color in ((0, lo / 2, p[SHADOW]), (lo / 2, lo, p[MID]), (lo, hi, p[ACCENT]), (hi, 1.0, BLOOD)):
            arc_band(canvas, color, DIAL_CENTER, DIAL_RADII, dial_angle(v0), dial_angle(v1))
        reading = m.reading() if m.phase == "tighten" else 0.0
        tip = on_circle(DIAL_CENTER, NEEDLE, dial_angle(reading))
        pygame.draw.line(canvas, p[LIGHT], DIAL_CENTER, tip, 2)
        canvas.fill(p[LIGHT], (DIAL_CENTER[0] - 3, DIAL_CENTER[1] - 3, 6, 6))
        canvas.fill(p[INK], (DIAL_CENTER[0] - 2, DIAL_CENTER[1] - 2, 4, 4))

        # PERNOS: one square per bolt.
        canvas.fill(p[INK], BOLTS_BOX)
        pygame.draw.rect(canvas, p[SHADOW], BOLTS_BOX, 1)
        ui.body.draw(canvas, "PERNOS", p[LIGHT], BOLTS_BOX.x + 3, BOLTS_BOX.y + 1, BOLTS_BOX.h - 2)
        for state, rect in zip(self.bolt_states(), self.bolt_rects()):
            if state == "pending":
                pygame.draw.rect(canvas, p[MID], rect, 1)
                continue
            canvas.fill(p[INK], rect)
            canvas.fill(p[LIGHT] if state == "clean" else BLOOD, rect.inflate(-2, -2))
            canvas.fill(p[INK], (rect.centerx - 1, rect.centery - 1, 2, 2))
