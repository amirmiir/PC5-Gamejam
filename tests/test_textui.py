"""Draws every scene in every state the game can reach, so no text or HUD crashes at runtime."""

import pygame

from game import config, explore, flow, script
from game.dropdown import Dropdown
from game.textui import TextUI


def test_every_reachable_screen_draws():
    pygame.init()
    ui = TextUI()
    canvas = pygame.Surface((config.VIRTUAL_W, config.VIRTUAL_H))
    seen = set()

    def draw(scene, s):
        # Everything the screen shows: two states that render the same are drawn once.
        spec = script.SCENES[scene]
        key = (scene, script.resolve(spec.speaker, s), script.resolve(spec.text, s), script.resolve(spec.mood, s),
               tuple(o.label for o in script.available_options(scene, s)), s.coins, s.coal, min(s.unmet, 2),
               tuple(flow.revealed_voices(s, scene)))
        if key in seen:
            return
        seen.add(key)
        ui.draw(canvas, scene, s, 0)
        ui.draw_debug(canvas, scene, s, 0.0, (scene, 0.42, 0.5, "healed"))

    for _ in explore.explore(visit=draw):
        pass
    assert seen
    rows = [("fullscreen", "Pantalla completa", "NO", True), ("resolution", "Tamaño", "960×720 ▾", False),
            ("quit", "Salir", "", True)]
    ui.draw_options(canvas, rows, 0, paused=True, about=True)
    ui.draw_options(canvas, rows, 2)
    sizes = [(480, 360), (960, 720), (1920, 1080)]
    menu = Dropdown(sizes, [f"{w}×{h}\t×{h // 360}" for w, h in sizes], current=1, visible=8, row=1)
    ui.draw_options(canvas, rows, 1, dropdown=menu)
    assert len(ui.entry_rects) == 3 and canvas.get_rect().contains(ui.list_rect)
    ui.draw_options(canvas, rows, 1)
    assert ui.entry_rects == [] and ui.list_rect is None  # closed: nothing left to click
