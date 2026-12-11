"""The real app, driven headless: dev mode stays closed to players."""

import random

import pygame

from game import config, explore, flow, script
from game.minigames.mark import same
from main import App


def to_choices(app):
    """ENTER through the intro's pages (the difficulty modal has two) until its options show."""
    for _ in range(10):
        if app.options:
            return app
        app.on_key(pygame.K_RETURN)
    raise AssertionError("no options")


def test_debug_keys_do_nothing_until_dev_mode_is_on():
    app = App()
    assert not app.dev
    app.on_key(pygame.K_F1)
    app.on_key(pygame.K_F9)
    assert not app.menu_open and not app.debug


def test_ajustes_turns_dev_mode_on_and_off():
    app = App()
    assert app.scene == flow.START
    app.on_key(pygame.K_s)
    assert app.settings_open
    dev = [row[0] for row in app.option_rows()].index("dev")
    app.on_key(pygame.K_1 + dev)
    assert app.dev and app.debug
    app.on_key(pygame.K_ESCAPE)  # closes Ajustes, does not quit
    assert not app.settings_open
    app.on_key(pygame.K_F1)
    assert app.menu_open
    app.on_key(pygame.K_F1)
    app.on_key(pygame.K_s)
    app.on_key(pygame.K_1 + dev)
    assert not app.dev and not app.menu_open


def test_ajustes_only_opens_on_the_title_screen():
    app = to_choices(App())
    app.on_key(pygame.K_1)  # choose Normal
    assert app.scene != flow.START
    app.on_key(pygame.K_s)
    assert not app.settings_open


def test_dev_mode_records_the_infection_roll():
    app = App()
    app.state.first, app.state.soldier_served, app.state.misses = "soldier", True, 2
    app.enter("WOUND")
    scene, value, p_first, outcome = app.last_roll
    assert scene == "WOUND" and p_first == 0.5 and outcome in ("first", "healed")
    app.draw()


# The direct route (--scene) and the minigames inside the real app.

import pytest

from game import config
from game.minigames import bench_solver
from game.minigames.bench import ORDER, BenchGame, time_for
from main import resolve_scene


def test_aliases_and_scene_ids():
    assert resolve_scene("forja") == "FORGE_1"
    assert resolve_scene("Attach") == "ATTACH_1"
    assert resolve_scene("night_2") == "NIGHT_2"
    assert resolve_scene("tigre") == "TIGER" and resolve_scene("soborno") == "REFUSAL"
    with pytest.raises(SystemExit):
        resolve_scene("nowhere")


def test_direct_route_opens_each_minigame():
    for scene in ("FORGE_1", "FORGE_2", "ATTACH_1", "ATTACH_2", "MARK", "NIGHT_1", "NIGHT_2"):
        app = App(start_scene=scene)
        assert app.scene == scene and app.minigame is not None, scene
        app.draw()


def test_direct_route_respects_the_mode():
    app = App(start_scene="NIGHT_1", mode="harsh")
    assert app.scene == "NIGHT_1" and app.state.mode == "harsh"


def play_bench(app, plan, mouse=False):
    """Pick each tool, hold for exactly the plan's progress, release."""
    game = app.minigame
    for tool, progress in plan:
        app.on_key(pygame.K_1 + ORDER.index(tool))
        if mouse:
            app.on_click(app.to_window(game.plane.center))
        else:
            app.on_key(pygame.K_SPACE)
        assert game.charging
        game.charge_time = time_for(tool, progress)
        app.draw()  # the preview while charging
        if mouse:
            app.on_mouse_up((0, 0))
        else:
            app.on_key_up(pygame.K_SPACE)


def test_playing_the_bench_in_the_app():
    app = App(start_scene="FORGE_1")
    assert isinstance(app.minigame, BenchGame)
    play_bench(app, bench_solver.plan(app.minigame.model.start, 3))
    assert app.minigame.busy  # the stamp shows first
    app.update(2.0)
    assert app.scene == "D1_SOLDIER"
    assert app.state.coal == 3 and app.state.fit == "good" and not app.state.arm_cracked


def test_playing_the_spare_with_the_mouse():
    app = App(start_scene="FORGE_2")
    coal = app.state.coal
    play_bench(app, bench_solver.plan(app.minigame.model.start, 2), mouse=True)
    app.update(2.0)
    assert app.state.spare == "ok" and app.state.coal == coal - 2


def test_the_spare_can_be_skipped_only_before_the_first_hit():
    app = App(start_scene="FORGE_2")
    play_bench(app, [("rivet", 1.5)])
    app.on_key(pygame.K_5)
    assert not app.minigame.busy  # too late: the coal is already burning
    app = App(start_scene="FORGE_2")
    app.on_key(pygame.K_5)
    app.update(2.0)
    assert app.state.spare == "skip"


def test_the_old_grid_forge_still_works(monkeypatch):
    monkeypatch.setattr(config, "FORGE_STYLE", "grid")
    app = App(start_scene="FORGE_1")
    for _ in range(3):
        app.on_key(pygame.K_3)  # brass, brass, brass: the best path
    app.update(2.0)
    assert app.scene == "D1_SOLDIER"
    assert app.state.coal == 3 and app.state.fit == "good" and not app.state.arm_cracked


def test_playing_the_old_needle_attach_in_the_app(monkeypatch):
    monkeypatch.setattr(config, "ATTACH_STYLE", "needle")
    app = App(start_scene="ATTACH_1")
    for bolt in range(3):
        app.minigame.t = 0.25 / (0.55 + 0.2 * bolt)  # needle exactly in the middle
        app.on_key(pygame.K_SPACE)
    app.update(2.0)
    assert app.state.misses == 0
    assert app.scene != "ATTACH_1"


def test_playing_the_mark_in_the_app():
    for right in (True, False):
        app = App(start_scene="MARK")
        game = app.minigame
        i = game.copy_index if right else (game.copy_index + 1) % 4
        app.on_click(app.to_window(game.rects[i].center))
        app.update(2.0)
        assert app.state.mark == ("ok" if right else "bad")


def mark_page(app) -> bool:
    return script.MARK_CUE in " ".join(app.ui.page_lines(app.scene, app.state, app.page))


def test_the_mark_modal_shows_once_after_the_mark_page_and_input_waits():
    app = App(start_scene="D2_REBEL")
    opened = 0
    while app.scene == "D2_REBEL":
        was_open = app.mark_modal
        app.on_key(pygame.K_SPACE)
        if app.mark_modal and not was_open:
            opened += 1
            assert mark_page(app) and app.typed_out  # over the page that shows the mark, typed out
            page = app.page
            for key in (pygame.K_1, pygame.K_DOWN, pygame.K_r, pygame.K_s, pygame.K_F1, pygame.K_F2):
                app.on_key(key)                       # everything else waits
            app.on_hover(app.to_window((240, 200)))
            app.update(5.0)
            app.draw()
            assert app.mark_modal and app.page == page and app.scene == "D2_REBEL"
            assert not app.menu_open and not app.settings_open
            app.on_key(pygame.K_ESCAPE)               # the pause still opens over it
            assert app.settings_open
            app.on_key(pygame.K_ESCAPE)
            assert app.mark_modal and not app.settings_open
    assert opened == 1


def test_the_mark_modal_closes_with_space_enter_or_a_click_and_the_dialogue_goes_on():
    for close in ("space", "enter", "click"):
        app = App(start_scene="D2_REBEL")
        while not app.mark_modal:
            app.on_key(pygame.K_SPACE)
        page = app.page
        if close == "click":
            app.on_click(app.to_window((10, 10)))
        else:
            app.on_key(pygame.K_SPACE if close == "space" else pygame.K_RETURN)
        assert not app.mark_modal and app.page == page + 1 and app.mark_shown, close


def play_to_the_mark(app):
    """From D2_REBEL to MARK with the minigames as menus, always the first option."""
    for _ in range(300):
        if app.scene == "MARK":
            app.set_menu_minigames(False)
            return app
        if app.mark_modal:
            app.on_key(pygame.K_SPACE)
        elif app.options:
            app.on_key(pygame.K_1)
        else:
            app.on_key(pygame.K_SPACE)
    raise AssertionError(f"stuck at {app.scene}")


def test_the_mark_shown_in_the_modal_is_the_plate_that_passes():
    for right in (True, False):
        app = App(start_scene="D2_REBEL", menu_minigames=True)
        while not app.mark_modal:
            app.on_key(pygame.K_SPACE)
        shown = app.mark_note.strokes
        app.draw()  # the modal draws the run's mark
        play_to_the_mark(app)
        game = app.minigame
        assert game.note is app.mark_note
        assert [same(strokes, shown) for _, strokes in game.plates].count(True) == 1
        assert game.plates[game.copy_index][1] is shown
        i = game.copy_index if right else (game.copy_index + 2) % 4
        app.on_key(pygame.K_1 + i)
        app.on_key(pygame.K_SPACE)
        assert game._stamp == ("MARCA GRABADA", False)  # the same either way
        app.update(2.0)
        assert app.state.mark == ("ok" if right else "bad")


def notes(app, games):
    out = []
    for _ in range(games):
        out.append((app.mark_note.real, app.mark_note.order))
        app.show_main_menu()  # a new game
    return out


def test_the_mark_changes_per_game_and_follows_the_seed(monkeypatch):
    monkeypatch.setattr(config, "RANDOM_SEED", 5)
    first = notes(App(), 12)
    assert notes(App(), 12) == first                # a fixed seed: the same games, in order
    assert len({real for real, _ in first}) > 1     # but each new game picks again
    app = App(start_scene="MARK")
    assert app.rng.random() == random.Random(5).random()  # the infection rolls are untouched
    by_seed = set()
    for seed in range(8):
        monkeypatch.setattr(config, "RANDOM_SEED", seed)
        by_seed.add(tuple(notes(App(), 3)))
    assert len(by_seed) > 1
    monkeypatch.setattr(config, "RANDOM_SEED", None)
    assert len({tuple(notes(App(), 2)) for _ in range(6)}) > 1


def test_every_route_to_the_mark_passes_the_mark_page():
    reached = 0
    for _, _, _, visited in explore.explore():
        if "MARK" in visited:
            reached += 1
            assert "D2_REBEL" in visited
    assert reached
    app = App(start_scene="D2_REBEL")
    assert any(script.MARK_CUE in " ".join(app.ui.page_lines("D2_REBEL", app.state, page))
               for page in range(app.ui.page_count("D2_REBEL", app.state)))


def test_dev_mode_names_the_plates_only_for_dev():
    app = App(start_scene="MARK", dev=False)
    app.draw()
    assert not app.debug and not app.minigame.dev  # players never see which plate is right
    app = App(start_scene="MARK", dev=True)
    app.draw()
    assert app.minigame.dev
    assert f"placa {app.minigame.copy_index + 1}" in app.minigame.dev_info()


def test_minigames_as_menus_for_fast_testing():
    app = App(start_scene="FORGE_1", menu_minigames=True)
    while not app.options:
        app.on_key(pygame.K_SPACE)  # the pages, typed out and turned
    assert app.minigame is None and len(app.options) == 5
    app.set_menu_minigames(False)
    assert app.minigame is not None


def test_the_night_ledger_in_the_app():
    app = App(start_scene="NIGHT_1")
    coins, coal = app.state.coins, app.state.coal
    ledger = app.minigame.model
    assert ledger.food and ledger.heat  # dinner and heat ticked when the money reaches
    app.on_key(pygame.K_3)              # one coal for tomorrow
    app.on_key(pygame.K_RETURN)
    app.update(2.0)
    assert app.scene == "D2_NEWS"
    bought = 1 + (coal < config.HEAT_COAL)
    assert app.state.coins == coins - config.FOOD_COST - bought * config.COAL_PRICE
    assert app.state.coal == coal + bought - config.HEAT_COAL and app.state.unmet == 0


def test_the_old_needle_spare_attach_has_two_bolts(monkeypatch):
    monkeypatch.setattr(config, "ATTACH_STYLE", "needle")
    app = App(start_scene="ATTACH_2")
    assert app.minigame.model.total == config.SPARE_BOLTS
    for bolt in range(config.SPARE_BOLTS):
        app.minigame.t = 0.25 / (0.55 + 0.2 * bolt)  # needle exactly in the middle
        app.on_key(pygame.K_SPACE)
    app.update(2.0)
    assert app.state.misses2 == 0 and app.scene != "ATTACH_2"


def test_the_bribe_in_the_app():
    app = App(start_scene="REFUSAL")
    coins = app.state.coins
    while not app.options:
        app.on_key(pygame.K_SPACE)  # the pages, typed out and turned
    app.on_key(pygame.K_1)
    assert app.state.bribed and app.state.coins == coins - config.BRIBE_COST


# A minigame's intro (script.MINIGAME_INTRO): reached in play, FORGE_2 shows its text as a
# dialogue page first, with no options; SPACE, ENTER or a click on it starts the bench.

from game import dialogue
from game.rules import ELDER


def decide(app, key=pygame.K_1):
    """Read DECISION to its options and choose (1: the new arm to the elder, the spare to the soldier)."""
    to_choices(app)
    app.on_key(key)
    return app


def test_after_the_decision_forge_2_shows_its_text_before_the_bench():
    app = decide(App(start_scene="DECISION"))
    assert app.scene == "FORGE_2" and app.intro and app.minigame is None
    assert app.fade is None  # DECISION -> the intro: two dialogue screens, no fade
    text = script.resolve(script.SCENES["FORGE_2"].text, app.state)
    assert " ".join(app.ui.page_lines("FORGE_2", app.state, 0)) == text
    assert app.options == []  # the bench decides, not a menu
    app.on_key(pygame.K_1)  # a number key picks nothing here
    assert app.minigame is None and app.scene == "FORGE_2"
    app.draw()
    assert app.ui.option_rects == []


def test_space_enter_or_a_click_on_the_intro_page_starts_the_bench():
    for start in (lambda a: a.on_key(pygame.K_SPACE), lambda a: a.on_key(pygame.K_RETURN),
                  lambda a: a.on_click(a.to_window((240, 290)))):
        app = decide(App(start_scene="DECISION"))
        for _ in range(10):  # the first press types the page out, the next leaves it
            if app.minigame:
                break
            start(app)
        assert app.scene == "FORGE_2" and app.minigame is not None and not app.intro
        app.draw()


def test_the_intro_page_fits_the_dialogue_box():
    app = decide(App(start_scene="DECISION"))
    assert app.state.first == ELDER  # the spare is the soldier's: "el soldado", the longest name
    lines = app.ui.page_lines("FORGE_2", app.state, 0)
    assert app.ui.page_count("FORGE_2", app.state) == 1
    assert len(lines) == 3 and "el soldado" in lines[0]
    assert len(lines) <= dialogue.lines_per_page("dialogue", app.ui.story.line)
    width = dialogue.text_width("dialogue")
    assert all(app.ui.story.width(line) <= width for line in lines)


def test_minigames_outside_the_intro_list_start_at_once():
    assert {"FORGE_1", "ATTACH_1"}.isdisjoint(script.MINIGAME_INTRO)
    app = App(start_scene="D1_ELDER")
    for _ in range(40):
        if app.scene != "D1_ELDER":
            break
        app.on_key(pygame.K_SPACE)
    assert app.scene == "FORGE_1" and app.minigame is not None and not app.intro
    app = App(start_scene="PARTS")
    for _ in range(40):
        if app.scene == "ATTACH_1":
            break
        app.on_key(pygame.K_1 if app.options else pygame.K_SPACE)
    assert app.scene == "ATTACH_1" and app.minigame is not None and not app.intro


def test_the_direct_route_and_the_menus_mode_skip_the_intro():
    app = App(start_scene="FORGE_2")  # --scene forge2 and the F2 menu: straight to the bench
    assert app.minigame is not None and not app.intro
    app = decide(App(start_scene="DECISION", menu_minigames=True))
    assert app.scene == "FORGE_2" and not app.intro and app.minigame is None
    to_choices(app)  # the menu of its results, as before
    assert {o.key for o in app.options} >= {"ok", "skip"}
