"""Placeholder renderer: draws any scene from script.py as text, with the voices HUD.

Real art and minigames will replace this scene by scene; the flow stays the same.
"""

import pygame

from game import config, flow, rules, script
from game.rules import ELDER, REBEL, SOLDIER
from game.state import GameState

W, H = config.VIRTUAL_W, config.VIRTUAL_H
MARGIN = 16
LINE = 14
SLOTS = [(ELDER, "Khalil"), (REBEL, "Rebelde"), (SOLDIER, "Soldado")]  # voices show from night 2, after the name


def colors(mood: str) -> dict:
    p = config.PALETTES[mood]
    if mood == "day":
        return {"bg": p[3], "fg": p[0], "dim": p[1], "accent": p[4]}
    return {"bg": p[0], "fg": p[3], "dim": p[2], "accent": p[4]}


def wrap(text: str, font: pygame.font.Font, width: int) -> list[str]:
    lines = []
    for paragraph in text.split("\n"):
        line = ""
        for word in paragraph.split(" "):
            candidate = f"{line} {word}".strip()
            if font.size(candidate)[0] <= width:
                line = candidate
            else:
                if line:
                    lines.append(line)
                line = word
        lines.append(line)
    return lines


class TextUI:
    def __init__(self):
        self.font = pygame.font.Font(None, 18)
        self.small = pygame.font.Font(None, 14)
        self.title = pygame.font.Font(None, 24)
        self.option_rects: list[pygame.Rect] = []

    def write(self, canvas, string, font, color, pos):
        canvas.blit(font.render(string, True, color), pos)

    def draw(self, canvas: pygame.Surface, scene: str, s: GameState, selected: int) -> None:
        spec = script.SCENES[scene]
        c = colors(script.resolve(spec.mood, s))
        canvas.fill(c["bg"])
        self.draw_hud(canvas, scene, s, c)

        y = 44
        speaker = script.resolve(spec.speaker, s)
        if speaker:
            self.write(canvas, speaker.upper(), self.title, c["accent"], (MARGIN, y))
            y += 22
        for line in wrap(script.resolve(spec.text, s), self.font, W - 2 * MARGIN):
            self.write(canvas, line, self.font, c["fg"], (MARGIN, y))
            y += LINE

        self.option_rects = []
        options = script.available_options(scene, s)
        if options:
            oy = H - 22 - (LINE + 1) * len(options)
            for i, option in enumerate(options):
                chosen = i == selected
                label = f"{'>' if chosen else ' '} {i + 1}. {option.label}"
                self.write(canvas, label, self.font, c["accent"] if chosen else c["fg"], (MARGIN, oy))
                self.option_rects.append(pygame.Rect(MARGIN, oy, W - 2 * MARGIN, LINE))
                oy += LINE + 1
            hint = "Flechas + ENTER, número o clic para elegir"
        elif scene == flow.END:
            hint = "R para volver a empezar  ·  ESC para salir"
        else:
            hint = "ESPACIO o clic para continuar"
        self.write(canvas, hint, self.small, c["dim"], (MARGIN, H - 14))

    def draw_hud(self, canvas, scene, s, c):
        if scene not in flow.INTRO_SCENES:
            info = f"Carbón {s.coal}    Monedas {rules.coins(s)}    Familia: {script.family_status(s)}"
            self.write(canvas, info, self.small, c["dim"], (MARGIN, 6))
        if scene not in flow.VOICE_SCENES:
            return
        revealed = flow.revealed_voices(s, scene)
        x = W - MARGIN - 3 * 60 + 4
        for who, name in SLOTS:
            rect = pygame.Rect(x, 4, 56, 14)
            if who in revealed:
                pygame.draw.rect(canvas, c["accent"], rect)
                self.write(canvas, name, self.small, c["bg"], (x + 4, 6))
            else:
                pygame.draw.rect(canvas, c["dim"], rect, 1)
                self.write(canvas, name, self.small, c["dim"], (x + 4, 6))
            x += 60
        prefix = "Se dice: " if revealed else "La verdad: "
        sentence = script.rumor_sentence(s, revealed)
        self.write(canvas, f"{prefix}«{sentence}»", self.small, c["fg"], (MARGIN, 24))

    def draw_debug(self, canvas, scene: str, s: GameState, elapsed: float) -> None:
        minutes, seconds = divmod(int(elapsed), 60)
        line = (f"{minutes}:{seconds:02d}  {scene}  coal={s.coal} S={int(s.soldier_served)} "
                f"E={int(s.elder_served)} parts={s.parts} miss={s.misses} inf={s.infected} "
                f"mark={s.mark} reply={s.reply}")
        pygame.draw.rect(canvas, (0, 0, 0), pygame.Rect(0, H - 30, W, 13))
        self.write(canvas, line, self.small, (255, 255, 255), (4, H - 29))

    def draw_menu(self, canvas, labels: list[str], index: int) -> None:
        shade = pygame.Surface((W, H))
        shade.fill((0, 0, 0))
        shade.set_alpha(225)
        canvas.blit(shade, (0, 0))
        self.write(canvas, "DEBUG: ir al día 3 de una partida (ENTER).  F1 o ESC cierra.",
                   self.small, (255, 255, 255), (MARGIN, 8))
        rows = 17
        start = max(0, min(index - rows // 2, len(labels) - rows))
        for row, i in enumerate(range(start, min(start + rows, len(labels)))):
            chosen = i == index
            color = (255, 210, 90) if chosen else (210, 210, 210)
            text = f"{'>' if chosen else ' '} {i + 1:2}. {labels[i]}"
            self.write(canvas, text, self.small, color, (MARGIN, 26 + row * 13))
