"""The client strip (style guide §3): what the man being served says during the bench and the fitting.

Every route: Khalil gets the new arm or the soldier does, both men served or only one. The strip
shows exactly what script.reaction returns, from the first frame until the result stamp, and
nothing when it returns None.
"""

import pygame
import pytest

from game import config, explore, script, uikit
from game.minigames import fit
from game.minigames.attach import AttachGame
from game.minigames.base import CONTENT_Y, STRIP_RULES_Y, TITLE_Y
from game.minigames.bench import BenchGame
from game.minigames.fit import FitGame
from game.rules import ELDER, SOLDIER
from main import App, state_at

STRIP_SCENES = ("FORGE_1", "FORGE_2", "ATTACH_1", "ATTACH_2")
HUD_BOTTOM = 40


def route(scene, s):
    """Who got the new arm, and whether both men are served by the time the scene starts."""
    return scene, s.first, s.soldier_served and s.elder_served


def reachable_routes():
    """{route: (state right before the scene, the choices that lead there)}, found by explore()
    and checked with replay()."""
    found, tried = {}, set()
    for choices, final, _, visited in explore.explore():
        for scene in STRIP_SCENES:
            # A guess from the end of the run, so that only a new one is replayed.
            guess = (scene, final.first, scene.startswith("ATTACH") and final.soldier_served and final.elder_served)
            if scene not in visited or guess in tried:
                continue
            tried.add(guess)
            _, s = explore.replay(choices, stop_at=scene)
            found.setdefault(route(scene, s), (s, choices))
        if len(found) == len(EXPECTED):
            break
    return found


EXPECTED = {
    ("FORGE_1", None, False): None,
    ("FORGE_2", ELDER, False): ("Soldado", script.SOLDIER_LINES["envy"]),  # he watches his arm repaired
    ("FORGE_2", SOLDIER, False): None,
    ("ATTACH_1", ELDER, False): (script.ELDER_NAME, script.GRATEFUL),
    ("ATTACH_1", ELDER, True): (script.ELDER_NAME, script.GRATEFUL),
    ("ATTACH_1", SOLDIER, False): ("Soldado", script.SOLDIER_LINES["new"]),
    ("ATTACH_1", SOLDIER, True): ("Soldado", script.SOLDIER_LINES["new"]),
    ("ATTACH_2", ELDER, True): ("Soldado", script.SOLDIER_LINES["spare"]),
    ("ATTACH_2", SOLDIER, True): (script.ELDER_NAME, script.GRATEFUL),
}
ROUTES = reachable_routes()
BG = (472, 52)  # right of the title, under the chips: always the minigame's background


def test_explore_and_replay_reach_every_route():
    assert set(ROUTES) == set(EXPECTED)


@pytest.mark.parametrize("scene", STRIP_SCENES)
def test_state_at_gives_a_plausible_state(scene):
    s = state_at(scene)
    assert route(scene, s) in EXPECTED
    if scene != "FORGE_1":
        assert s.first in (ELDER, SOLDIER)


def start(scene, s, style="fit"):
    """The app in `scene` with the state `s`, its minigame just started, the first frame drawn."""
    before, config.ATTACH_STYLE = config.ATTACH_STYLE, style
    try:
        app = App(start_scene=scene, dev=False)
        app.state = s
        app.start_minigame()
    finally:
        config.ATTACH_STYLE = before
    app.draw()
    return app


def at(app, x, y):
    return tuple(app.canvas.get_at((x, y)))[:3]


def light_pixels(app, p, x0, x1):
    return sum(at(app, x, y) == p[uikit.LIGHT] for x in range(x0, x1) for y in range(66, 77))


def assert_fit_strip(app, p, speaker, line):
    """The fitting's strip (Penpot M2): the name uppercase on an accent plate at (9,92), the line in
    the story font, ink, in a light box from (9,107) to (329,130), one row."""
    name_w = app.ui.body.width(speaker.upper()) + 8
    assert at(app, 9, 92) == at(app, 9 + name_w - 1, 102) == p[uikit.ACCENT]   # the name plate
    assert at(app, 9 + name_w, 92) == p[uikit.INK]
    box = fit.LINE_BOX
    assert at(app, box.x, box.y) == at(app, box.right - 1, box.bottom - 1) == p[uikit.LIGHT]
    ink = lambda x0, x1: sum(at(app, x, y) == p[uikit.INK] for x in range(x0, x1) for y in range(box.y, box.bottom))
    end = box.x + 4 + app.ui.story.width(line)
    assert ink(box.x, end) > 40 and ink(end + 1, box.right) == 0


@pytest.mark.parametrize("key", sorted(EXPECTED, key=str), ids=lambda k: f"{k[0]}-{k[1]}-{'both' if k[2] else 'one'}")
def test_the_strip_shows_what_script_reaction_returns(key):
    scene, s = key[0], ROUTES[key][0]
    assert script.reaction(scene, s) == EXPECTED[key]
    app = start(scene, s)
    game = app.minigame
    assert isinstance(game, BenchGame if scene.startswith("FORGE") else FitGame)
    p = game.palette()
    assert game.reaction() == EXPECTED[key]
    if EXPECTED[key] is None:  # no strip at all (no objective plate yet either)
        for x, y in ((16, 60), (17, 61), (240, 72), (463, 83)):
            assert at(app, x, y) == at(app, *BG), (x, y)
        return
    speaker, line = EXPECTED[key]
    if isinstance(game, FitGame):  # the fitting has the board's own strip (Penpot M2)
        assert_fit_strip(app, p, speaker, line)
        return
    assert at(app, 16, 60) == p[uikit.SHADOW] and at(app, 17, 61) == p[uikit.INK]
    name_w = app.ui.body.width(speaker.upper()) + 8
    assert at(app, 22, 66) == at(app, 22 + name_w - 1, 76) == p[uikit.ACCENT]   # the name plate
    assert at(app, 22 + name_w, 66) == p[uikit.INK]
    text_x = 22 + name_w + uikit.CLIENT_PAD
    assert light_pixels(app, p, text_x, text_x + app.ui.body.width(line)) > 20
    assert light_pixels(app, p, text_x + app.ui.body.width(line) + 1, 462) == 0  # one row, nothing after


@pytest.mark.parametrize("key", [("FORGE_2", ELDER, False), ("ATTACH_1", SOLDIER, True)])
def test_the_line_goes_when_the_result_stamp_shows(key):
    scene, s = key[0], ROUTES[key][0]
    app = start(scene, s)
    app.update(3.0)  # it never types: the same frame after a while
    app.draw()
    plate = (12, 93) if scene.startswith("ATTACH") else (22, 66)  # the fitting's strip is the board's (M2)
    assert at(app, *plate) == app.minigame.palette()[uikit.ACCENT]
    app.minigame.finish(script.SCENES[scene].options[0].key, "LISTO")
    app.draw()
    assert at(app, 17, 61) == at(app, *plate) == at(app, *BG)


def test_the_needle_fallback_has_the_strip_too():
    key = ("ATTACH_1", ELDER, False)
    app = start("ATTACH_1", ROUTES[key][0], style="needle")
    assert isinstance(app.minigame, AttachGame)
    assert at(app, 22, 66) == app.minigame.palette()[uikit.ACCENT]
    assert app.minigame.shoulder.y >= CONTENT_Y


def test_every_line_fits_the_strip_in_one_row():
    pygame.init()
    font = App(dev=False).ui.body
    lines = {r for r in EXPECTED.values() if r}
    assert lines == {r for r in (script.reaction(k[0], s) for k, (s, _) in ROUTES.items()) if r}
    for speaker, line in lines:
        assert uikit.client_width(font, speaker, line) <= uikit.CLIENT_STRIP.w - uikit.CLIENT_PAD, line


def test_the_header_and_content_clear_the_chips_and_the_strip():
    app = App(start_scene="FORGE_2", dev=False)
    title_font = app.ui.title
    for title in ("ACOPLAR", "ACOPLAR EL BRAZO USADO"):
        ink = title_font.render(title, True, (255, 255, 255)).get_bounding_rect()
        assert TITLE_Y + ink.top > HUD_BOTTOM and TITLE_Y + ink.bottom < uikit.CLIENT_STRIP.top, title
    assert STRIP_RULES_Y >= uikit.CLIENT_STRIP.bottom + 2
    assert STRIP_RULES_Y + app.ui.small.get_height() <= CONTENT_Y
    # The bench (Penpot M1) has its title in its own header and its rules over the strip, at y 44;
    # all of it sits under the strip. Its whole layout is checked in test_bench.py.
    bench = app.minigame
    assert bench.plane.y > uikit.CLIENT_STRIP.bottom and all(r.y > uikit.CLIENT_STRIP.bottom for _, r in bench.buttons)
    assert bench.skip_rect.y > uikit.CLIENT_STRIP.bottom
    fit = start("ATTACH_1", ROUTES[("ATTACH_1", ELDER, False)][0]).minigame
    assert fit.seat_rect.y >= CONTENT_Y and fit.pain_y > fit.seat_rect.bottom + 12
