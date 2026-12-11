"""The fitting's look (Penpot "M2 · Acoplar"): the arm art on the table, the arm tag, the bolt
squares and the controls bar. Only the drawing: the rules are in test_fit.py."""

import copy
import math

import pytest

from game import art, uikit
from game.minigames.fit import PLATE_RADIUS, PORT, FitGame
from game.rules import ELDER, SOLDIER
from main import App, state_at

STEP = 1 / 240
CASES = {  # (scene, who got the new arm): Khalil new, Khalil spare, soldier new, soldier spare
    "khalil-new": ("ATTACH_1", ELDER), "khalil-spare": ("ATTACH_2", SOLDIER),
    "soldier-new": ("ATTACH_1", SOLDIER), "soldier-spare": ("ATTACH_2", ELDER),
}
_STATES = {}


def start(scene: str, first: str) -> App:
    if scene not in _STATES:
        _STATES[scene] = state_at(scene)
    app = App(start_scene=scene, dev=False)
    app.state = copy.deepcopy(_STATES[scene])
    app.state.first = first
    app.start_minigame()
    app.draw()
    return app


def at(app, x, y):
    return tuple(app.canvas.get_at((round(x), round(y))))[:3]


@pytest.mark.parametrize("case", CASES)
def test_each_case_draws_its_arm_art(case):
    app = start(*CASES[case])
    game = app.minigame
    assert isinstance(game, FitGame)
    assert game.arm_id == ("arm_old" if game.spare else "arm_new")
    assert game.who == (ELDER if case.startswith("khalil") else SOLDIER)
    sprite, rect = game.arm_sprite()
    key = sprite.get_colorkey()
    (cx, cy), _ = game.arm_pose()
    far = [(x, y) for x in range(sprite.get_width()) for y in range(sprite.get_height())
           if sprite.get_at((x, y)) != key and math.dist((rect.x + x, rect.y + y), (cx, cy)) > PLATE_RADIUS + 10]
    assert len(far) > 500
    for x, y in far[::50]:  # the art's own pixels, where nothing else is drawn over it
        assert at(app, rect.x + x, rect.y + y) == tuple(sprite.get_at((x, y)))[:3]


def test_without_the_file_the_placeholder_plate_is_drawn(monkeypatch):
    real = art.load
    monkeypatch.setattr(art, "load", lambda art_id, *a, **k: None if art_id.startswith("arm_") else real(art_id, *a, **k))
    for scene, first in CASES.values():
        app = start(scene, first)
        game = app.minigame
        assert game.arm_sprite() is None
        poly = game.arm_polygon(106, 166, 11)  # the forearm's rectangle
        middle = (sum(x for x, _ in poly) / 4, sum(y for _, y in poly) / 4)
        assert at(app, *middle) == game.palette()[uikit.LIGHT]


@pytest.mark.parametrize("scene, text", [("ATTACH_1", "BRAZO NUEVO"), ("ATTACH_2", "BRAZO USADO")])
def test_the_arm_tag(scene, text):
    app = start(scene, ELDER)
    game, p = app.minigame, app.minigame.palette()
    assert game.arm_tag() == text
    w = app.ui.body.width(text) + 8
    assert at(app, 1, 1) == at(app, w - 1, 10) == p[uikit.LIGHT]
    assert at(app, w, 5) == p[uikit.INK]  # the band after it
    assert sum(at(app, x, y) == p[uikit.INK] for x in range(w) for y in range(11)) > 20  # the letters


def tighten(model, strip: bool = False) -> str:
    model.press()
    if strip:
        while True:
            result = model.update(STEP)
            if result:
                return result
    while not model.in_zone():
        model.update(STEP)
    return model.release()


def square(app, rect):
    """'pending' (a mid outline), 'clean' (light) or 'blood', read from the canvas."""
    p = app.minigame.palette()
    inside = at(app, rect.x + 1, rect.y + 1)
    if at(app, rect.x, rect.y) == p[uikit.MID] and inside == p[uikit.INK]:
        return "pending"
    return "clean" if inside == p[uikit.LIGHT] else inside


def test_the_bolt_squares_count_the_bolts_and_color_by_result():
    from game.minigames.base import BLOOD
    app = start("ATTACH_1", SOLDIER)
    game, m = app.minigame, app.minigame.model
    assert game.bolt_states() == ["pending"] * 3
    assert [square(app, r) for r in game.bolt_rects()] == ["pending"] * 3
    m.move_to(*PORT)
    m.angle = 0.0
    assert m.seat() == 0
    assert tighten(m, strip=True) == "tight" and tighten(m) == "clean"
    app.draw()
    assert game.bolt_states() == ["blood", "clean", "pending"]
    assert [square(app, r) for r in game.bolt_rects()] == [BLOOD, "clean", "pending"]

    spare = start("ATTACH_2", ELDER)  # the worn spare: two bolts, both forced
    game, m = spare.minigame, spare.minigame.model
    assert len(game.bolt_rects()) == 2
    m.move_to(0, 0)
    assert m.seat() == 2
    spare.draw()
    assert game.bolt_states() == ["blood", "blood"]
    assert [square(spare, r) for r in game.bolt_rects()] == [BLOOD, BLOOD]


def test_the_bar_shows_the_real_keys():
    app = start("ATTACH_1", ELDER)
    game, p = app.minigame, app.minigame.palette()
    keys = lambda: [text for text, key in game.bar_parts() if key]
    words = lambda: " ".join(text for text, _ in game.bar_parts())
    assert keys() == ["[ARRASTRA/FLECHAS]", "[Q/E]", "[ENTER]", "[ESC]"]
    assert "Girar" in words() and "Encajar" in words() and "Ajustes" in words()
    assert at(app, uikit.BAR_TEXT[0], uikit.BAR_TEXT[1] + 2) == p[uikit.ACCENT]  # the first key's plate
    game.model.move_to(*PORT)
    game.model.angle = 0.0
    game.model.seat()
    assert keys() == ["[ESPACIO/CLIC]", "[ESC]"]
    assert "Mantén" in words()
    assert "Acoplar" not in words() and "Llave" not in words()  # the board's labels are wrong
