"""Attach: lock the bolts by pressing while the needle is inside the window.

A press outside the window locks the bolt too tight: it bleeds and adds infection risk.
A better fit gives a wider window. The attach never fails; it only costs risk.
The new arm (ATTACH_1) takes 3 bolts and its fit comes from forge 1. The worn spare
(ATTACH_2) takes 2, and its fit comes from the repair: 2 hits is ok, a clumsy 3 is poor.
"""

import pygame

from game import audio, config, rules, script
from game.minigames.base import BLOOD, CONTENT_Y, MARGIN, STRIP_RULES_Y, Minigame

WINDOW = {"good": 0.30, "ok": 0.20, "poor": 0.12}  # share of the track that locks cleanly
BOLTS = config.NEW_ARM_BOLTS


def spare_fit(spare: str | None) -> str:
    return "ok" if spare == "ok" else "poor"


def needle(t: float, bolt: int) -> float:
    """Position 0..1 of the needle: it sweeps back and forth, faster for each bolt."""
    phase = (t * (0.55 + 0.2 * bolt)) % 1.0
    return 2 * phase if phase < 0.5 else 2 - 2 * phase


class AttachModel:
    """The attach's rules, without pygame. Its result is the key of a scene option."""

    def __init__(self, fit: str | None, bolts: int = BOLTS):
        self.window = WINDOW.get(fit or "poor", WINDOW["poor"])
        self.total = bolts
        self.bolts: list[bool] = []  # True = locked cleanly, False = too tight

    def press(self, position: float) -> None:
        if not self.finished:
            self.bolts.append(abs(position - 0.5) <= self.window / 2)

    @property
    def finished(self) -> bool:
        return len(self.bolts) >= self.total

    @property
    def misses(self) -> int:
        return sum(not b for b in self.bolts)

    def result_key(self) -> str | None:
        return f"m{self.misses}" if self.finished else None


class AttachGame(Minigame):
    def __init__(self, state, scene):
        super().__init__(state, scene)
        self.spare = scene == "ATTACH_2"
        self.who = script.other(state) if self.spare else state.first
        if self.spare:
            self.model = AttachModel(spare_fit(state.spare), config.SPARE_BOLTS)
        else:
            self.model = AttachModel(state.fit)
        self.t = 0.0
        self.shoulder = pygame.Rect(MARGIN, CONTENT_Y, 176, 206)
        self.track = pygame.Rect(212, 150, 252, 22)

    def position(self) -> float:
        return needle(self.t, len(self.model.bolts))

    def update(self, dt):
        if not self.busy:
            self.t += dt
        super().update(dt)

    def lock(self) -> None:
        if self.busy or self.model.finished:
            return
        self.model.press(self.position())
        audio.cue("sfx_bolt_clean" if self.model.bolts[-1] else "sfx_bolt_tight")
        self.t = 0.0
        if self.model.finished:
            risk = rules.infection_risk(self.model.misses)
            key = self.model.result_key()
            if self.model.misses:
                self.finish(key, f"SANGRA · riesgo {risk}%", bad=True)
            else:
                self.finish(key, "SIN SANGRADO")

    def handle_key(self, key):
        if key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER):
            self.lock()

    def handle_mouse(self, kind, point, pressed):
        if kind == "down":
            self.lock()

    def dev_info(self):
        return f"acoplar: ventana {self.model.window:.0%}  aguja {self.position():.2f}  pernos {self.model.bolts}"

    def draw(self, canvas, ui, c):
        who = script.OF.get(self.who, "")
        title = "ACOPLAR EL BRAZO USADO" if self.spare else "ACOPLAR"
        self.header(canvas, ui, c, title,
                    f"Fija {self.model.total} pernos en el hombro {who}. Presiona cuando la aguja esté en la franja.",
                    STRIP_RULES_Y)
        self.client_strip(canvas, ui)

        pygame.draw.rect(canvas, c["dim"], self.shoulder, 1)
        ui.write(canvas, "hombro (primer plano)", ui.small, c["dim"], (self.shoulder.x + 8, self.shoulder.y + 8))

        # The track, the clean window and the needle.
        pygame.draw.rect(canvas, c["fg"], self.track, 1)
        window = pygame.Rect(0, 0, int(self.model.window * self.track.w), self.track.h - 2)
        window.center = self.track.center
        pygame.draw.rect(canvas, c["accent"], window)
        x = self.track.x + self.position() * self.track.w
        pygame.draw.line(canvas, c["fg"], (x, self.track.y - 6), (x, self.track.bottom + 6), 3)
        ui.write(canvas, "ESPACIO o clic: fijar perno", ui.small, c["dim"], (self.track.x, self.track.bottom + 10))

        # The bolts: empty, locked cleanly, or too tight (bleeding).
        for i in range(self.model.total):
            center = (self.track.x + 40 + i * 70, 228)
            if i < len(self.model.bolts):
                pygame.draw.circle(canvas, c["fg"] if self.model.bolts[i] else BLOOD, center, 11)
            else:
                pygame.draw.circle(canvas, c["dim"], center, 11, 2)
        risk = rules.infection_risk(self.model.misses)
        ui.write(canvas, f"Riesgo de infección: {risk}%", ui.font, BLOOD if risk else c["fg"], (self.track.x, 256))

        self.hint(canvas, ui, c, "Cada perno apretado de más sangra: +25% de riesgo de infección")
        self.draw_stamp(canvas, ui, c)
