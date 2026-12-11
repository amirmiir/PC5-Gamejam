"""Forge: move the point on the blueprint onto the target, with as little coal as possible.

Each material moves the point and burns 1 coal. Reaching the target in fewer moves leaves
more coal (for the spare arm and for heating the house) and gives a better fit (which
makes the attach easier). Running out of coal before reaching it cracks the arm.
"""

import pygame

from game.minigames.base import MARGIN, Minigame

ACTIONS = {"iron": (2, 0), "alu": (0, 2), "brass": (1, 1), "grind": (-1, -1)}
ORDER = ("iron", "alu", "brass", "grind")
LABELS = {
    "iron": "Hierro: +2 fuerza",
    "alu": "Aluminio: +2 ligereza",
    "brass": "Latón: +1 y +1",
    "grind": "Lijar: -1 y -1",
}
TARGET = (3, 3)
SIZE = 6  # the blueprint goes from 0 to 6 on both axes
SPARE_START = (1, 1)  # the worn arm is already half shaped


class ForgeModel:
    """The forge's rules, without pygame. Its result is the key of a scene option."""

    def __init__(self, coal: int, spare: bool = False):
        self.spare = spare
        self.start_coal = coal
        self.coal = coal
        self.point = SPARE_START if spare else (0, 0)
        self.trail = [self.point]
        self.done = False
        self.cracked = False

    @property
    def finished(self) -> bool:
        return self.done or self.cracked

    @property
    def used(self) -> int:
        return self.start_coal - self.coal

    def act(self, action: str) -> None:
        if self.finished or self.coal <= 0:
            return
        dx, dy = ACTIONS[action]
        self.point = (min(max(self.point[0] + dx, 0), SIZE), min(max(self.point[1] + dy, 0), SIZE))
        self.trail.append(self.point)
        self.coal -= 1
        if self.point == TARGET:
            self.done = True
        elif self.coal == 0:
            self.cracked = True

    def result_key(self) -> str | None:
        if not self.finished:
            return None
        if self.cracked:
            return "crack"
        if self.spare:
            return "ok"  # from (1,1) the target takes exactly 2 materials, or it cracks
        return {3: "perfect", 2: "decent", 1: "sloppy", 0: "exhausted"}[self.coal]


class ForgeGame(Minigame):
    def __init__(self, state, scene):
        super().__init__(state, scene)
        self.model = ForgeModel(state.coal, spare=(scene == "FORGE_2"))
        self.plane = pygame.Rect(MARGIN + 8, 92, 292, 206)
        self.buttons = [(a, pygame.Rect(332, 92 + i * 32, 132, 26)) for i, a in enumerate(ORDER)]
        self.skip_rect = pygame.Rect(332, 262, 132, 36) if self.model.spare else None

    def act(self, action: str) -> None:
        if self.busy:
            return
        self.model.act(action)
        if self.model.finished:
            key = self.model.result_key()
            if key == "crack":
                self.finish(key, "SE AGRIETÓ", bad=True)
            else:
                self.finish(key, f"LOGRADO · {self.model.used} de carbón")

    def skip(self) -> None:
        if self.model.spare and self.model.used == 0 and not self.busy:
            self.finish("skip", "GUARDAS EL CARBÓN")

    def handle_key(self, key):
        if pygame.K_1 <= key <= pygame.K_4:
            self.act(ORDER[key - pygame.K_1])
        elif key == pygame.K_5:
            self.skip()

    def handle_mouse(self, kind, point, pressed):
        if kind != "down":
            return
        for action, rect in self.buttons:
            if rect.collidepoint(point):
                self.act(action)
                return
        if self.skip_rect and self.skip_rect.collidepoint(point):
            self.skip()

    def hud_coal(self):
        return self.model.coal

    def dev_info(self):
        return f"forja: punto {self.model.point}  carbón usado {self.model.used}  resultado {self.model.result_key()}"

    def to_screen(self, gx, gy):
        return (self.plane.x + gx / SIZE * self.plane.w, self.plane.bottom - gy / SIZE * self.plane.h)

    def draw(self, canvas, ui, c):
        goal = "el brazo usado" if self.model.spare else "el brazo del anciano"
        self.header(canvas, ui, c, "FORJA", f"{goal.capitalize()}: lleva el punto al círculo. Cada material gasta 1 carbón.")

        # The blueprint.
        for i in range(1, SIZE):
            x = self.plane.x + i * self.plane.w / SIZE
            y = self.plane.bottom - i * self.plane.h / SIZE
            pygame.draw.line(canvas, c["dim"], (x, self.plane.y), (x, self.plane.bottom))
            pygame.draw.line(canvas, c["dim"], (self.plane.x, y), (self.plane.right, y))
        pygame.draw.rect(canvas, c["fg"], self.plane, 1)
        ui.write(canvas, "fuerza ->", ui.small, c["dim"], (self.plane.right - 52, self.plane.bottom + 3))
        ui.write(canvas, "ligereza ^", ui.small, c["dim"], (self.plane.x, self.plane.y - 12))
        radius = int(0.75 * min(self.plane.w, self.plane.h) / SIZE)
        pygame.draw.circle(canvas, c["accent"], self.to_screen(*TARGET), radius, 2)
        if len(self.model.trail) > 1:
            pygame.draw.lines(canvas, c["fg"], False, [self.to_screen(*p) for p in self.model.trail], 1)
        pygame.draw.circle(canvas, c["fg"], self.to_screen(*self.model.point), 4)

        # The materials and the coal.
        for i, (action, rect) in enumerate(self.buttons):
            self.button(canvas, ui, c, rect, f"{i + 1}. {LABELS[action]}", enabled=not self.model.finished)
        ui.write(canvas, f"Carbón: {self.model.coal}", ui.font, c["fg"], (332, 222))
        for k in range(self.model.coal):
            pygame.draw.rect(canvas, c["fg"], pygame.Rect(332 + k * 14, 240, 10, 10))
        if self.skip_rect:
            self.button(canvas, ui, c, self.skip_rect, "5. No repararlo", enabled=self.model.used == 0)
            ui.write(canvas, "(guardar el carbón)", ui.small, c["dim"], (self.skip_rect.x + 6, self.skip_rect.y + 22))

        extra = "  ·  5: no repararlo" if self.skip_rect else ""
        self.hint(canvas, ui, c, f"1-4 o clic: añadir material{extra}")
        self.draw_stamp(canvas, ui, c)
