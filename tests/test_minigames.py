"""The minigames' rules, without a window, and that every result is a real option of its scene."""

import itertools
import math
import random

import pygame

from game import config, script
from game.minigames.attach import WINDOW, AttachModel, needle, spare_fit
from game.minigames.ledger import LedgerModel
from game.minigames.forge import ORDER, ForgeModel
from game.minigames.mark import KINDS, MARK, MarkGame, deal, mirror_x, new_note, same
from game.state import GameState


def option_keys(scene: str) -> set[str]:
    return {o.key for o in script.SCENES[scene].options}


def play(coal: int, actions, spare: bool = False) -> ForgeModel:
    model = ForgeModel(coal, spare)
    for action in actions:
        model.act(action)
    return model


def every_play(coal: int, spare: bool):
    """Every sequence of materials until the forge finishes (all 4^coal sequences, cut short)."""
    seen = {}
    for seq in itertools.product(ORDER, repeat=coal):
        model = ForgeModel(coal, spare)
        for action in seq:
            model.act(action)
            if model.finished:
                break
        seen.setdefault(model.result_key(), model)
    return seen


def test_forge_1_results_are_exactly_the_scene_options():
    results = every_play(6, spare=False)
    assert set(results) == option_keys("FORGE_1")


def test_forge_1_option_effects_leave_the_same_coal_as_the_forge():
    for key, model in every_play(6, spare=False).items():
        s = GameState()
        next(o for o in script.SCENES["FORGE_1"].options if o.key == key).effect(s)
        assert s.coal == model.coal, key
        assert s.arm_cracked == (key == "crack")


def test_forge_1_best_play_is_three_materials():
    assert play(6, ["brass"] * 3).result_key() == "perfect"
    assert play(6, ["iron", "alu", "brass"]).result_key() == "perfect"
    assert play(6, ["iron"] * 6).result_key() == "crack"


def test_forge_2_results_match_the_scene_options_and_coal():
    for coal in (2, 3):
        for key, model in every_play(coal, spare=True).items():
            s = GameState(coal=coal, first="soldier", soldier_served=True)
            options = {o.key: o for o in script.available_options("FORGE_2", s)}
            assert key in options, (coal, key)
            options[key].effect(s)
            assert s.coal == model.coal, (coal, key)
    # From (1,1) the target is reached in exactly 2 materials or never (the moves are integers).
    assert set(every_play(2, spare=True)) == set(every_play(3, spare=True)) == {"ok", "crack"}


def test_attach_clean_and_tight_bolts():
    model = AttachModel("good")
    model.press(0.5)                          # dead center: clean
    model.press(0.5 + WINDOW["good"] / 2 + 0.01)  # just outside: too tight
    model.press(0.0)                          # far off: too tight
    assert model.finished and model.misses == 2 and model.result_key() == "m2"


def test_attach_results_are_scene_options_and_a_better_fit_is_easier():
    keys = {f"m{n}" for n in range(4)}
    assert keys == option_keys("ATTACH_1")
    assert WINDOW["good"] > WINDOW["ok"] > WINDOW["poor"]


def test_needle_sweeps_the_whole_track():
    positions = [needle(t / 100, 0) for t in range(300)]
    assert min(positions) < 0.05 and max(positions) > 0.95
    assert all(0 <= p <= 1 for p in positions)


def test_mark_results_are_scene_options():
    assert {"ok", "bad"} == option_keys("MARK")


def check_plates(plates, mark):
    kinds = [kind for kind, _ in plates]
    assert sorted(kinds) == ["base", "mirror", "missing", "rotate"]
    copies = [strokes for _, strokes in plates if same(strokes, mark)]
    assert len(copies) == 1 and dict(plates)["base"] is mark  # exactly one plate looks like the mark
    for i, (_, a) in enumerate(plates):
        for _, b in plates[i + 1:]:
            assert not same(a, b)                                # and no two plates look alike


def test_the_grid_always_holds_exactly_one_exact_copy():
    for seed in range(60):
        check_plates(deal(random.Random(seed)), MARK)


def test_the_near_misses_differ_even_from_a_symmetric_mark():
    assert same(mirror_x(MARK), MARK)  # the placeholder is mirror-symmetric: the mirror flips it vertically
    plus = [[(0.5, 0.1), (0.5, 0.9)], [(0.1, 0.5), (0.9, 0.5)]]  # same under every mirror and quarter turn
    ring = [[(0.5 + 0.4 * math.cos(k * math.pi / 6), 0.5 + 0.4 * math.sin(k * math.pi / 6))
             for k in range(13)]]                                  # one round stroke
    for mark in (plus, ring):
        for seed in range(5):
            check_plates(deal(random.Random(seed), mark), mark)


def test_the_shuffle_follows_the_seed(monkeypatch):
    monkeypatch.setattr(config, "RANDOM_SEED", 7)
    orders = {tuple(k for k, _ in MarkGame(GameState(), "MARK").plates) for _ in range(5)}
    assert len(orders) == 1
    monkeypatch.setattr(config, "RANDOM_SEED", None)
    orders = {tuple(k for k, _ in MarkGame(GameState(), "MARK").plates) for _ in range(40)}
    assert len(orders) > 1


def test_the_real_mark_is_any_of_the_four_and_exactly_one_plate_copies_it():
    reals = set()
    for seed in range(40):
        note = new_note(random.Random(seed))
        reals.add(note.real)
        assert sorted(note.order) == sorted(KINDS)
        check_plates([(k, note.designs[k]) for k in note.order], MARK)
        game = MarkGame(GameState(), "MARK", note=note)
        assert [same(strokes, note.strokes) for _, strokes in game.plates].count(True) == 1
        assert [game.key_for(i) for i in range(4)].count("ok") == 1
        assert game.plates[game.copy_index][1] is note.strokes
    assert reals == set(KINDS)  # each run, a different one of the four can be the rebel's


def test_each_plate_gives_its_key_and_the_stamp_never_tells():
    for seed in range(4):
        for i in range(4):
            for how in ("number", "arrows", "click"):
                game = MarkGame(GameState(), "MARK", random.Random(seed))
                if how == "number":  # [1-4] Elegir, [ESPACIO] Grabar
                    game.handle_key(pygame.K_1 + i)
                    assert game.selected == i and not game.busy
                    game.handle_key(pygame.K_SPACE)
                elif how == "arrows":
                    if i & 1:
                        game.handle_key(pygame.K_RIGHT)  # the first arrow selects plate 1, then moves
                    game.handle_key(pygame.K_LEFT)
                    if i & 2:
                        game.handle_key(pygame.K_DOWN)
                    assert game.selected == i
                    game.handle_key(pygame.K_RETURN)
                else:
                    game.handle_mouse("move", game.rects[i].center, False)
                    assert game.selected == i
                    game.handle_mouse("down", game.rects[i].center, True)
                assert game.picked == i, how
                assert game._stamp == ("MARCA GRABADA", False)
                game.update(game.STAMP_SECONDS + 0.1)
                assert game.result_key == ("ok" if game.plates[i][0] == game.note.real else "bad")
                game.handle_key(pygame.K_1 + (i + 1) % 4)  # the stamp holds: no second pick
                game.handle_key(pygame.K_SPACE)
                assert game.picked == i


def test_enter_does_nothing_before_a_plate_is_selected():
    game = MarkGame(GameState(), "MARK", random.Random(0))
    game.handle_key(pygame.K_RETURN)
    game.handle_key(pygame.K_SPACE)
    game.handle_mouse("down", (2, 2), True)  # outside the plates
    assert not game.busy


def test_the_spare_takes_two_bolts_and_its_fit_comes_from_the_repair():
    assert {f"m{n}" for n in range(config.SPARE_BOLTS + 1)} == option_keys("ATTACH_2")
    model = AttachModel(spare_fit("ok"), config.SPARE_BOLTS)
    model.press(0.5)
    model.press(0.0)
    assert model.finished and model.result_key() == "m1"
    assert WINDOW[spare_fit("ok")] > WINDOW[spare_fit("ok_slow")]


def test_every_ledger_choice_is_a_night_option_with_the_same_totals():
    for scene in ("NIGHT_1", "NIGHT_2"):
        extra_max = config.EXTRA_COAL_MAX if scene == "NIGHT_1" else 0
        for coins in (0, 5, 10, 20, 30):
            for coal in (0, 1, 3):
                s = GameState(coins=coins, coal=coal)
                ledger = LedgerModel(s, extra_max)
                seen = set()
                for food, heat, extra in itertools.product((True, False), (True, False), range(extra_max + 1)):
                    if not ledger.fits(food, heat, extra):
                        continue
                    ledger.food, ledger.heat, ledger.extra = food, heat, extra
                    options = {o.key: o for o in script.available_options(scene, s)}
                    assert ledger.key() in options
                    after = GameState(coins=coins, coal=coal)
                    options[ledger.key()].effect(after)
                    assert after.coins == coins - ledger.cost and after.coal == ledger.coal_after
                    assert after.unmet == ledger.unmet_after and after.coins >= 0
                    seen.add(ledger.key())
                assert seen == {o.key for o in script.available_options(scene, s)}


def test_the_ledger_never_ticks_what_the_money_cannot_pay():
    s = GameState(coins=config.FOOD_COST, coal=0)
    ledger = LedgerModel(s, config.EXTRA_COAL_MAX)
    assert ledger.food and not ledger.heat   # dinner first; heat would need coal you can't buy
    assert not ledger.toggle("heat")
    assert not ledger.toggle("extra") or ledger.extra == 0
