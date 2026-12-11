"""The attach as a fitting: align the plate on the studs, seat it, tighten with the wrench.

Its result is the same m0..m3 as before (bolts forced or too tight), so the rules don't change.
"""

import pygame
import pytest

from game import audio, config, script
from game.minigames.fit import PATTERNS, PORT, SNAP, FitModel, pain_cue
from main import App

STEP = 1 / 240


def align(model: FitModel, angle: float = 0.0, dx: float = 0.0) -> FitModel:
    model.move_to(PORT[0] + dx, PORT[1])
    model.angle = angle
    return model


def tighten(model: FitModel, how: str = "clean") -> str:
    """Hold the wrench and release: in the zone, too early, or let it strip."""
    model.press()
    if how == "loose":
        model.update(STEP)
        return model.release()
    if how == "strip":
        while True:
            result = model.update(STEP)
            if result:
                return result
    while not model.in_zone():
        model.update(STEP)
    if how == "late":
        lo, hi = model.zone_bounds()
        while model.reading() <= hi:
            model.update(STEP)
    return model.release()


def test_a_perfect_fit_bleeds_nothing():
    m = align(FitModel("soldier", "good"))
    assert m.catches() == [0, 1, 2]
    assert m.seat() == 0 and m.phase == "tighten"
    for _ in range(3):
        assert tighten(m) == "clean"
    assert m.finished and m.result_key() == "m0" and m.pain == 0


def test_a_stud_left_in_the_air_is_forced_and_hurts():
    m = align(FitModel("elder", "good"), dx=SNAP + 3)  # nudged: only part of the plate catches
    caught = len(m.catches())
    assert caught < m.total
    assert m.seat() == m.total - caught and m.pain == m.total - caught
    while not m.finished:
        tighten(m)
    assert m.misses >= m.total - caught


def test_too_early_comes_loose_and_too_late_bleeds():
    m = align(FitModel("soldier", "ok"))
    m.seat()
    assert tighten(m, "loose") == "loose" and m.current == 0 and m.misses == 0  # try again
    assert tighten(m, "late") == "tight" and m.pain == 1
    assert tighten(m, "strip") == "tight" and m.pain == 2  # past the limit
    assert tighten(m) in ("clean", "tight")
    assert m.finished and m.misses >= 2


def test_pain_makes_the_customer_tremble_wider_and_faster():
    calm, hurt = FitModel("soldier", "good"), FitModel("soldier", "good")
    hurt.pain = 2
    widest = lambda m: max(abs(m.sway()[0]) for m.t in [i / 100 for i in range(400)])
    assert widest(hurt) > widest(calm)
    assert hurt.rate > calm.rate


def off_by(angle: float, target: float) -> float:
    return abs((angle - target + 180) % 360 - 180)


@pytest.mark.parametrize("pattern", ["soldier", "elder"])
def test_each_port_is_a_key_only_one_angle_catches_every_stud(pattern):
    full = [a for a in range(0, 360) if len(align(FitModel(pattern, "good"), a).catches()) == 3]
    assert 0 in full and all(off_by(a, 0) <= 15 for a in full), full
    assert len(align(FitModel(pattern, "good"), FitModel(pattern, "good").angle).catches()) < 3  # the start pose


def test_the_worn_spare_fits_two_ways():
    full = [a for a in range(0, 360) if len(align(FitModel("spare", "ok"), a).catches()) == 2]
    assert 0 in full and 180 in full
    assert all(min(off_by(a, 0), off_by(a, 180)) <= 15 for a in full), full


def test_a_better_forge_gives_a_wider_zone():
    widths = [FitModel("soldier", fit).zone for fit in ("good", "ok", "poor")]
    assert widths == sorted(widths, reverse=True)


@pytest.mark.parametrize("scene, pattern", [("ATTACH_1", "soldier"), ("ATTACH_1", "elder"), ("ATTACH_2", "spare")])
def test_every_result_is_an_option_of_its_scene(scene, pattern):
    keys = {o.key for o in script.SCENES[scene].options}
    total = len(PATTERNS[pattern])
    seen = set()
    for forced in range(total + 1):
        for tight in range(total - forced + 1):
            m = FitModel(pattern, "good")
            # misalign: keep only `total - forced` studs under holes, by moving far for all-forced
            if forced == total:
                m.move_to(0, 0)
            elif forced:
                align(m)
                m.seat()
                m.forced, m.bolts = forced, dict(list(m.bolts.items())[:total - forced])
                m.pain = forced
            else:
                align(m)
            if m.phase == "align":
                m.seat()
            for k in range(tight):
                tighten(m, "strip")
            while not m.finished:
                tighten(m)
            seen.add(m.result_key())
    assert seen == keys


def test_fitting_an_arm_in_the_app_with_mouse_and_keys():
    app = App(start_scene="ATTACH_1")
    game, m = app.minigame, app.minigame.model
    grab = (round(m.x), round(m.y))
    game.handle_mouse("down", grab, True)
    game.handle_mouse("move", PORT, True)
    game.handle_mouse("up", PORT, False)
    m.angle = 0.0
    app.draw()
    app.on_key(pygame.K_RETURN)  # seat
    assert m.phase == "tighten" and m.forced == 0
    while not m.finished:
        app.on_key(pygame.K_SPACE)
        while not m.in_zone():
            app.update(STEP)
        app.draw()  # the spark
        app.on_key_up(pygame.K_SPACE)
    app.update(2.0)
    assert app.state.misses == 0 and app.scene != "ATTACH_1"


def test_the_spare_fitting_has_two_studs_and_its_own_misses():
    app = App(start_scene="ATTACH_2")
    m = app.minigame.model
    assert m.total == config.SPARE_BOLTS
    m.move_to(0, 0)
    app.on_key(pygame.K_RETURN)  # seated with both studs in the air
    app.update(2.0)
    assert app.state.misses2 == 2


def test_the_fitting_sounds(monkeypatch):
    heard = audio.Recorder()
    monkeypatch.setattr(audio, "engine", heard)
    app = App(start_scene="ATTACH_1")
    m = app.minigame.model
    m.move_to(PORT[0] + 30, PORT[1])
    app.on_key(pygame.K_RETURN)
    assert "sfx_seat" in heard.cues() and "sfx_breath_hiss" in heard.cues()
    assert pain_cue(app.minigame.who, m.misses) in heard.cues()  # a grunt by how many studs were forced
    if m.phase == "tighten":
        app.on_key(pygame.K_SPACE)
        assert ("loop", "sfx_wrench") in heard.calls
        while not m.in_zone():
            app.update(STEP)
        app.update(STEP)
        assert "sfx_torque_click" in heard.cues()
        app.on_key_up(pygame.K_SPACE)
        assert heard.cues()[-1] in ("sfx_bolt_clean", "sfx_bolt_tight")
