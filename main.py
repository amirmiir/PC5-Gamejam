"""Fixer. Run `uv run main.py` (it opens on the main menu); see TESTING.md for the direct routes
(--scene, --dev, ...)."""

import argparse
import copy
import math
import os
import random
import time
from pathlib import Path

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ.setdefault("SDL_VIDEO_CENTERED", "1")  # a window that changes size stays on screen

import pygame

from game import (audio, config, cues, dialogue, display, explore, flow, mainmenu, markmodal, progress, rules,
                  script, settings, stage)
from game.dropdown import Dropdown
from game.fade import Fade
from game.minigames import MINIGAMES
from game.minigames import mark
from game.state import GameState
from game.textui import DROPDOWN, TextUI

SETTINGS_FILE = Path(__file__).resolve().parent / "settings.json"  # the player's preferences
PROGRESS_FILE = Path(__file__).resolve().parent / "progress.json"  # the endings reached (game/progress.py)
# Scenes whose choice leads on through a fade to ink (game/fade.py), when transitions are on.
FADE_AFTER = {flow.START}  # the difficulty modal, into day 1
# Between a dialogue scene and a minigame (either way): a short beat, not the title's slow one.
# Two minigames in a row (ATTACH_1 -> ATTACH_2 -> MARK) don't fade.
MINIGAME_FADE = {"out": 0.25, "hold": 0.1, "back": 0.25}

# Short names for --scene. Any scene id from flow.py also works (case doesn't matter).
ALIASES = {
    "title": "TITLE", "titulo": "TITLE",
    "forge": "FORGE_1", "forja": "FORGE_1",
    "forge2": "FORGE_2", "forja2": "FORGE_2",
    "box": "PARTS", "cajita": "PARTS",
    "attach": "ATTACH_1", "acoplar": "ATTACH_1",
    "attach2": "ATTACH_2", "acoplar2": "ATTACH_2",
    "bribe": "REFUSAL", "soborno": "REFUSAL",
    "mark": "MARK", "marca": "MARK",
    "night": "NIGHT_1", "noche": "NIGHT_1",
    "night2": "NIGHT_2", "noche2": "NIGHT_2",
    "day3": "D3_NEWS", "dia3": "D3_NEWS",
    "tiger": "TIGER", "tigre": "TIGER",
    "end": "ENDING", "final": "ENDING",
}
MENU_ALIASES = ("menu", "menú")  # --scene menu: the main menu, as with no --scene at all


def resolve_scene(name: str) -> str:
    scene = ALIASES.get(name.strip().lower(), name.strip().upper())
    if scene not in flow.FLOW:
        raise SystemExit(
            f"Escena desconocida: {name}\n"
            f"Alias: {', '.join(sorted([*ALIASES, *MENU_ALIASES]))}\n"
            f"Escenas: {', '.join(flow.FLOW)}"
        )
    return scene


def state_at(scene: str, mode: str | None = None) -> GameState:
    """A plausible state right before `scene`: the first path through the game that visits it."""
    if scene == flow.START:
        return GameState()
    for choices, final, _, visited in explore.explore():
        if scene in visited and (mode is None or final.mode == mode):
            return explore.replay(choices, stop_at=scene)[1]
    raise SystemExit(f"Ningún camino pasa por {scene}" + (f" en modo {mode}" if mode else ""))


class App:
    """Runs the flow: shows the current scene or minigame, applies choices, moves on."""

    def __init__(self, start_scene: str | None = None, mode: str | None = None,
                 dev: bool | None = None, menu_minigames: bool = False, fps: int | None = None,
                 settings_path: Path | None = None, fullscreen: bool | None = None, scale: int | None = None,
                 window: tuple[int, int] | None = None, main_menu: bool = False,
                 progress_path: Path | None = None, transitions: bool = False):
        pygame.mixer.pre_init(44100, -16, 2, 512)  # a small buffer: hits and bolts sound on time
        pygame.init()
        audio.start()  # silent if there's no audio device or no files
        self.settings_path = settings_path  # None in tests: nothing is saved
        prefs = settings.load(settings_path)
        self.progress_path = progress_path  # None in tests too
        self.reached = progress.load(progress_path)  # {ending: times}, for "Finales alcanzados"
        self.fullscreen = prefs["fullscreen"] if fullscreen is None else fullscreen
        # The window: --window, or --scale (480·n × 360·n), or the saved one; standard sizes only.
        size = window or ((config.VIRTUAL_W * scale, config.VIRTUAL_H * scale) if scale else prefs["window"])
        self.window_size = settings.fit_window(size, self.desktop())
        audio.set_level(float(prefs["sound"]))
        pygame.display.set_caption(config.TITLE)
        self.apply_display()
        self.canvas = pygame.Surface((config.VIRTUAL_W, config.VIRTUAL_H))
        self.clock = pygame.time.Clock()
        self.fps = display.target_fps(fps)
        self.ui = TextUI()
        self.rng = random.Random(config.RANDOM_SEED)
        # The run's mark (which of the four alternatives the rebel shows): cosmetic, so not in the
        # GameState. Its own rng, so the infection rolls of self.rng stay as they were.
        self.mark_rng = random.Random(None if config.RANDOM_SEED is None else f"mark:{config.RANDOM_SEED}")
        self.mark_note: mark.Note | None = None
        self.mark_modal = False  # M3a open over D2_REBEL: SPACE, ENTER or a click closes it
        self.mark_shown = False  # this visit to D2_REBEL has shown it already

        # Dev mode: off for players. "Ajustes" on the title screen, FIXER_DEV=1 or --dev.
        self.dev = dev if dev is not None else (config.DEV_MODE or os.environ.get("FIXER_DEV") == "1")
        self.debug = self.dev
        self.menu_minigames = menu_minigames  # minigames shown as the menu of their results
        self.settings_open = False
        self.settings_index = 0
        self.dropdown: Dropdown | None = None  # the list of window sizes, open over the options
        self.menu_open = False        # F1: every distinct run
        self.scene_menu_open = False  # F2: every scene
        self.menu_index = 0
        self.scene_index = 0
        self._runs = None
        self._labels = None
        self.minigame = None
        # A scene of script.MINIGAME_INTRO reached in play: its text shows as dialogue pages first,
        # and its minigame waits until the last page is left (start_intro_minigame).
        self.intro = False
        # The main menu (game/mainmenu.py), in front of the title scene: None, or the page shown.
        # main() opens on it; App() alone starts at the title, as the tests expect.
        self.main_menu: str | None = mainmenu.MENU if main_menu else None
        self.main_index = 0
        # Fades between scenes: main() turns them on; App() alone (the tests) switches at once.
        self.transitions = transitions
        self.fade: Fade | None = None  # while it runs, input waits and the scene holds still
        self.restart()
        if start_scene:
            self.jump_to_scene(start_scene, mode)

    # Debug menus (dev mode only).

    @property
    def runs(self):
        if self._runs is None:  # plays every path the first time it opens
            self._runs = explore.distinct_runs()
            self._labels = [explore.run_label(s) for _, s in self._runs]
        return self._runs

    @property
    def run_labels(self):
        self.runs
        return self._labels

    @property
    def scenes(self) -> list[str]:
        return list(flow.FLOW)

    @property
    def overlay_open(self) -> bool:
        return (self.settings_open or self.menu_open or self.scene_menu_open or self.main_menu is not None
                or self.mark_modal)

    # Moving through the game.

    def restart(self):
        self.voices_heard = 0
        self.state = GameState()
        self.started = time.monotonic()
        self.last_roll = None
        self.real_run = True  # played from the title: its ending counts (the jumps below don't)
        self.new_mark()
        self.enter(flow.START)

    def new_mark(self):
        """A new game's mark: one of the four plates is the rebel's, shown in D2_REBEL (M3a) and
        the one that passes in MARK. Seeded by config.RANDOM_SEED when it is set."""
        self.mark_note = mark.new_note(self.mark_rng)

    def jump_to_scene(self, scene: str, mode: str | None = None):
        """The direct route: a plausible state, then straight into the scene."""
        self.state = state_at(scene, mode)
        self.voices_heard = 0
        self.started = time.monotonic()
        self.last_roll = None
        self.real_run = False
        self.menu_open = self.scene_menu_open = False
        self.main_menu = None
        self.enter(scene)

    def jump_to_run(self, index):
        choices, _ = self.runs[index]
        _, self.state = explore.replay(choices, stop_at="D3_NEWS")
        self.voices_heard = 0
        self.real_run = False
        self.menu_open = False
        self.main_menu = None
        self.enter("D3_NEWS")

    def enter(self, scene, played: bool = False):
        """Move to a scene. Chance scenes roll as they start; minigame scenes start their game.
        `played`: reached through play (go), not a jump; then a scene of script.MINIGAME_INTRO
        shows its text first and its minigame waits (shows_intro)."""
        self.scene = scene
        self.intro = played and self.shows_intro(scene)
        self.selected = 0
        self.page = 0  # long texts show in pages; the options come on the last one
        self.typing = 0.0  # seconds the page has been writing itself
        self.mark_modal = False
        if scene == markmodal.SCENE:
            self.mark_shown = False
        spec = script.SCENES[scene]
        if spec.arrive:
            spec.arrive(self.state)
        if scene == flow.END and self.real_run:
            self.record_ending()
        if spec.chance:
            roll, total = self.rng.random(), 0.0
            p_first = spec.chance[0].probability(self.state)
            for outcome in spec.chance:
                total += outcome.probability(self.state)
                if roll < total:
                    outcome.effect(self.state)
                    self.last_roll = (scene, roll, p_first, outcome.key)
                    break
        self.play_scene_sound(scene)
        self.start_minigame()
        self.babble()

    def record_ending(self):
        """Count this game's ending, once, and save it (game/progress.py)."""
        self.reached = progress.record(self.reached, rules.ending(self.state))
        progress.save(self.progress_path, self.reached)
        self.real_run = False

    def play_scene_sound(self, scene):
        """The beds for the scene's mood, its own cue, and a whisper for each new voice against you."""
        spec = script.SCENES[scene]
        audio.clear_delayed()  # what the last scene left waiting doesn't sound over this one
        music, ambience = cues.beds(scene, script.resolve(spec.mood, self.state))
        audio.music(*music)
        audio.ambience(ambience)
        for cue_id, delay in cues.scene_cue(scene, self.state):
            audio.cue(cue_id, delay)
        voices = len(flow.revealed_voices(self.state, scene))
        if voices > self.voices_heard:
            audio.cue("sfx_voice_join")
        self.voices_heard = voices
        audio.rumor(voices)

    def plays_minigame(self, scene: str) -> bool:
        """The scene is played as its minigame, not shown as the menu of its results
        (menu_minigames, a dev mode: those menus don't fade either)."""
        return bool(script.SCENES[scene].minigame) and not self.menu_minigames

    def shows_intro(self, scene: str) -> bool:
        """Reached in play, the scene shows its text as dialogue pages before its minigame
        (script.MINIGAME_INTRO; FORGE_2's decision text before the bench). The pages have no
        options: the minigame decides."""
        return scene in script.MINIGAME_INTRO and self.plays_minigame(scene)

    def opens_as_minigame(self, scene: str) -> bool:
        """Reached in play, the scene's first screen is its minigame (not an intro page)."""
        return self.plays_minigame(scene) and not self.shows_intro(scene)

    def start_intro_minigame(self):
        """The intro's last page is left: its minigame starts (under the ink when transitions are on)."""
        audio.cue("ui_text_advance")
        self.intro = False
        self.start_minigame()

    def start_minigame(self):
        spec = script.SCENES[self.scene]
        use_game = self.plays_minigame(self.scene) and not self.intro
        extra = {"note": self.mark_note} if spec.minigame == "mark" else {}  # the plate M3a showed
        self.minigame = MINIGAMES[spec.minigame](self.state, self.scene, **extra) if use_game else None

    @property
    def on_last_page(self) -> bool:
        return self.page >= self.ui.page_count(self.scene, self.state) - 1

    @property
    def typed_out(self) -> bool:
        """The page has finished writing itself (a minigame has no page)."""
        return self.minigame is not None or self.ui.typed_out(self.scene, self.state, self.page, self.typing)

    @property
    def options(self):
        """The choices on screen: none during a minigame or its intro pages, before the text's
        last page, or while that page is still writing itself."""
        if self.minigame or self.intro or not self.on_last_page or not self.typed_out:
            return []
        return script.available_options(self.scene, self.state)

    def advance(self):
        """SPACE, ENTER or a click: the rest of a page that is still writing itself; then the next
        page, or the next scene from the last one."""
        if not self.typed_out:
            self.typing = math.inf
        elif self.shows_mark():
            self.mark_modal = self.mark_shown = True  # M3a over this page; closing it turns the page
            audio.cue("ui_text_advance")
            audio.cue("sfx_paper_slip")  # the stranger slides the paper across
        elif self.on_last_page and self.intro:
            self.through_ink(self.start_intro_minigame, **MINIGAME_FADE)  # the intro's page into its bench
        elif self.on_last_page:
            nxt = flow.next_scene(self.state, self.scene)
            if nxt is not None and self.opens_as_minigame(nxt) and not self.plays_minigame(self.scene):
                self.through_ink(self.go, **MINIGAME_FADE)  # into the bench: the minigame starts under the ink
            else:
                self.go()
        else:
            self.page += 1
            self.typing = 0.0
            audio.cue("ui_text_advance")
            self.babble()

    def babble(self):
        """A page starts: if its first line is spoken, a murmur in the speaker's voice (cues.VOICE_CUES;
        nothing for the companion or the narration). Once per page."""
        if self.minigame or self.ui.is_newspaper(self.scene, self.state):
            return
        lines = self.ui.page_lines(self.scene, self.state, self.page)
        if not lines or dialogue.tone(lines[0]) != "speech":
            return
        label = script.resolve(script.SCENES[self.scene].speaker, self.state)
        voice = cues.VOICE_CUES.get(stage.bust_person(label))
        if voice:
            audio.cue(voice)

    def shows_mark(self) -> bool:
        """The page on screen is D2_REBEL's mark page (it holds script.MARK_CUE) and the mark
        modal hasn't shown yet: advancing from it opens the modal first."""
        if self.scene != markmodal.SCENE or self.mark_shown or self.minigame:
            return False
        return script.MARK_CUE in " ".join(self.ui.page_lines(self.scene, self.state, self.page))

    def close_mark_modal(self):
        """[ESPACIO] Memorizar: the modal closes and the dialogue goes on to the next page."""
        self.mark_modal = False
        audio.cue("ui_confirm")
        self.advance()

    def go(self, option=None):
        if self.ui.is_newspaper(self.scene, self.state):
            audio.cue("sfx_newspaper_turn")  # the paper is put down
        if option is None:
            audio.cue("ui_text_advance")
        else:
            option.effect(self.state)
        nxt = flow.next_scene(self.state, self.scene)
        if nxt is not None:
            self.enter(nxt, played=True)

    def choose(self, index):
        if 0 <= index < len(self.options):
            option = self.options[index]
            audio.cue(cues.OPTION_CUES.get((self.scene, option.key), "ui_confirm"))
            if self.scene in FADE_AFTER:
                self.selected = index  # the chosen row stays lit while the screen goes dark
                self.through_ink(lambda: self.go(option))
            else:
                self.go(option)

    def through_ink(self, action, **timing):
        """Run `action` behind a fade to ink and back (game/fade.py; `timing` overrides its
        out / hold / back seconds), or at once when transitions are off."""
        if self.transitions:
            self.fade = Fade(on_covered=action, **timing)
        else:
            action()

    def finish_minigame(self):
        """The stamp has had its STAMP_SECONDS: apply the result. Into a dialogue scene it goes
        through ink, with the minigame and its stamp held still on screen as the ink comes down;
        into another minigame, at once."""
        key = self.minigame.result_key
        option = next(o for o in script.available_options(self.scene, self.state) if o.key == key)
        probe = copy.copy(self.state)  # where the result leads, without applying it yet
        option.effect(probe)
        nxt = flow.next_scene(probe, self.scene)

        def leave():
            self.minigame = None
            self.go(option)

        if nxt is not None and not self.opens_as_minigame(nxt):
            self.through_ink(leave, **MINIGAME_FADE)
        else:
            leave()

    def update(self, dt: float):
        audio.update(dt)
        if self.fade:
            self.fade.update(dt)
            if self.fade.done:
                self.fade = None
            return
        self.ui.tick(dt)
        if not self.overlay_open and not self.minigame:
            self.typing += dt  # a pause stops the typing too
        if self.minigame and not self.overlay_open:
            self.minigame.update(dt)
            if self.minigame.result_key is not None:
                self.finish_minigame()

    # The main menu: Comenzar, Finales alcanzados, Créditos, Ajustes (game/mainmenu.py).

    def show_main_menu(self):
        """A new game, with the main menu in front of its title screen (R on the ending)."""
        self.restart()
        self.main_menu = mainmenu.MENU
        self.main_index = 0

    def choose_main(self, index: int):
        """Comenzar shows the title scene, Ajustes opens over the menu, the others open a page."""
        self.main_index = index
        item = mainmenu.ITEMS[index][0]
        audio.cue("ui_confirm")
        if item == mainmenu.START:
            self.main_menu = None
            self.selected = 0
        elif item == mainmenu.SETTINGS:
            self.open_settings()
        else:
            self.main_menu = item

    def main_menu_key(self, key):
        if self.main_menu != mainmenu.MENU:  # a page: back to the menu
            if key in (pygame.K_ESCAPE, pygame.K_BACKSPACE, pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                self.main_menu = mainmenu.MENU
                audio.cue("ui_select")
            return
        count = len(mainmenu.ITEMS)
        if key in (pygame.K_ESCAPE, pygame.K_s):  # as everywhere: Ajustes, never a quit
            self.open_settings()
        elif key in (pygame.K_UP, pygame.K_LEFT, pygame.K_DOWN, pygame.K_RIGHT):
            step = -1 if key in (pygame.K_UP, pygame.K_LEFT) else 1
            self.main_index = (self.main_index + step) % count
            audio.cue("ui_select")
        elif key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
            self.choose_main(self.main_index)
        elif pygame.K_1 <= key < pygame.K_1 + count:
            self.choose_main(key - pygame.K_1)

    def main_menu_click(self, point):
        """On the menu, a row chooses it. On Créditos any click goes back; on Finales alcanzados,
        a click outside its frame."""
        if self.main_menu == mainmenu.MENU:
            for i, rect in enumerate(self.ui.main_rects):
                if rect.collidepoint(point):
                    self.choose_main(i)
        elif self.main_menu == mainmenu.CREDITS or not (
                self.ui.main_frame and self.ui.main_frame.collidepoint(point)):
            self.main_menu = mainmenu.MENU
            audio.cue("ui_select")

    def main_menu_hover(self, point):
        if self.main_menu != mainmenu.MENU:
            return
        for i, rect in enumerate(self.ui.main_rects):
            if rect.collidepoint(point) and self.main_index != i:
                self.main_index = i
                audio.cue("ui_select")

    # Settings.

    def set_dev(self, on: bool):
        self.dev = on
        self.debug = on
        if not on:
            self.menu_open = self.scene_menu_open = False

    def next_sound_level(self, step: int = 1):
        levels = config.SOUND_LEVELS
        current = min(range(len(levels)), key=lambda i: abs(levels[i] - audio.engine.level))
        audio.set_level(levels[(current + step) % len(levels)])
        self.save_prefs()

    # The screen: a window of a standard size, or fullscreen; the canvas centred in it at a whole scale.

    @staticmethod
    def desktop() -> tuple[int, int]:
        return pygame.display.get_desktop_sizes()[0]

    def window_sizes(self) -> list[tuple[int, int]]:
        return settings.window_sizes(self.desktop())

    def apply_display(self):
        if self.fullscreen:
            self.window = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            self.window_size = settings.fit_window(self.window_size, self.desktop())
            self.window = pygame.display.set_mode(self.window_size)
        rect, self.view_scale = settings.view(self.window.get_size())
        self.view = pygame.Rect(rect)
        self.screen = self.window.subsurface(self.view)
        self.window.fill((0, 0, 0))

    def set_fullscreen(self, on: bool):
        self.fullscreen = on
        self.dropdown = None  # the size list only makes sense in a window
        self.apply_display()
        self.save_prefs()

    def set_window(self, size: tuple[int, int]):
        self.window_size = size
        self.apply_display()
        self.save_prefs()

    def next_window(self, step: int = 1):
        """Left/right on the closed size row: the previous or next size, right away."""
        sizes = self.window_sizes()
        index = sizes.index(self.window_size) if self.window_size in sizes else 0
        self.set_window(sizes[(index + step) % len(sizes)])

    def save_prefs(self):
        settings.save(self.settings_path, {"fullscreen": self.fullscreen, "window": list(self.window_size),
                                           "sound": audio.engine.level})

    def present(self):
        if self.view.size != self.window.get_size():
            self.window.fill((0, 0, 0))  # the bars around the canvas
        pygame.transform.scale(self.canvas, self.view.size, self.screen)
        pygame.display.flip()

    # The options menu: ESC anywhere (a pause), S on the title screen, or Ajustes on the main menu.

    def option_rows(self) -> list[tuple[str, str, str, bool]]:
        """(id, label, value, enabled). Dev options only on the title screen, or once dev mode is on."""
        size = "el del monitor" if self.fullscreen else "{}×{}".format(*self.window_size)
        level = audio.engine.level
        rows = [
            ("fullscreen", "Pantalla completa", "SÍ" if self.fullscreen else "NO", True),
            ("resolution", "Tamaño de ventana", f"{size} {DROPDOWN}", not self.fullscreen),
            ("sound", "Sonido", "silencio" if level <= 0 else f"{level:.0%}", True),
        ]
        if self.scene == flow.START or self.dev:
            rows += [("dev", "Métricas de depuración", "SÍ" if self.dev else "NO", True),
                     ("menus", "Minijuegos como menú (pruebas rápidas)", "SÍ" if self.menu_minigames else "NO", True)]
        rows.append(("quit", "Salir del juego", "", True))
        return rows

    def open_settings(self):
        self.settings_open = True
        self.settings_index = 0
        self.dropdown = None

    def activate(self, row_id: str, step: int | None = None) -> bool:
        """Apply an option: ENTER, its number or a click (no step), or left/right (step ±1). False to quit."""
        if row_id == "quit":
            return False
        if row_id == "fullscreen":
            self.set_fullscreen(not self.fullscreen)
        elif row_id == "resolution" and not self.fullscreen:
            if step:
                self.next_window(step)
            else:
                self.open_dropdown()
        elif row_id == "sound":
            self.next_sound_level(step or 1)
        elif row_id == "dev":
            self.set_dev(not self.dev)
        elif row_id == "menus":
            self.set_menu_minigames(not self.menu_minigames)
        audio.cue("ui_select")
        return True

    def set_menu_minigames(self, on: bool):
        self.menu_minigames = on
        self.start_minigame()

    # The dropdown of window sizes: each entry says the scale the picture gets in it.

    def open_dropdown(self):
        sizes = self.window_sizes()
        labels = [f"{w}×{h}\t×{settings.view((w, h))[1]}" for w, h in sizes]
        current = sizes.index(self.window_size) if self.window_size in sizes else None
        row = [r[0] for r in self.option_rows()].index("resolution")
        self.dropdown = Dropdown(sizes, labels, current, self.ui.list_visible(row, len(sizes)), row)

    def pick_from_dropdown(self):
        """Apply the highlighted size and close the list; the options stay open in the new window."""
        size = self.dropdown.chosen
        self.dropdown = None
        if size != self.window_size:
            self.set_window(size)
        audio.cue("ui_select")

    def dropdown_key(self, key):
        if key == pygame.K_ESCAPE:
            self.dropdown = None  # only the list: the options stay open
        elif key in (pygame.K_UP, pygame.K_DOWN):
            self.dropdown.move(-1 if key == pygame.K_UP else 1)
        elif key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
            self.pick_from_dropdown()

    def dropdown_click(self, point):
        """An entry applies its size, a scroll mark scrolls, anywhere outside the list closes it."""
        ui = self.ui
        slot = next((i for i, rect in enumerate(ui.entry_rects) if rect.collidepoint(point)), None)
        if slot is not None:
            self.dropdown.hover(slot)
            self.pick_from_dropdown()
        elif ui.list_up and ui.list_up.collidepoint(point):
            self.dropdown.scroll(-1)
        elif ui.list_down and ui.list_down.collidepoint(point):
            self.dropdown.scroll(1)
        elif not (ui.list_rect and ui.list_rect.collidepoint(point)):
            self.dropdown = None

    # Input.

    def on_key(self, key) -> bool:
        """Returns False to quit."""
        alt = pygame.key.get_mods() & pygame.KMOD_ALT
        if key == pygame.K_F11 or (key in (pygame.K_RETURN, pygame.K_KP_ENTER) and alt):
            self.set_fullscreen(not self.fullscreen)
            return True
        if self.fade:  # a fade runs: keys wait
            return True

        if self.dropdown:
            self.dropdown_key(key)
            return True

        if self.settings_open:
            rows = self.option_rows()
            self.settings_index = min(self.settings_index, len(rows) - 1)
            if key in (pygame.K_ESCAPE, pygame.K_s):
                self.settings_open = False
            elif key == pygame.K_UP:
                self.settings_index = (self.settings_index - 1) % len(rows)
            elif key == pygame.K_DOWN:
                self.settings_index = (self.settings_index + 1) % len(rows)
            elif key in (pygame.K_LEFT, pygame.K_RIGHT) and rows[self.settings_index][0] != "quit":
                return self.activate(rows[self.settings_index][0], -1 if key == pygame.K_LEFT else 1)
            elif key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                return self.activate(rows[self.settings_index][0])
            elif pygame.K_1 <= key <= pygame.K_9 and key - pygame.K_1 < len(rows):
                self.settings_index = key - pygame.K_1
                return self.activate(rows[self.settings_index][0])
            return True

        if self.main_menu:
            self.main_menu_key(key)
            return True

        if self.mark_modal:  # only its close keys, and ESC for the pause; the rest waits
            if key == pygame.K_ESCAPE:
                self.open_settings()
            elif key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER):
                self.close_mark_modal()
            return True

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

        if self.scene_menu_open:
            if key in (pygame.K_ESCAPE, pygame.K_F2):
                self.scene_menu_open = False
            elif key == pygame.K_UP:
                self.scene_index = (self.scene_index - 1) % len(self.scenes)
            elif key == pygame.K_DOWN:
                self.scene_index = (self.scene_index + 1) % len(self.scenes)
            elif key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.jump_to_scene(self.scenes[self.scene_index], self.state.mode)
            return True

        if key == pygame.K_ESCAPE:  # a pause with the options, never an accidental quit
            self.open_settings()
            return True
        if key == pygame.K_F1 and self.dev:
            self.menu_open = True
        elif key == pygame.K_F2 and self.dev:
            self.scene_menu_open = True
        elif key == pygame.K_F9 and self.dev:
            self.debug = not self.debug
        elif key == pygame.K_s and self.scene == flow.START:
            self.open_settings()
        elif key == pygame.K_r and self.scene == flow.END:
            self.show_main_menu()
        elif self.minigame:
            self.minigame.handle_key(key)
        elif self.options:
            # Choices need a deliberate key: SPACE never picks an option by accident.
            if key in (pygame.K_UP, pygame.K_LEFT):
                self.selected = (self.selected - 1) % len(self.options)
                audio.cue("ui_select")
            elif key in (pygame.K_DOWN, pygame.K_RIGHT):
                self.selected = (self.selected + 1) % len(self.options)
                audio.cue("ui_select")
            elif key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.choose(self.selected)
            elif pygame.K_1 <= key <= pygame.K_9:
                self.choose(key - pygame.K_1)
        elif key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER):
            self.advance()
        return True

    def on_key_up(self, key):
        if self.minigame and not self.overlay_open and not self.fade:
            self.minigame.handle_key_up(key)

    def to_window(self, point):
        """A canvas pixel to the window position at its centre (tests click through this)."""
        s = self.view_scale
        return (self.view.x + point[0] * s + s // 2, self.view.y + point[1] * s + s // 2)

    def to_canvas(self, pos):
        """A window position to a canvas pixel, through the scale and the bars of fullscreen."""
        x = (pos[0] - self.view.x) // self.view_scale
        y = (pos[1] - self.view.y) // self.view_scale
        return (min(max(x, 0), config.VIRTUAL_W - 1), min(max(y, 0), config.VIRTUAL_H - 1))

    def on_click(self, pos):
        if self.fade:
            return True
        if self.menu_open or self.scene_menu_open:
            return
        point = self.to_canvas(pos)
        if self.dropdown:
            self.dropdown_click(point)
            return True
        if self.settings_open:
            rows = self.option_rows()
            for i, rect in enumerate(self.ui.toggle_rects[:len(rows)]):
                if rect.collidepoint(point):
                    self.settings_index = i
                    return self.activate(rows[i][0])
            self.settings_open = False  # a click outside the list closes it
            return True
        if self.main_menu:
            self.main_menu_click(point)
            return True
        if self.mark_modal:  # a click anywhere memorizes it
            self.close_mark_modal()
            return True
        if self.scene == flow.START and self.ui.settings_rect and self.ui.settings_rect.collidepoint(point):
            self.open_settings()
            return True
        if self.minigame:
            self.minigame.handle_mouse("down", point, True)
            return
        if self.options:
            for i, rect in enumerate(self.ui.option_rects):
                if rect.collidepoint(point):
                    self.choose(i)
                    return
        else:
            self.advance()

    def on_mouse_up(self, pos):
        if self.minigame and not self.overlay_open and not self.fade:
            self.minigame.handle_mouse("up", self.to_canvas(pos), False)

    def on_hover(self, pos, pressed: bool = False):
        if self.fade:
            return
        point = self.to_canvas(pos)
        if self.dropdown:
            for slot, rect in enumerate(self.ui.entry_rects):
                if rect.collidepoint(point):
                    self.dropdown.hover(slot)
            return
        if self.settings_open:
            for i, rect in enumerate(self.ui.toggle_rects):
                if rect.collidepoint(point):
                    self.settings_index = i
            return
        if self.main_menu:
            self.main_menu_hover(point)
            return
        if self.overlay_open:
            return
        if self.minigame:
            self.minigame.handle_mouse("move", point, pressed)
            return
        for i, rect in enumerate(self.ui.option_rects):
            if rect.collidepoint(point) and self.selected != i:
                self.selected = i
                audio.cue("ui_select")

    def on_wheel(self, rows: int):
        """The mouse wheel (up is positive) scrolls an open dropdown."""
        if self.dropdown:
            self.dropdown.scroll(-rows)

    # Drawing.

    def draw(self):
        if self.main_menu:
            self.ui.draw_main_menu(self.canvas, self.main_menu, self.main_index, self.reached)
        elif self.minigame:
            c = self.ui.draw_frame(self.canvas, self.scene, self.state, self.minigame.hud_coal())
            self.minigame.dev = self.debug  # dev metrics on: the mark names its plates
            self.minigame.draw(self.canvas, self.ui, c)
            self.ui.option_rects = []
        else:
            self.ui.draw(self.canvas, self.scene, self.state, self.selected, self.page, self.typing,
                         options=not self.intro)
            if self.mark_modal:
                self.ui.option_rects = []
                palette = config.PALETTES[script.resolve(script.SCENES[self.scene].mood, self.state)]
                markmodal.draw(self.canvas, self.ui, palette, self.mark_note.strokes)
        if self.fade:
            self.fade.draw(self.canvas, self.ink())
        if self.debug:
            extra = self.minigame.dev_info() if self.minigame else ""
            self.ui.draw_debug(self.canvas, self.scene, self.state,
                               time.monotonic() - self.started, self.last_roll, extra,
                               fps=(self.clock.get_fps(), self.fps))
        if self.menu_open:
            self.ui.draw_menu(self.canvas, self.run_labels, self.menu_index)
        if self.scene_menu_open:
            labels = [f"{s}   {flow.clock(s)}" for s in self.scenes]
            self.ui.draw_menu(self.canvas, labels, self.scene_index,
                              title="DEBUG: ir a una escena (ENTER).  F2 o ESC cierra.")
        if self.settings_open:
            self.ui.draw_options(self.canvas, self.option_rows(), self.settings_index,
                                 paused=self.scene != flow.START, about=self.scene == flow.START or self.dev,
                                 dropdown=self.dropdown)

    def ink(self):
        """Palette index 0 of what is on screen: what a fade covers it with."""
        mood = mainmenu.MOOD if self.main_menu else script.resolve(script.SCENES[self.scene].mood, self.state)
        return config.PALETTES[mood][0]

    def run(self):
        running = True
        while running:
            dt = min(self.clock.tick(self.fps) / 1000, config.MAX_FRAME_SECONDS)
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if not self.on_key(event.key):
                        running = False
                elif event.type == pygame.KEYUP:
                    self.on_key_up(event.key)
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if self.on_click(event.pos) is False:
                        running = False
                elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                    self.on_mouse_up(event.pos)
                elif event.type == pygame.MOUSEMOTION:
                    self.on_hover(event.pos, bool(event.buttons[0]))
                elif event.type == pygame.MOUSEWHEEL:
                    self.on_wheel(event.y)
            self.update(dt)
            self.draw()
            self.present()
        pygame.quit()


def window_arg(text: str) -> tuple[int, int]:
    """--window 1280x720 (or 1280×720): one of the standard sizes."""
    w, sep, h = text.strip().lower().replace("×", "x").partition("x")
    size = (int(w), int(h)) if sep and w.isdigit() and h.isdigit() else None
    if size not in settings.SIZES:
        known = ", ".join(f"{w}x{h}" for w, h in sorted(settings.SIZES))
        raise argparse.ArgumentTypeError(f"tamaño desconocido: {text}. Tamaños: {known}")
    return size


def main(argv=None):
    parser = argparse.ArgumentParser(description="Fixer. Rutas directas para probar: ver TESTING.md.")
    parser.add_argument("--scene", help="empezar directo en una escena o minijuego (title, forge, forge2, "
                                        "attach, attach2, mark, box, bribe, night, night2, day3, tiger o un id); "
                                        "sin --scene, o con --scene menu, abre el menú principal")
    parser.add_argument("--mode", choices=list(config.MODES), help="modo Normal o Duro para --scene")
    parser.add_argument("--dev", action="store_true", help="métricas y teclas F1, F2, F9")
    parser.add_argument("--menu-minigames", action="store_true",
                        help="minijuegos como menú de resultados, para recorrer ramas rápido")
    parser.add_argument("--fps", type=int,
                        help=f"fotogramas por segundo ({config.FPS_MIN}-{config.FPS_MAX}); "
                             "por defecto, los del monitor")
    parser.add_argument("--fullscreen", action="store_true", help="empezar en pantalla completa (F11 cambia)")
    size = parser.add_mutually_exclusive_group()
    size.add_argument("--scale", type=int, help="tamaño de la ventana: 480×360 por este número (2 = 960×720)")
    size.add_argument("--window", type=window_arg, metavar="ANCHOxALTO",
                      help="tamaño de la ventana, uno de los de Ajustes (1280x720 o 1280×720)")
    parser.add_argument("--audio-check", action="store_true",
                        help="lista los ids de sonido y qué archivo encontró cada uno, y sale")
    parser.add_argument("--attach", choices=("fit", "needle"),
                        help="acoplar encajando el brazo con la llave (fit, por defecto) o la aguja vieja (needle)")
    parser.add_argument("--forge", choices=("bench", "grid"),
                        help="forja con curvas (bench, por defecto) o la cuadrícula vieja (grid)")
    args = parser.parse_args(argv)
    if args.audio_check:
        found = audio.report()
        for cue_id, path in found.items():
            print(f"{'OK  ' if path else '--  '}{audio.KIND[cue_id]:6} {cue_id:22} {path or ''}")
        print(f"{sum(1 for p in found.values() if p)} de {len(found)} sonidos en {audio.ROOT}")
        return
    if args.forge:
        config.FORGE_STYLE = args.forge
    if args.attach:
        config.ATTACH_STYLE = args.attach
    menu = not args.scene or args.scene.strip().lower() in MENU_ALIASES
    scene = None if menu else resolve_scene(args.scene)
    App(start_scene=scene, main_menu=menu, mode=args.mode, dev=True if args.dev else None,
        menu_minigames=args.menu_minigames, fps=args.fps,
        settings_path=SETTINGS_FILE, progress_path=PROGRESS_FILE, transitions=menu,
        fullscreen=True if args.fullscreen else None, scale=args.scale, window=args.window).run()


if __name__ == "__main__":
    main()
