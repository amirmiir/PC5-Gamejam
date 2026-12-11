"""What every minigame shares: the result it hands back, the stamp, and simple drawing helpers.

A minigame never changes the rules. It ends by setting `result_key` to the key of one of
the scene's options in script.py; the app then applies that option like a menu choice.
That keeps rules.py, flow.py and the exhaustive tests valid.
"""

import pygame

from game import audio, config, cues, script, uikit
from game.state import GameState

W, H = config.VIRTUAL_W, config.VIRTUAL_H
MARGIN = 16
BLOOD = (163, 38, 42)  # the consequence accent, for bleeding and failure
# The header: the title sits between the HUD chips (y 16–40) and the client strip (y 60–84);
# a minigame that has the strip draws its rules line under it, and its own drawing from CONTENT_Y.
TITLE_Y = 42
RULES_Y = 68                            # the rules line where there is no strip (mark, old forge)
STRIP_RULES_Y = uikit.CLIENT_STRIP.bottom + 4  # 88: under the client strip
CONTENT_Y = STRIP_RULES_Y + 14                 # 102


class Minigame:
    STAMP_SECONDS = 1.2
    dev = False  # the app sets it while the dev metrics show (a minigame may reveal its answer)

    def __init__(self, state: GameState, scene: str):
        self.state = state
        self.scene = scene
        self.result_key: str | None = None
        self._pending: str | None = None
        self._stamp: tuple[str, bool] | None = None
        self._stamp_left = 0.0
        self._barked = False  # the client strip's line has made its sound

    # The end: show a stamp for a moment, then hand the result to the app.

    def finish(self, key: str, stamp: str, bad: bool = False, sound: str | None = "ui_stamp") -> None:
        if sound:
            audio.cue(sound)
        self._pending = key
        self._stamp = (stamp, bad)
        self._stamp_left = self.STAMP_SECONDS

    @property
    def busy(self) -> bool:
        return self._stamp is not None

    def update(self, dt: float) -> None:
        self.bark()
        if self._stamp is not None and self.result_key is None:
            self._stamp_left -= dt
            if self._stamp_left <= 0:
                self.result_key = self._pending

    # Input and drawing, overridden by each minigame.

    def handle_key(self, key: int) -> None:
        pass

    def handle_key_up(self, key: int) -> None:
        pass

    def handle_mouse(self, kind: str, point: tuple[int, int], pressed: bool) -> None:
        """kind is 'down', 'up' or 'move'; point is in canvas coordinates."""

    def draw(self, canvas: pygame.Surface, ui, c: dict) -> None:
        pass

    def dev_info(self) -> str:
        return ""

    def hud_coal(self) -> int | None:
        """Coal to show in the HUD while playing, if it differs from the state's."""
        return None

    def reaction(self) -> tuple[str, str] | None:
        """What the man being served says on the client strip (script.reaction), from the first
        frame until the result stamp shows. No typing: the whole line at once."""
        if self._stamp is not None:
            return None
        return script.reaction(self.scene, self.state)

    def bark(self) -> None:
        """Once, when the client strip first shows its line: the man's voice (cues.BARK_CUES)."""
        if self._barked:
            return
        line = self.reaction()
        if line is None:
            return
        self._barked = True
        sound = cues.BARK_CUES.get(line[1])
        if sound:
            audio.cue(sound)

    def objective(self) -> str | None:
        """The objective plate on the client strip's right ("PARA EL ANCIANO"), or None."""
        return None

    # Helpers.

    def palette(self):
        """The scene's palette (a list of RGB, by uikit index), as TextUI.draw_frame picks it."""
        return config.PALETTES[script.resolve(script.SCENES[self.scene].mood, self.state)]

    def header(self, canvas, ui, c, title: str, subtitle: str, rules_y: int = RULES_Y) -> None:
        ui.write(canvas, title, ui.title, c["accent"], (MARGIN, TITLE_Y))
        ui.write(canvas, subtitle, ui.small, c["fg"], (MARGIN, rules_y))

    def client_strip(self, canvas, ui) -> pygame.Rect | None:
        """The client strip at (16,60) 448×24: the reaction and the objective, or nothing at all."""
        self.bark()
        return uikit.client_strip(canvas, ui.body, self.palette(), self.reaction(), self.objective())

    def button(self, canvas, ui, c, rect: pygame.Rect, label: str, enabled: bool = True) -> None:
        color = c["fg"] if enabled else c["dim"]
        pygame.draw.rect(canvas, color, rect, 1)
        ui.write(canvas, label, ui.small, color, (rect.x + 6, rect.y + (rect.h - 10) // 2))

    def hint(self, canvas, ui, c, text: str) -> None:
        ui.write(canvas, text, ui.small, c["dim"], (MARGIN, H - 14))

    def draw_stamp(self, canvas, ui, c) -> None:
        if not self._stamp:
            return
        text, bad = self._stamp
        surf = ui.title.render(text, True, BLOOD if bad else c["fg"])
        box = surf.get_rect(center=(W // 2, 196)).inflate(28, 18)
        pygame.draw.rect(canvas, c["bg"], box)
        pygame.draw.rect(canvas, BLOOD if bad else c["fg"], box, 3)
        canvas.blit(surf, surf.get_rect(center=box.center))
