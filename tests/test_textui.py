"""Draws every scene in every state the game can reach, so no text or HUD crashes at runtime."""

import pygame

from game import config, explore
from game.textui import TextUI


def test_every_reachable_screen_draws():
    pygame.init()
    ui = TextUI()
    canvas = pygame.Surface((config.VIRTUAL_W, config.VIRTUAL_H))
    seen = set()

    def draw(scene, s):
        key = (scene, tuple(sorted(vars(s).items())))
        if key in seen:
            return
        seen.add(key)
        ui.draw(canvas, scene, s, 0)
        ui.draw_debug(canvas, scene, s, 0.0)

    for _ in explore.explore(visit=draw):
        pass
    assert seen
