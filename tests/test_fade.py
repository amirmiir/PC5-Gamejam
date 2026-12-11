"""The fade (game/fade.py), and the one after the difficulty modal: TITLE -> ink -> D1_NEWS."""

import pygame
import pytest

import main as main_module
from game import config, flow
from game.fade import Fade
from main import App


def to_choices(app):
    """ENTER through the intro's pages (the difficulty modal has two) until its options show."""
    for _ in range(10):
        if app.options:
            return app
        app.on_key(pygame.K_RETURN)
    raise AssertionError("no options")

INK = config.PALETTES["night"][0]


# The effect.

def test_out_hold_back_on_time():
    fade = Fade()
    assert (fade.out, fade.hold, fade.back, fade.length) == (0.4, 0.2, 0.4, pytest.approx(1.0))
    for t, cover in ((0.0, 0.0), (0.2, 0.5), (0.4, 1.0), (0.5, 1.0), (0.6, 1.0), (0.8, 0.5), (1.0, 0.0)):
        fade.t = t
        assert fade.cover() == pytest.approx(cover), t


def test_on_covered_runs_once_when_the_screen_is_first_ink():
    calls = []
    fade = Fade(on_covered=lambda: calls.append(fade.t))
    fade.update(0.39)
    assert calls == []
    fade.update(0.02)
    assert calls == [pytest.approx(0.41)]
    fade.update(0.3)
    assert len(calls) == 1 and not fade.done
    fade.update(0.3)
    assert fade.done and len(calls) == 1


def test_a_long_frame_still_switches_once():
    calls = []
    fade = Fade(on_covered=lambda: calls.append(1))
    fade.update(5.0)
    assert calls == [1] and fade.done


def test_dt_not_frames():
    slow, fast = Fade(), Fade()
    for _ in range(36):  # 0.6 s at 60 fps
        slow.update(1 / 60)
    for _ in range(3):   # 0.6 s at 5 fps
        fast.update(0.2)
    assert slow.t == pytest.approx(fast.t) and slow.cover() == pytest.approx(fast.cover())


def test_a_fade_in_only_switches_at_once_and_uncovers():
    calls = []
    fade = Fade(out=0, hold=0, back=0.6, on_covered=lambda: calls.append(1))
    assert fade.cover() == 1.0
    fade.update(0.0)
    assert calls == [1]
    fade.update(0.3)
    assert fade.cover() == pytest.approx(0.5)


def scene_canvas():
    canvas = pygame.Surface((config.VIRTUAL_W, config.VIRTUAL_H))
    p = config.PALETTES["night"]
    for i, color in enumerate(p[1:5]):
        canvas.fill(color, (i * 120, 0, 120, config.VIRTUAL_H))
    return canvas


def colors(canvas):
    return {tuple(canvas.get_at((x, y)))[:3] for x in range(0, config.VIRTUAL_W, 3) for y in range(0, config.VIRTUAL_H, 3)}


def test_the_cover_is_a_dither_of_ink_no_new_colors():
    before = scene_canvas()
    palette = colors(before)
    for t, ink_share in ((0.0, 0.0), (0.2, 0.5), (0.4, 1.0)):
        fade, canvas = Fade(), before.copy()
        fade.t = t
        fade.draw(canvas, INK)
        seen = colors(canvas)
        assert seen <= palette | {INK}, t  # every pixel is the scene's own or ink
        inked = sum(1 for x in range(config.VIRTUAL_W) for y in range(0, config.VIRTUAL_H, 4)
                    if tuple(canvas.get_at((x, y)))[:3] == INK)
        assert inked / (config.VIRTUAL_W * config.VIRTUAL_H // 4) == pytest.approx(ink_share, abs=0.02), t


# After the difficulty modal.

def test_choosing_a_difficulty_fades_to_ink_then_into_day_one():
    app = to_choices(App(transitions=True))
    assert app.scene == flow.START
    app.on_key(pygame.K_2)  # Duro
    assert app.scene == flow.START and app.fade is not None and app.selected == 1
    assert app.state.mode != "harsh"  # nothing is applied until the screen is dark
    app.update(0.39)
    assert app.scene == flow.START
    app.update(0.02)
    assert app.scene == "D1_NEWS" and app.state.mode == "harsh"
    app.draw()
    assert {tuple(app.canvas.get_at((x, 180)))[:3] for x in range(0, 480, 7)} == {app.ink()[:3]}  # held
    app.update(0.6)
    assert app.fade is None
    app.draw()
    assert len({tuple(app.canvas.get_at((x, 180)))[:3] for x in range(0, 480, 7)}) > 1  # the paper shows


def test_input_waits_while_the_fade_runs():
    app = to_choices(App(transitions=True))
    app.draw()
    app.on_key(pygame.K_1)
    app.update(0.2)
    assert app.on_key(pygame.K_ESCAPE) is True and not app.settings_open
    assert app.on_key(pygame.K_2) is True
    app.on_click(app.to_window((240, 300)))
    app.on_hover(app.to_window((240, 300)))
    assert app.selected == 0
    app.update(0.25)  # covered: the scene changes underneath
    assert app.scene == "D1_NEWS" and app.state.mode == "normal"
    app.on_key(pygame.K_SPACE)
    assert app.scene == "D1_NEWS"  # SPACE during the fade in doesn't turn the paper
    app.update(0.6)
    app.on_key(pygame.K_SPACE)
    assert app.scene != "D1_NEWS"


def test_the_scene_holds_still_behind_the_fade():
    app = to_choices(App(transitions=True))
    app.on_key(pygame.K_1)
    app.update(0.45)
    typing = app.typing
    app.update(0.3)
    assert app.typing == typing


def test_tests_and_start_scenes_switch_at_once():
    app = to_choices(App())
    app.on_key(pygame.K_1)
    assert app.scene == "D1_NEWS" and app.fade is None
    app = to_choices(App(start_scene="TITLE"))
    app.on_key(pygame.K_1)
    assert app.scene == "D1_NEWS" and app.fade is None


def test_only_the_real_launch_turns_transitions_on(monkeypatch, tmp_path):
    built = []
    monkeypatch.setattr(main_module, "SETTINGS_FILE", tmp_path / "settings.json")
    monkeypatch.setattr(main_module, "PROGRESS_FILE", tmp_path / "progress.json")
    monkeypatch.setattr(App, "run", lambda self: built.append(self))
    main_module.main([])
    main_module.main(["--scene", "title"])
    assert [app.transitions for app in built] == [True, False]


def test_other_scenes_do_not_fade():
    app = App(start_scene="DECISION", transitions=True)
    for _ in range(20):
        if app.options:
            break
        app.on_key(pygame.K_SPACE)
    assert app.options
    app.on_key(pygame.K_1)
    assert app.fade is None and app.scene != "DECISION"


# Between dialogue and the minigames: a short beat (main.MINIGAME_FADE), both ways.

SHORT = 0.25 + 0.1 + 0.25


def to_the_last_page_fade(app, limit=40):
    """SPACE through a dialogue scene until its last page starts a fade."""
    for _ in range(limit):
        if app.fade:
            return app
        app.on_key(pygame.K_SPACE)
    raise AssertionError("no fade")


def all_ink(app):
    app.draw()
    return {tuple(app.canvas.get_at((x, y)))[:3] for x in range(0, 480, 7) for y in (40, 180, 340)} == {app.ink()[:3]}


def test_the_elders_last_page_fades_into_the_bench():
    app = to_the_last_page_fade(App(start_scene="D1_ELDER", transitions=True))
    assert app.scene == "D1_ELDER" and app.on_last_page and app.minigame is None
    assert "enciendes la forja" in " ".join(app.ui.page_lines(app.scene, app.state, app.page))
    assert app.fade.length == pytest.approx(SHORT)
    app.update(0.24)
    assert app.scene == "D1_ELDER" and app.minigame is None  # the page still shows under the ink
    app.update(0.02)
    assert app.scene == "FORGE_1" and app.minigame is not None  # covered: the bench starts under it
    assert all_ink(app)
    app.update(0.35)
    assert app.fade is None and not all_ink(app)


def test_the_bench_waits_behind_the_fade_in():
    app = to_the_last_page_fade(App(start_scene="D1_ELDER", transitions=True))
    app.update(0.3)
    bench = app.minigame
    app.on_key(pygame.K_SPACE)  # no hold on the bench while the ink lifts
    app.update(0.2)
    assert app.minigame is bench and not bench.charging


def test_the_forge_result_stamps_then_fades_into_the_soldier():
    app = App(start_scene="FORGE_1", transitions=True)
    bench = app.minigame
    bench.finish("perfect", "BRAZO ARMADO")
    app.update(bench.STAMP_SECONDS - 0.05)
    assert app.fade is None and app.scene == "FORGE_1"  # the stamp has its full moment first
    app.update(0.06)
    assert app.fade is not None and app.fade.length == pytest.approx(SHORT)
    assert app.scene == "FORGE_1" and app.minigame is bench and bench.busy  # the stamp stays as the ink comes
    assert app.state.coal == 6  # nothing applied until the screen is dark
    app.draw()
    app.update(0.26)
    assert app.scene == "D1_SOLDIER" and app.minigame is None and app.state.coal == 3
    app.update(0.35)
    assert app.fade is None


def test_one_minigame_into_the_next_does_not_fade():
    app = App(start_scene="ATTACH_1", transitions=True)
    assert flow.next_scene(app.state, "ATTACH_1") == "ATTACH_2"  # the plausible state serves both
    app.minigame.finish("m0", "SIN SANGRADO")
    app.update(app.minigame.STAMP_SECONDS + 0.01)
    assert app.scene == "ATTACH_2" and app.fade is None and app.minigame is not None


def test_forge_2s_intro_page_fades_into_the_bench():
    """DECISION -> FORGE_2's intro page (script.MINIGAME_INTRO) at once, both dialogue; SPACE on
    that page fades into the bench, which starts under the ink."""
    app = App(start_scene="DECISION", transitions=True)
    to_choices(app)
    app.on_key(pygame.K_1)
    assert app.scene == "FORGE_2" and app.intro and app.fade is None and app.minigame is None
    to_the_last_page_fade(app)
    assert app.fade.length == pytest.approx(SHORT)
    app.update(0.24)
    assert app.minigame is None  # the page still shows under the ink
    app.update(0.02)
    assert app.scene == "FORGE_2" and app.minigame is not None and not app.intro
    assert all_ink(app)
    app.update(0.35)
    assert app.fade is None and not all_ink(app)


def test_minigame_fades_need_transitions():
    app = App(start_scene="D1_ELDER")
    for _ in range(40):
        if app.scene != "D1_ELDER":
            break
        app.on_key(pygame.K_SPACE)
    assert app.scene == "FORGE_1" and app.fade is None
    app.minigame.finish("perfect", "BRAZO ARMADO")
    app.update(app.minigame.STAMP_SECONDS + 0.01)
    assert app.scene == "D1_SOLDIER" and app.fade is None


def test_minigames_as_menus_do_not_fade():
    app = App(start_scene="D1_ELDER", transitions=True, menu_minigames=True)
    for _ in range(40):
        if app.scene != "D1_ELDER" or app.fade:
            break
        app.on_key(pygame.K_SPACE)
    assert app.scene == "FORGE_1" and app.fade is None and app.minigame is None


def test_minigames_keep_the_dialogue_hud_chips(monkeypatch):
    """The top of the screen holds across the fade: the bench draws the same chips as D1_ELDER,
    with the bench's own coal while it plays."""
    from game import hud
    drawn = []
    monkeypatch.setattr(hud, "draw", lambda canvas, font, info, p: drawn.append(info))
    app = App(start_scene="D1_ELDER")
    app.draw()
    app = App(start_scene="FORGE_1")
    app.minigame.model.coal = 4  # two hits in
    app.draw()
    elder, bench = drawn
    assert (bench.coins, bench.family, bench.voices) == (elder.coins, elder.family, elder.voices)
    assert bench.clock == flow.clock("FORGE_1") and bench.coal == 4
