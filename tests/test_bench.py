"""The bench (the Potion Craft-style forge): its curves, its charge, and what the solver proves.

The solver samples every tool at every progress, so these tests show that the map works from
every start a run can roll: forge 1 takes at least 3 hits and the spare at least 2 (the coal
the rules expect), and every result the bench can give is a real option of its scene.
"""

import math

import pytest

from game import script
from game.minigames import bench, bench_solver
from game.minigames.bench import (ORDER, START, START_JITTER, SPARE_JITTER, SPARE_START, TARGET,
                                  TARGET_RADIUS, TOOLS, BenchModel, charge_progress, time_for)
from game.state import GameState


def ring(center, radius, n=8):
    """The center and n points on the edge of a start region."""
    return [center] + [(center[0] + radius * math.cos(2 * math.pi * k / n),
                        center[1] + radius * math.sin(2 * math.pi * k / n)) for k in range(n)]


FORGE1_STARTS = ring(START, START_JITTER)
SPARE_STARTS = ring(SPARE_START, SPARE_JITTER)


def replay(model: BenchModel, plan) -> BenchModel:
    for tool, progress in plan:
        model.hit(tool, progress)
    return model


def finish_in(model: BenchModel, hits: int) -> BenchModel:
    """Finish with exactly `hits` more hits, using a plan from wherever the point is."""
    plan = bench_solver.plan(model.point, hits, anchor=model.start)
    assert plan, (model.point, hits)
    return replay(model, plan)


def waste(model: BenchModel, n: int) -> BenchModel:
    """Spend n hits without landing: a short rivet to the right each time."""
    for _ in range(n):
        model.hit("rivet", TOOLS["rivet"].reach[0])
    assert not model.done
    return model


# The curves and the charge.

def test_every_curve_starts_at_the_point():
    for shape in (bench.wave, bench.saw, bench.bolt, bench.line):
        assert shape(0) == 0
    model = BenchModel(6)
    for tool in ("rivet", "solder", "wire"):
        assert model.at(tool, 0) == model.point


def test_the_charge_sweeps_from_minimum_to_maximum_and_back():
    one = time_for("rivet", TOOLS["rivet"].reach[1])  # the first sweep's length
    assert bench.sweeps(one) == pytest.approx(1)
    for tool in ORDER:
        lo, hi = TOOLS[tool].reach
        assert charge_progress(tool, 0) == pytest.approx(lo)
        assert charge_progress(tool, time_for(tool, hi)) == pytest.approx(hi)
        mid = (lo + hi) / 2
        assert charge_progress(tool, time_for(tool, mid)) == pytest.approx(mid)
        back = next(t / 100 for t in range(1, 1000) if bench.sweeps(t / 100) >= 2)
        assert charge_progress(tool, back) == pytest.approx(lo, abs=0.1)  # back at the minimum


def test_the_charge_starts_slow_and_speeds_up_to_a_top_speed():
    """The first moment is a slow nudge; a long hold runs at a speed too fast to stop on time."""
    assert bench.charge_speed(0) == bench.CHARGE_START <= 0.25            # a sweep would take 4 s
    speeds = [bench.charge_speed(t / 10) for t in range(40)]
    assert all(a < b or b == bench.CHARGE_TOP for a, b in zip(speeds, speeds[1:]))  # faster and faster
    assert bench.charge_speed(10) == bench.CHARGE_TOP >= 5                # a sweep in 0.2 s or less
    assert 1.2 <= time_for("rivet", TOOLS["rivet"].reach[1]) <= 1.6      # the first sweep, under control
    assert bench.top_speed_at() < 3                                      # out of control within 3 s
    lo, hi = TOOLS["rivet"].reach
    early = charge_progress("rivet", 0.2) - lo   # the first 0.2 s barely moves (the old, steady charge: 20 %)
    assert early < 0.1 * (hi - lo)
    # At the top speed, a reaction off by 0.05 s runs a quarter of the reach or more.
    late = bench.top_speed_at() + 1
    assert bench.sweeps(late + 0.05) - bench.sweeps(late) >= 0.25 - 1e-9


def test_a_hit_costs_one_coal_and_stays_within_reach():
    model = BenchModel(6)
    model.hit("rivet", 99)  # past the maximum: clamped
    assert model.coal == 5 and model.hits == [("rivet", TOOLS["rivet"].reach[1])]
    model.hit("wire", 0)    # under the minimum: clamped
    assert model.hits[-1] == ("wire", TOOLS["wire"].reach[0])


def test_the_file_pulls_back_toward_the_start_and_needs_distance():
    model = BenchModel(6)
    model.hit("file", 1.0)  # already at the start: nothing happens, no coal spent
    assert model.coal == 6 and not model.hits
    model.hit("rivet", 3.0)
    before = math.dist(model.point, model.start)
    model.hit("file", 1.0)
    assert math.dist(model.point, model.start) == pytest.approx(before - 1.0, abs=1e-6)


def test_running_out_of_coal_cracks_the_arm():
    model = waste(BenchModel(6), 6)
    assert model.cracked and model.result_key() == "crack"


# What the solver proves about the map, from every start a run can roll.

@pytest.mark.parametrize("start", FORGE1_STARTS)
def test_forge_1_needs_three_hits_and_three_are_enough(start):
    assert bench_solver.closest(start, 2) > TARGET_RADIUS + 0.1
    model = replay(BenchModel(6, start=start), bench_solver.plan(start, 3))
    assert model.done and model.result_key() == "perfect"


@pytest.mark.parametrize("start", SPARE_STARTS)
def test_the_spare_needs_two_hits_and_two_are_enough(start):
    assert bench_solver.closest(start, 1) > TARGET_RADIUS + 0.1
    model = replay(BenchModel(2, spare=True, start=start), bench_solver.plan(start, 2))
    assert model.done and model.result_key() == "ok"


def test_random_starts_stay_in_their_region():
    import random
    rng = random.Random(1)
    for _ in range(200):
        assert math.dist(bench.random_start(False, rng), START) <= START_JITTER + 1e-9
        assert math.dist(bench.random_start(True, rng), SPARE_START) <= SPARE_JITTER + 1e-9


def test_the_blueprint_keeps_the_target_away_from_the_edges():
    assert TARGET_RADIUS < TARGET[0] < bench.SIZE - TARGET_RADIUS
    assert TARGET_RADIUS < TARGET[1] < bench.SIZE - TARGET_RADIUS


# Every result is a real option of its scene, and leaves the coal the option says.

def forge_1_results():
    return {
        "perfect": finish_in(BenchModel(6), 3),
        "decent": finish_in(waste(BenchModel(6), 1), 3),
        "sloppy": finish_in(waste(BenchModel(6), 2), 3),
        "exhausted": finish_in(waste(BenchModel(6), 3), 3),
        "crack": waste(BenchModel(6), 6),
    }


def test_forge_1_gives_every_option_with_its_coal():
    results = forge_1_results()
    options = {o.key: o for o in script.SCENES["FORGE_1"].options}
    assert set(results) == set(options)
    for key, model in results.items():
        assert model.result_key() == key
        s = GameState()
        options[key].effect(s)
        assert s.coal == model.coal and s.arm_cracked == (key == "crack"), key


def test_forge_2_gives_every_option_with_its_coal():
    results = [
        (2, finish_in(BenchModel(2, spare=True), 2)),
        (3, finish_in(BenchModel(3, spare=True), 2)),
        (3, finish_in(waste(BenchModel(3, spare=True), 1), 2)),
        (2, waste(BenchModel(2, spare=True), 2)),
        (3, waste(BenchModel(3, spare=True), 3)),
    ]
    seen = set()
    for coal, model in results:
        key = model.result_key()
        s = GameState(coal=coal, first="soldier", soldier_served=True)
        options = {o.key: o for o in script.available_options("FORGE_2", s)}
        assert key in options, (coal, key)
        options[key].effect(s)
        assert s.coal == model.coal, (coal, key)
        seen.add(key)
    assert seen == {"ok", "ok_slow", "crack"}


# The screen (Penpot "M1 · Armar el brazo", style guide §3 "Bench") and its record-card stamps.

import dataclasses

import pygame

from game import config, uikit
from game.minigames.bench import BenchGame, record, stamp_text
from game.rules import ELDER

W, H = config.VIRTUAL_W, config.VIRTUAL_H


def bench_app(scene="FORGE_1", state=None):
    from main import App, state_at
    app = App(start_scene=scene, dev=False)
    if state is not None:
        app.state = state
        app.start_minigame()
    elif scene == "FORGE_2":
        app.state = dataclasses.replace(state_at("FORGE_2"), first=ELDER)  # the soldier watches
        app.start_minigame()
    assert isinstance(app.minigame, BenchGame)
    app.draw()
    return app


def at(app, xy):
    return tuple(app.canvas.get_at(xy))[:3]


def layout_rects(game):
    return ([bench.SURFACE, bench.HEADER, bench.IRON, bench.ARM_CARD, bench.CALIBRATION, bench.GRID, bench.PLANE,
             bench.READOUT, bench.BRAZIER, bench.POT, bench.HEARTH, bench.TOOLBOX, bench.SKIP, bench.BAR,
             bench.CARD, bench.CARD_HEADER, bench.MAT, game.plane] + [r for _, r in game.buttons])


def test_the_bench_fits_the_canvas_under_the_top_band():
    game = bench_app("FORGE_2").minigame
    canvas = pygame.Rect(0, 0, W, H)
    for rect in layout_rects(game):
        assert canvas.contains(rect), rect
        assert rect.y > uikit.CLIENT_STRIP.bottom, rect   # the chips, the rules and the strip stay clear
    assert bench.RULES_LINE.y >= 40 and bench.RULES_LINE.bottom <= uikit.CLIENT_STRIP.y
    for inner, outer in ((bench.HEADER, bench.SURFACE), (bench.IRON, bench.SURFACE), (bench.ARM_CARD, bench.IRON),
                         (bench.CALIBRATION, bench.IRON), (bench.GRID, bench.CALIBRATION),
                         (bench.PLANE, bench.GRID), (bench.READOUT, bench.CALIBRATION), (bench.POT, bench.BRAZIER),
                         (bench.HEARTH, bench.BRAZIER), (bench.SKIP, bench.TOOLBOX),
                         (bench.CARD_HEADER, bench.CARD), (bench.MAT, bench.CARD)):
        assert outer.contains(inner), (inner, outer)
    rows = [r for _, r in game.buttons]
    assert all(bench.TOOLBOX.contains(r) for r in rows)
    assert not any(a.colliderect(b) for i, a in enumerate(rows + [bench.SKIP]) for b in (rows + [bench.SKIP])[i + 1:])
    assert game.plane.w == game.plane.h and game.scale == 13   # square, a whole number of px a unit
    assert bench.BAR.bottom == H and bench.BAR.y >= bench.TOOLBOX.bottom


def test_the_tool_rows_are_keyed_and_clickable_in_order():
    app = bench_app()
    game = app.minigame
    assert [t for t, _ in game.buttons] == list(ORDER)
    p = game.palette()
    for i, (tool, rect) in reversed(list(enumerate(game.buttons))):
        app.on_click(app.to_window(rect.center))
        assert game.tool == tool
    for i, (tool, rect) in enumerate(game.buttons):
        app.on_key(pygame.K_1 + i)
        app.draw()
        assert game.tool == tool
        assert at(app, (rect.x + 2, rect.bottom - 4)) == p[uikit.ACCENT]   # the chosen row is filled
        for other in (r for t, r in game.buttons if t != tool):
            assert at(app, (other.x + 2, other.bottom - 4)) != p[uikit.ACCENT]
    app.on_key(pygame.K_1)
    app.on_click(app.to_window(bench.GRID.topleft))  # the plane's frame charges too
    assert game.charging


def test_the_coal_lumps_match_the_hud_coal():
    app = bench_app()
    game = app.minigame
    p = game.palette()
    for coal in (6, 4, 1, 0):
        game.model.coal = coal
        app.draw()
        assert game.hud_coal() == coal
        lumps = sum(at(app, (bench.COAL_X + k * bench.LUMP_PITCH + 4, bench.LUMP_Y + 3)) == p[uikit.INK]
                    for k in range(8))
        assert lumps == coal


def test_the_room_is_ink_around_the_hud_chips():
    from game import hud
    app = bench_app()
    p = app.minigame.palette()
    assert at(app, (70, 28)) == at(app, (2, 2)) == at(app, (472, 52)) == at(app, (240, 88)) == p[uikit.INK]
    assert at(app, hud.COINS.topleft) == p[uikit.SHADOW]           # the chips are left as drawn


def test_forge_2_keeps_the_soldiers_line_on_the_strip():
    app = bench_app("FORGE_2")
    game = app.minigame
    p = game.palette()
    assert game.reaction() is not None
    assert at(app, (16, 60)) == p[uikit.SHADOW] and at(app, (22, 66)) == p[uikit.ACCENT]
    assert game.skip_rect is not None and bench_app().minigame.skip_rect is None


def test_every_label_fits_its_box():
    for scene in ("FORGE_1", "FORGE_2"):
        app = bench_app(scene)
        game, body, story = app.minigame, app.ui.body, app.ui.story
        piece = body.width(game.piece()) + 10
        assert bench.HEADER.x + 5 + story.width(game.title()) + 6 <= bench.HEADER.right - 5 - piece
        assert body.width(bench.RULES) <= bench.RULES_LINE.w
        for status in ("LISTO", "CARGA"):
            assert bench.CALIBRATION.x + 5 + body.width("PLACA DE CALIBRACIÓN") + 3 <= \
                bench.STATUS_RIGHT - body.width(status) - 8, status
        assert body.width("DESVÍO:") + body.width("99.99 mm") + 16 <= bench.READOUT.w
        assert bench.COAL_X + body.width("CARBÓN: 9") < bench.HEARTH.x
        assert body.width("HOGAR") + 4 <= bench.HEARTH.w
        for i, tool in enumerate(ORDER):
            text = max(body.width(f"[{i + 1}] {TOOLS[tool].label}"), body.width(bench.TOOL_NOTES[tool]))
            assert 25 + text + 3 <= bench.ROW_W - 37, tool                 # clear of the curve box
        if game.skip_rect:
            assert body.width("[5] No reparar: guardar el carbón") + 4 <= game.skip_rect.w
        # The controls bar: the keys on the left never reach the label on the right.
        x = uikit.BAR_TEXT[0] + sum(body.width(text) + (4 if key else 0) for text, key in game.bar_parts())
        assert x + 8 <= bench.BAR_RIGHT - body.width(game.bar_label())
        # The record card: its title and chip, and every stamp on the mat.
        for key in [o.key for o in script.SCENES[scene].options]:
            rec = record(key, game.model.spare, 3)
            assert bench.CARD_HEADER.x + 5 + body.width(game.card_title()) + 6 <= \
                bench.CARD_HEADER.right - 5 - body.width(rec.chip) - 8, key
            stamp = max(story.width(rec.title), body.width(rec.line) if rec.line else 0) + 18 + 4
            assert stamp <= bench.MAT.w - 8, key


def test_the_labels_come_from_the_game():
    one, two = bench_app().minigame, bench_app("FORGE_2").minigame
    assert (one.day, two.day) == (1, 2)                                    # flow.CLOCK
    assert one.bar_label().endswith("TURNO 01") and two.bar_label().endswith("TURNO 02")
    assert (one.title(), two.title()) == ("ARMAR EL BRAZO", "REPARAR EL BRAZO USADO")
    assert (one.piece(), two.piece()) == ("PIEZA: NUEVA", "PIEZA: USADA")
    assert one.card_title() == "REGISTRO #01-A" and two.card_title() == "REGISTRO #02-B"
    assert one.deviation() == f"{math.dist(one.model.point, TARGET):.2f} mm"
    assert [k for k, _ in two.hint_parts()] == ["1-4", "ESPACIO", "5", "ESC"]
    assert [k for k, _ in one.hint_parts()] == ["1-4", "ESPACIO", "ESC"]


# The stamp: the same words for the same results, on the M1 record card.

def test_the_stamp_says_what_each_result_always_said():
    for key in ("perfect", "decent", "sloppy", "exhausted"):
        rec = record(key, False, 4)
        assert (rec.title, rec.line, rec.kind, rec.chip) == ("BRAZO ARMADO", "4 de carbón", "done", "VERIFICADO")
        assert stamp_text(rec) == "BRAZO ARMADO · 4 de carbón"
    for key in ("ok", "ok_slow"):
        rec = record(key, True, 2)
        assert (rec.title, rec.line, rec.kind, rec.chip) == ("REPARADO", "2 de carbón", "done", "VERIFICADO")
    for spare in (False, True):
        rec = record("crack", spare, 6)
        assert (rec.title, rec.line, rec.kind, rec.chip) == ("SE AGRIETÓ", None, "crack", "FALLO CRÍTICO")
    rec = record("skip", True, 0)
    assert (rec.title, rec.line, rec.kind, rec.chip) == ("GUARDAS EL CARBÓN", None, "skip", "SIN REPARAR")


def play(game, plan):
    for tool, progress in plan:
        game.select(tool)
        game.press()
        game.charge_time = time_for(tool, progress)
        game.release()


@pytest.mark.parametrize("case", ["perfect", "crack", "ok", "skip"])
def test_the_record_card_shows_for_the_stamps_time_then_hands_back_the_result(case):
    app = bench_app("FORGE_2" if case in ("ok", "skip") else "FORGE_1")
    game = app.minigame
    if case == "crack":
        while not game.model.finished:
            play(game, [("rivet", TOOLS["rivet"].reach[0])])
    elif case == "skip":
        game.skip()
    else:
        play(game, bench_solver.plan(game.model.start, 3 if case == "perfect" else 2))
    assert game.busy and game.record is not None and game._pending == case
    assert game._stamp[0] == stamp_text(game.record)                       # Minigame.finish, as before
    app.draw()
    p = game.palette()
    fill = {"done": uikit.ACCENT, "crack": uikit.SHADOW, "skip": uikit.LIGHT}[game.record.kind]
    x, y = bench.STAMP_CENTER
    assert at(app, (bench.MAT.x + 4, y)) == p[uikit.SHADOW]                # the mat
    rec, body = game.record, app.ui.body
    half = (max(app.ui.story.width(rec.title), body.width(rec.line) if rec.line else 0) + 18) // 2
    assert at(app, (x - half + 3, y)) == at(app, (x + half - 4, y)) == p[fill]   # the stamp plate's padding
    assert at(app, (x - half, y)) == p[uikit.INK]                          # its ink border
    assert at(app, (bench.CARD_HEADER.x + 2, bench.CARD_HEADER.y + 2)) == p[uikit.LIGHT]
    assert at(app, (22, 66)) == p[uikit.INK]                               # the strip went with the stamp
    game.update(game.STAMP_SECONDS - 0.05)
    assert game.result_key is None
    game.update(0.1)
    assert game.result_key == case
