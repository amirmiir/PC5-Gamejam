import os
import random
import time

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame

from game import config, explore, flow, script
from game.state import GameState
from game.textui import TextUI


class App:
    """Runs the flow: shows the current scene, applies choices, moves to the next scene."""

    def __init__(self):
        pygame.init()
        scale = config.WINDOW_SCALE
        self.window = pygame.display.set_mode((config.VIRTUAL_W * scale, config.VIRTUAL_H * scale))
        pygame.display.set_caption(config.TITLE)
        self.canvas = pygame.Surface((config.VIRTUAL_W, config.VIRTUAL_H))
        self.clock = pygame.time.Clock()
        self.ui = TextUI()
        self.rng = random.Random(config.RANDOM_SEED)

        self.runs = explore.distinct_runs()
        self.run_labels = [explore.run_label(s) for _, s in self.runs]
        self.menu_open = False
        self.menu_index = 0
        self.debug = False
        self.restart()

    def restart(self):
        self.state = GameState()
        self.started = time.monotonic()
        self.enter(flow.START)

    def enter(self, scene):
        """Move to a scene. Scenes with a chance (the infection) roll as they start."""
        self.scene = scene
        self.selected = 0
        roll, total = self.rng.random(), 0.0
        for outcome in script.SCENES[scene].chance:
            total += outcome.probability(self.state)
            if roll < total:
                outcome.effect(self.state)
                break

    @property
    def options(self):
        return script.available_options(self.scene, self.state)

    def go(self, option=None):
        if option is not None:
            option.effect(self.state)
        nxt = flow.next_scene(self.state, self.scene)
        if nxt is not None:
            self.enter(nxt)

    def choose(self, index):
        if 0 <= index < len(self.options):
            self.go(self.options[index])

    def jump_to_run(self, index):
        choices, _ = self.runs[index]
        self.scene, self.state = explore.replay(choices, stop_at="D3_NEWS")
        self.selected = 0
        self.menu_open = False

    def on_key(self, key) -> bool:
        """Returns False to quit."""
        if self.menu_open:
            if key in (pygame.K_ESCAPE, pygame.K_F1):
                self.menu_open = False
            elif key == pygame.K_UP:
                self.menu_index = (self.menu_index - 1) % len(self.runs)
            elif key == pygame.K_DOWN:
                self.menu_index = (self.menu_index + 1) % len(self.runs)
            elif key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.jump_to_run(self.menu_index)
            return True

        if key == pygame.K_ESCAPE:
            return False
        if key == pygame.K_F1:
            self.menu_open = True
        elif key == pygame.K_F9:
            self.debug = not self.debug
        elif key == pygame.K_r and self.scene == flow.END:
            self.restart()
        elif self.options:
            # Choices need a deliberate key: SPACE never picks an option by accident.
            if key in (pygame.K_UP, pygame.K_LEFT):
                self.selected = (self.selected - 1) % len(self.options)
            elif key in (pygame.K_DOWN, pygame.K_RIGHT):
                self.selected = (self.selected + 1) % len(self.options)
            elif key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.choose(self.selected)
            elif pygame.K_1 <= key <= pygame.K_9:
                self.choose(key - pygame.K_1)
        elif key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER):
            self.go()
        return True

    def to_canvas(self, pos):
        return pos[0] // config.WINDOW_SCALE, pos[1] // config.WINDOW_SCALE

    def on_click(self, pos):
        if self.menu_open:
            return
        point = self.to_canvas(pos)
        if self.options:
            for i, rect in enumerate(self.ui.option_rects):
                if rect.collidepoint(point):
                    self.choose(i)
                    return
        else:
            self.go()

    def on_hover(self, pos):
        point = self.to_canvas(pos)
        for i, rect in enumerate(self.ui.option_rects):
            if rect.collidepoint(point):
                self.selected = i

    def run(self):
        running = True
        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if not self.on_key(event.key):
                        running = False
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    self.on_click(event.pos)
                elif event.type == pygame.MOUSEMOTION and not self.menu_open:
                    self.on_hover(event.pos)

            self.ui.draw(self.canvas, self.scene, self.state, self.selected)
            if self.debug:
                self.ui.draw_debug(self.canvas, self.scene, self.state, time.monotonic() - self.started)
            if self.menu_open:
                self.ui.draw_menu(self.canvas, self.run_labels, self.menu_index)
            pygame.transform.scale(self.canvas, self.window.get_size(), self.window)
            pygame.display.flip()
            self.clock.tick(config.FPS)
        pygame.quit()


if __name__ == "__main__":
    App().run()
