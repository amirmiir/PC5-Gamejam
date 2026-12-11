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

from game import audio, rules, script
from game.minigames.attach import spare_fit
from game.minigames.base import BLOOD, CONTENT_Y, MARGIN, STRIP_RULES_Y, Minigame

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
        self.seat_rect = pygame.Rect(348, CONTENT_Y, 116, 24)
        self.pain_y = CONTENT_Y + 52
        self.gauge = pygame.Rect(232, 306, 232, 14)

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

    # Drawing.

    def shake(self) -> tuple[int, int]:
        if not self.react:
            return (0, 0)
        return (round(3 * math.sin(self.react * 60)), 0)

    def arm_polygon(self, start, end, half):
        m = self.model
        if m.phase == "align":
            origin, angle = (m.x, m.y), m.angle
        else:
            origin, angle = m.port(), self.seated_angle()
        corners = [(start, -half), (end, -half), (end, half), (start, half)]
        sx, sy = self.shake()
        return [(origin[0] + px + sx, origin[1] + py + sy) for px, py in (rotate(c, angle) for c in corners)]

    def seated_angle(self) -> float:
        return 0.0  # once seated, the arm hangs from the port in its true orientation

    def draw(self, canvas, ui, c):
        m = self.model
        who = script.OF.get(self.who, "")
        title = "ACOPLAR EL BRAZO USADO" if self.spare else "ACOPLAR"
        self.header(canvas, ui, c, title, f"Alinea los agujeros con los pernos {who}. "
                                          "Encajar con uno al aire duele y sangra.", STRIP_RULES_Y)
        sx, sy = self.shake()

        # The customer: torso and shoulder port (they sway with the tremor).
        px, py = m.port()
        torso = pygame.Rect(0, 0, 70, 170)
        torso.midright = (round(px) - 22 + sx, round(py) + sy)
        pygame.draw.rect(canvas, c["dim"], torso, 1)
        pygame.draw.circle(canvas, c["dim"], (round(px) + sx, round(py) + sy), 32, 1)
        if self.react:
            ui.write(canvas, "«¡Ah!»", ui.font, BLOOD, (torso.x + 6, torso.y - 16))

        # The arm: five rectangles and the plate with its holes.
        for _, start, end, half in SEGMENTS:
            poly = self.arm_polygon(start, end, half)
            pygame.draw.polygon(canvas, c["bg"], poly)
            pygame.draw.polygon(canvas, c["fg"], poly, 1)
        center = (m.x + sx, m.y + sy) if m.phase == "align" else (px + sx, py + sy)
        pygame.draw.circle(canvas, c["fg"], (round(center[0]), round(center[1])), PLATE_RADIUS, 2)

        caught = set(m.catches()) if m.phase == "align" else set(m.bolts)
        for i, stud in enumerate(m.studs()):
            pos = (round(stud[0]) + sx, round(stud[1]) + sy)
            if m.phase == "align":
                pygame.draw.circle(canvas, c["fg"], pos, 3)
            elif i not in m.bolts:  # forced: left in the air
                pygame.draw.circle(canvas, BLOOD, pos, 5)
            else:
                state = m.bolts[i]
                color = BLOOD if state == "tight" else c["fg"] if state == "clean" else c["dim"]
                nut = pygame.Rect(0, 0, 9, 9)
                nut.center = pos
                pygame.draw.rect(canvas, color, nut, 0 if state else 2)
        if m.phase == "align":
            for hole in m.holes():
                pos = (round(hole[0]) + sx, round(hole[1]) + sy)
                near = any(math.dist(hole, stud) <= SNAP for stud in m.studs())
                pygame.draw.circle(canvas, c["accent"] if near else c["fg"], pos, 5 if near else 4, 2)

        # The bolt being tightened: a spark when the torque is right.
        if m.phase == "tighten" and m.current is not None:
            stud = m.studs()[m.current]
            pos = (round(stud[0]) + sx, round(stud[1]) + sy)
            pygame.draw.circle(canvas, c["accent"], pos, 8, 1)
            if m.in_zone():
                for dx, dy in ((0, -13), (0, 13), (-13, 0), (13, 0), (-9, -9), (9, 9), (-9, 9), (9, -9)):
                    pygame.draw.line(canvas, c["accent"], (pos[0] + dx // 2, pos[1] + dy // 2),
                                     (pos[0] + dx, pos[1] + dy), 1)

        # The panel: seat, pain, the wrench.
        if m.phase == "align":
            self.button(canvas, ui, c, self.seat_rect, "ENTER. Encajar")
            ui.write(canvas, f"Pernos bajo agujero: {len(caught)}/{m.total}", ui.small, c["fg"],
                     (self.seat_rect.x, self.seat_rect.bottom + 6))
        ui.write(canvas, "Dolor", ui.small, c["fg"], (348, self.pain_y))
        for k in range(3):
            box = pygame.Rect(384 + k * 14, self.pain_y, 10, 10)
            pygame.draw.rect(canvas, BLOOD if k < m.pain else c["dim"], box, 0 if k < m.pain else 1)

        lo, hi = m.zone_bounds()
        g = self.gauge
        ui.write(canvas, "Llave", ui.small, c["fg"], (g.x, g.y - 13))
        pygame.draw.rect(canvas, c["fg"], g, 1)
        scale = g.w / 1.05
        zone = pygame.Rect(g.x + lo * scale, g.y + 1, (hi - lo) * scale, g.h - 2)
        pygame.draw.rect(canvas, c["accent"], zone)
        if m.phase == "tighten":
            x = g.x + min(max(m.reading(), 0), 1.05) * scale
            pygame.draw.line(canvas, BLOOD if m.reading() > hi else c["fg"], (x, g.y - 4), (x, g.bottom + 4), 3)

        if m.phase == "align":
            hint = "Arrastra el brazo (o flechas)  ·  Q/E: girar  ·  ENTER: encajar"
        else:
            hint = "Llave: mantén el clic o ESPACIO, y suelta con la chispa"
        self.hint(canvas, ui, c, hint)
        self.client_strip(canvas, ui)  # last but the stamp: the arm, dragged up, passes under it
        self.draw_stamp(canvas, ui, c)
