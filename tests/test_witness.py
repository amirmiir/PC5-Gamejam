"""The soldier's companion as a silent witness (my-docs/style-guide.md §3, Portraits): his bust
stands on the right, facing the speaker, on every page of the scenes that stage him."""

import numpy as np
import pygame
import pytest

from game import art, config, dialogue, explore, figures, hud, script, stage, textui
from game.rules import COMPANION, SOLDIER
from game.textui import (BOX_SHADE, PORTRAIT_BOTTOM, PORTRAIT_SCALE, PORTRAIT_X, WITNESS_MIRROR, TextUI,
                         dimmed_bust)
from main import App

SIZE = (config.VIRTUAL_W, config.VIRTUAL_H)
# His scenes, and whether he is dimmed there (background) or at full brightness.
DIMMED = {"D1_SOLDIER": True, "DECISION": True, "REFUSAL": False, "BOTH_REFUSED": False}
INDEX_DIM = {0: 0, 1: 0, 2: 1, 3: 2, 4: 1}  # mainmenu.dim's map: one step darker
SPEAKER_RIGHT = PORTRAIT_X + 146 * PORTRAIT_SCALE  # the speaker's rect ends at x 312
ABOVE_BOX = (60, dialogue.BOXES["dialogue"].top)   # rows under the HUD and the rumor line, over the box
CHIPS = [hud.COINS, hud.COAL, hud.FAMILY, hud.CLOCK] + [pygame.Rect(x, hud.COINS.y, hud.VOICE_W, hud.COINS.h)
                                                        for x in hud.VOICE_X]


@pytest.fixture(autouse=True)
def black_backdrop(monkeypatch):
    """The portraits stand on black (config.BACKDROP "black"), so what they draw is easy to see."""
    pygame.init()
    monkeypatch.setattr(config, "BACKDROP", "black")


def palette(app, scene):
    return config.PALETTES[stage.mood_of(scene, app.state)]


def shop(app, scene, bust=True, witness=True, monkeypatch=None):
    """draw_shop on black; with `witness` False, as it was before the witness existed."""
    canvas = pygame.Surface(SIZE)
    if witness:
        app.ui.draw_shop(canvas, scene, app.state, palette(app, scene), bust=bust)
    else:
        with monkeypatch.context() as m:
            m.setattr(TextUI, "witness", lambda self, scene, state: None)
            app.ui.draw_shop(canvas, scene, app.state, palette(app, scene), bust=bust)
    return canvas


def witness_image(scene, state, mirror=WITNESS_MIRROR):
    """His bust as the scene should show it, at ×2: dimmed or not, facing the speaker."""
    mood = stage.mood_of(scene, state)
    image = dimmed_bust(COMPANION, mood) if DIMMED[scene] else figures.bust(COMPANION, mood)
    if mirror:
        image = pygame.transform.flip(image, True, False)
    big = pygame.transform.scale_by(image, PORTRAIT_SCALE)
    big.set_colorkey(config.TRANSPARENT_RGB)
    return big


def reference(scene, state, mirror=WITNESS_MIRROR):
    """Black, with his bust standing on the box's bottom edge, its own right edge at x 460."""
    big = witness_image(scene, state, mirror)
    canvas = pygame.Surface(SIZE)
    canvas.blit(big, (460 - big.get_bounding_rect().right, PORTRAIT_BOTTOM - big.get_height()))
    return canvas


def region(canvas, x0=SPEAKER_RIGHT, rows=ABOVE_BOX):
    return pygame.surfarray.array3d(canvas)[x0:, rows[0]:rows[1]]


def changed(a, b) -> pygame.Rect:
    """The bounding box of the pixels that differ between two canvases."""
    xs, ys = np.nonzero((pygame.surfarray.array3d(a) != pygame.surfarray.array3d(b)).any(axis=2))
    return pygame.Rect(xs.min(), ys.min(), xs.max() + 1 - xs.min(), ys.max() + 1 - ys.min())


@pytest.mark.parametrize("scene", DIMMED)
def test_the_witness_stands_on_the_right_facing_the_speaker(scene, monkeypatch):
    """At ×2, his right edge at x 460, his feet on the box's bottom edge (y 328); oriented so he faces
    left, toward the speaker. bust_companion.png already faces left, so it is drawn unflipped
    (WITNESS_MIRROR); the flipped bust would be a different picture."""
    app = App(start_scene=scene)
    canvas = shop(app, scene, bust=False)
    empty = shop(app, scene, bust=False, witness=False, monkeypatch=monkeypatch)
    where = changed(canvas, empty)
    assert where.right == 460 and where.bottom == PORTRAIT_BOTTOM
    assert np.array_equal(region(canvas), region(reference(scene, app.state)))
    assert not np.array_equal(region(reference(scene, app.state, not WITNESS_MIRROR)),
                              region(reference(scene, app.state)))
    assert not WITNESS_MIRROR  # the art faces left today; flip it only if it is redrawn facing right


@pytest.mark.parametrize("scene", DIMMED)
def test_he_is_there_on_every_page(scene):
    """Narration pages too: he is in the room the whole time. Above the box he looks the same on
    every page; on speech pages the speaker stands left of him."""
    app = App(start_scene=scene)
    ref = reference(scene, app.state)
    layout = app.ui.layout(scene, app.state)
    for page, lines in enumerate(layout.pages):
        canvas = pygame.Surface(SIZE)
        app.ui.draw(canvas, scene, app.state, 0, page)
        labels = layout.labels if page == len(layout.pages) - 1 else []  # the box grows with them
        rows = (ABOVE_BOX[0], dialogue.box_rect(layout.kind, len(lines), len(labels), app.ui.story.line).top)
        assert np.array_equal(region(canvas, rows=rows), region(ref, rows=rows)), page


def test_dimmed_is_the_bust_one_index_darker():
    """No alpha: each pixel of the dimmed bust is the undimmed one's index moved one step down
    (1→0, 2→1, 3→2, 4→1), in his tinted colors; the transparent key stays."""
    for mood in {stage.mood_of(scene, App(start_scene=scene).state) for scene in DIMMED}:
        colors = art.tinted(art.palette(mood), figures.TINTS[COMPANION])
        index_of = {tuple(c): i for i, c in enumerate(colors[:5])}
        assert len(index_of) == 5 and config.TRANSPARENT_RGB not in index_of
        full = pygame.surfarray.array3d(figures.bust(COMPANION, mood))
        dim = pygame.surfarray.array3d(dimmed_bust(COMPANION, mood))
        expected = full.copy()
        for rgb, i in index_of.items():
            expected[(full == rgb).all(axis=2)] = colors[INDEX_DIM[i]]
        assert np.array_equal(dim, expected), mood
        assert not np.array_equal(dim, full)


@pytest.mark.parametrize("scene", DIMMED)
def test_dimmed_in_the_background_full_when_he_matters(scene):
    """D1_SOLDIER and DECISION: dimmed. REFUSAL and BOTH_REFUSED (he saw everything): full."""
    app = App(start_scene=scene)
    canvas = shop(app, scene, bust=False)
    mood = stage.mood_of(scene, app.state)
    full = pygame.transform.scale_by(figures.bust(COMPANION, mood), PORTRAIT_SCALE)
    full.set_colorkey(config.TRANSPARENT_RGB)
    lit = pygame.Surface(SIZE)
    lit.blit(full, (460 - full.get_bounding_rect().right, PORTRAIT_BOTTOM - full.get_height()))
    assert np.array_equal(region(canvas), region(lit)) != DIMMED[scene]


def test_he_shows_in_no_other_scene():
    """Over every path: in his four scenes, always; anywhere else, never."""
    ui, seen = TextUI(), set()

    def visit(scene, s):
        assert (ui.witness(scene, s) == COMPANION) is (scene in DIMMED), scene
        seen.add(scene)

    for _ in explore.explore(visit=visit):
        pass
    assert set(DIMMED) <= seen and len(seen) > len(DIMMED)
    state = App(start_scene="D1_SOLDIER").state
    for scene in script.SCENES:  # and in the scenes no path reaches
        if scene not in DIMMED:
            assert ui.witness(scene, state) is None, scene


def test_never_when_he_is_the_speaker(monkeypatch):
    """If a scene ever gave him a line, he would be the speaker's portrait, on the left, and not
    also the witness on the right."""
    app = App(start_scene="D1_SOLDIER")
    real = stage.speaker
    monkeypatch.setattr(stage, "speaker", lambda scene, s: COMPANION if scene == "D1_SOLDIER" else real(scene, s))
    assert app.ui.witness("D1_SOLDIER", app.state) is None
    canvas = shop(app, "D1_SOLDIER")
    assert not region(canvas).any()                                   # nothing right of the speaker
    assert app.ui.draw_portrait(pygame.Surface(SIZE), "D1_SOLDIER", app.state).x == PORTRAIT_X


@pytest.mark.parametrize("right", [460, 330])
def test_the_speaker_draws_as_before_and_on_top(right, monkeypatch):
    """D1_SOLDIER's speech page: the soldier's portrait is where it was, and wherever it has a pixel
    the canvas shows it, as before the witness. At x 460 the two figures don't touch, so the
    witness is also pulled in to 330, where they overlap, to see the speaker stay on top."""
    monkeypatch.setattr(textui, "WITNESS_RIGHT", right)
    app = App(start_scene="D1_SOLDIER")
    both = shop(app, "D1_SOLDIER")
    before = shop(app, "D1_SOLDIER", witness=False, monkeypatch=monkeypatch)
    speaker = app.ui.draw_portrait(pygame.Surface(SIZE), "D1_SOLDIER", app.state)
    assert speaker.topleft == (PORTRAIT_X, PORTRAIT_BOTTOM - 292) and speaker.size == (292, 292)
    mood = stage.mood_of("D1_SOLDIER", app.state)
    big = pygame.transform.scale_by(figures.bust(SOLDIER, mood, stage.arm_of(SOLDIER, app.state)), PORTRAIT_SCALE)
    big.set_colorkey(config.TRANSPARENT_RGB)
    mask = pygame.mask.from_surface(big)
    witness = changed(both, before)  # where the witness shows
    overlap = 0
    for x in range(0, 292, 2):
        for y in range(10, 292, 2):
            if mask.get_at((x, y)):
                xy = (speaker.x + x, speaker.y + y)
                assert both.get_at(xy) == before.get_at(xy), xy
                overlap += witness.collidepoint(xy)
    assert bool(overlap) == (right == 330)


@pytest.mark.parametrize("scene", DIMMED)
def test_no_portrait_covers_the_hud_chips(scene, monkeypatch):
    """The busts at ×2 reach up to y 36, into the chips' rows (16–40); the chips draw after them."""
    app = App(start_scene=scene)
    canvas = shop(app, scene)
    empty = shop(app, scene, bust=False, witness=False, monkeypatch=monkeypatch)
    big = witness_image(scene, app.state)
    rect = pygame.Rect(460 - big.get_bounding_rect().right, PORTRAIT_BOTTOM - big.get_height(), *big.get_size())
    assert any(rect.colliderect(chip) for chip in CHIPS)
    for chip in CHIPS:
        for x in range(chip.left, chip.right):
            for y in range(chip.top, chip.bottom):
                assert canvas.get_at((x, y)) == empty.get_at((x, y)), (scene, x, y)


def test_the_box_darkens_him_on_narration_pages_too():
    """DECISION's first page is the narrator's: the box still shows his lower part, darkened like the
    speaker's behind a speech box."""
    app = App(start_scene="DECISION")
    lines = app.ui.page_lines("DECISION", app.state, 0)
    assert not lines[0].startswith(dialogue.SPEECH)
    canvas = pygame.Surface(SIZE)
    app.ui.draw(canvas, "DECISION", app.state, 0, 0)
    behind = shop(app, "DECISION", bust=False)
    seen = 0
    for x in range(320, 456, 3):
        for y in range(312, 325, 2):
            back = tuple(behind.get_at((x, y)))[:3]
            if back != (0, 0, 0):
                seen += 1
                assert all(abs(a - b * BOX_SHADE[0] / 255) <= 1 for a, b in zip(tuple(canvas.get_at((x, y)))[:3], back))
    assert seen
