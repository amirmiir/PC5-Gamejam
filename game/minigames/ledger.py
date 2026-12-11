"""The night's ledger, Papers, Please style: dinner, heat and coal for tomorrow.

Toggle each line and close the accounts. The result is one of the night's options in
script.py (script.ledger), so the rules and the exhaustive tests stay the same.
"""

import pygame

from game import audio, config, flow, hud, script
from game.minigames.base import BLOOD, MARGIN, Minigame
from game.textui import LINE, wrap

W, H = config.VIRTUAL_W, config.VIRTUAL_H


class LedgerModel:
    """What the player has ticked. Only affordable combinations can be ticked."""

    def __init__(self, state, extra_max: int):
        self.state = state
        self.extra_max = extra_max
        self.food, self.heat, self.extra = False, False, 0
        # Start like the shop would: dinner and heat, if the money reaches.
        for food, heat in ((True, True), (True, False), (False, True)):
            if self.fits(food, heat, 0):
                self.food, self.heat = food, heat
                break

    def fits(self, food, heat, extra) -> bool:
        return script.night_cost(self.state, food, heat, extra)[0] <= self.state.coins

    def toggle(self, line: str) -> bool:
        food, heat, extra = self.food, self.heat, self.extra
        if line == "food":
            food = not food
        elif line == "heat":
            heat = not heat
        elif line == "extra":
            extra = (extra + 1) % (self.extra_max + 1)
            while extra and not self.fits(food, heat, extra):
                extra = (extra + 1) % (self.extra_max + 1)
        if not self.fits(food, heat, extra):
            return False
        self.food, self.heat, self.extra = food, heat, extra
        return True

    @property
    def cost(self) -> int:
        return script.night_cost(self.state, self.food, self.heat, self.extra)[0]

    @property
    def coal_after(self) -> int:
        bought = script.night_cost(self.state, self.food, self.heat, self.extra)[1]
        return self.state.coal + bought - (config.HEAT_COAL if self.heat else 0)

    @property
    def unmet_after(self) -> int:
        return self.state.unmet + (not self.food) + (not self.heat)

    def key(self) -> str:
        return script.ledger_key(self.food, self.heat, self.extra)


class LedgerGame(Minigame):
    STAMP_SECONDS = 0.8

    def __init__(self, state, scene):
        super().__init__(state, scene)
        repairable = scene == "NIGHT_1" and not state.arm_cracked  # nothing to repair after a crack
        extra_max = config.EXTRA_COAL_MAX if repairable else 0
        self.model = LedgerModel(state, extra_max)
        self.lines = ["food", "heat"] + (["extra"] if extra_max else [])
        self.rects: dict[str, pygame.Rect] = {}
        self.close_rect = pygame.Rect(W - MARGIN - 150, H - 46, 150, 24)
        audio.cue("sfx_coins_count")  # the savings, counted on the table

    def tick(self, line: str) -> None:
        """Toggle a line: a tick (and the stove catching, for the heat), or a refusal if it can't be paid."""
        if self.busy:
            return
        if self.model.toggle(line):
            audio.cue("sfx_tick_box")
            if line == "heat" and self.model.heat:
                audio.cue("sfx_stove_on")
        else:
            audio.cue("ui_denied")

    def close(self) -> None:
        if not self.busy:
            self.finish(self.model.key(), "CUENTAS CERRADAS", sound="sfx_ledger_close")

    def handle_key(self, key):
        if pygame.K_1 <= key < pygame.K_1 + len(self.lines):
            self.tick(self.lines[key - pygame.K_1])
        elif key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self.close()

    def handle_mouse(self, kind, point, pressed):
        if kind != "down" or self.busy:
            return
        if self.close_rect.collidepoint(point):
            self.close()
            return
        for line, rect in self.rects.items():
            if rect.collidepoint(point):
                self.tick(line)

    def dev_info(self):
        m = self.model
        return f"cuentas: {m.key()}  gasto {m.cost}  carbón después {m.coal_after}  sin cubrir {m.unmet_after}"

    def draw(self, canvas, ui, c):
        spec = script.SCENES[self.scene]
        y = hud.RUMOR.bottom + 4 if self.scene in flow.RUMOR_SCENES else 44  # under the rumor line on night 2
        ui.write(canvas, script.resolve(spec.speaker, self.state).upper(), ui.title, c["accent"], (MARGIN, y))
        y += 22
        for line in wrap(script.resolve(spec.text, self.state), ui.font, W - 2 * MARGIN):
            ui.write(canvas, line, ui.font, c["fg"], (MARGIN, y))
            y += LINE

        # The ledger.
        m, s = self.model, self.state
        top = max(y + 8, 170)
        box = pygame.Rect(MARGIN, top, W - 2 * MARGIN, H - 54 - top)
        pygame.draw.rect(canvas, c["dim"], box, 1)
        x_amount = box.right - 12
        row = box.y + 6

        def amount(text, color, yy):
            surf = ui.font.render(text, True, color)
            canvas.blit(surf, (x_amount - surf.get_width(), yy))

        ui.write(canvas, "Ahorros", ui.font, c["fg"], (box.x + 10, row))
        amount(f"{s.coins}", c["fg"], row)
        row += LINE + 4
        heat_buys = s.coal < config.HEAT_COAL
        entries = {
            "food": ("Cena", m.food, f"-{config.FOOD_COST}"),
            "heat": ("Calefacción" + (" (compras el carbón)" if heat_buys else " (1 de tu carbón)"), m.heat,
                     f"-{config.COAL_PRICE}" if heat_buys else "0"),
            "extra": (f"Carbón para mañana: {m.extra}", m.extra > 0, f"-{m.extra * config.COAL_PRICE}"),
        }
        self.rects = {}
        for i, line in enumerate(self.lines):
            label, on, price = entries[line]
            rect = pygame.Rect(box.x + 6, row - 2, box.w - 12, LINE + 2)
            self.rects[line] = rect
            mark = "[x]" if on else "[ ]"
            color = c["fg"] if on else c["dim"]
            ui.write(canvas, f"{i + 1}. {mark} {label}", ui.font, color, (box.x + 10, row))
            amount(price if on else "0", color, row)
            row += LINE + 2
        pygame.draw.line(canvas, c["dim"], (box.x + 10, row + 2), (box.right - 10, row + 2))
        row += 8
        left = s.coins - m.cost
        ui.write(canvas, f"Quedan  ·  carbón: {m.coal_after}", ui.font, c["fg"], (box.x + 10, row))
        amount(f"{left}", c["fg"], row)
        row += LINE + 4
        family = {0: "Tu hija aguantará.", 1: "Tu hija estará grave."}.get(m.unmet_after, "Tu hija estará crítica.")
        ui.write(canvas, family, ui.font, BLOOD if m.unmet_after >= config.FAMILY_HEALTH else c["fg"],
                 (box.x + 10, row))

        self.button(canvas, ui, c, self.close_rect, "ENTER. Cerrar las cuentas")
        keys = "1-3" if len(self.lines) == 3 else "1-2"
        self.hint(canvas, ui, c, f"{keys} o clic: marcar o quitar")
        self.draw_stamp(canvas, ui, c)
