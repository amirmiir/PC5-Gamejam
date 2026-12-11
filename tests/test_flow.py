"""Proves the game itself (not just the rules) can reach every scene and every ending.

explore() plays every possible combination of choices and infection rolls through flow.py.
"""

from collections import Counter

import pytest

from game import config, explore, flow, rules, script
from game.rules import ELDER, REBEL, SOLDIER
from game.state import GameState

ALL_ENDINGS = {"win_marked", "win_dark", "win_bitter", "lose_caught", "lose_family", "lose_gov", "lose_kin"}
PATHS = list(explore.explore())
RUNS = {explore.run_key(s): s for _, s, _, _ in PATHS}

# Distinct outcomes per ending, computed by a separate scratch model written
# before this code (my-docs/game-flow.md, "how the rules were checked").
# 2026-12-11, the mark rule (a bad mark on the spare with no pistol crosses): only runs with
# Khalil on the spare, a bad mark and no pistol in his arm moved. Normal: 2 win_bitter -> win_marked,
# 2 lose_gov -> win_bitter, 3 lose_gov -> lose_family. Harsh: 1, 1 and 3 of the same.
INDEPENDENT_MODEL = {
    "normal": {
        "lose_caught": 100, "lose_family": 30, "lose_gov": 84, "lose_kin": 5,
        "win_bitter": 12, "win_dark": 9, "win_marked": 4,
    },
    "harsh": {
        "lose_caught": 88, "lose_family": 30, "lose_gov": 79, "lose_kin": 5,
        "win_bitter": 8, "win_dark": 7, "win_marked": 2,
    },
}


def forge_result(choices) -> str:
    return next(key for scene, key in choices if scene == "FORGE_1")


# Every ending reached after each forge 1 result, by mode.
AFTER_FORGE: dict[tuple[str, str], set[str]] = {}
for _choices, _s, _, _ in PATHS:
    AFTER_FORGE.setdefault((_s.mode, forge_result(_choices)), set()).add(rules.ending(_s))


def test_every_scene_has_text_and_every_transition_exists():
    assert set(flow.FLOW) == set(script.SCENES)
    for scene, edges in flow.FLOW.items():
        for target, _ in edges:
            assert target in flow.FLOW, f"{scene} -> {target} goes nowhere"


def test_every_scene_is_reachable():
    visited = set().union(*(v for *_, v in PATHS))
    assert visited == set(flow.FLOW)


def test_every_path_reaches_the_ending():
    for choices, _, last, _ in PATHS:
        assert last == flow.END, choices


def test_every_ending_is_reachable_by_playing():
    assert {rules.ending(s) for s in RUNS.values()} == ALL_ENDINGS


def test_endings_match_the_independent_model_in_each_mode():
    for mode, expected in INDEPENDENT_MODEL.items():
        assert Counter(rules.ending(s) for s in RUNS.values() if s.mode == mode) == expected, mode


def test_replay_reproduces_each_distinct_run():
    for choices, expected in explore.distinct_runs():
        scene, s = explore.replay(choices)
        assert scene == flow.END
        assert explore.run_key(s) == explore.run_key(expected)


def test_every_run_has_a_voice_unless_the_pistol_was_found():
    """No costless win: the tiger always shows up."""
    for s in RUNS.values():
        assert rules.voices_against(s) or rules.gun_found(s)


def test_two_voices_are_always_khalil_and_the_rebel():
    for s in RUNS.values():
        if len(rules.voices_against(s)) == 2:
            assert rules.voices_against(s) == [ELDER, REBEL]


def test_the_bribe_is_offered_after_every_refusal_if_the_coins_reach():
    def check(scene, s):
        if scene == "REFUSAL":
            assert rules.refused(s)
            keys = [o.key for o in script.available_options(scene, s)]
            assert keys == (["bribe", "no"] if rules.can_bribe(s) else ["no"])

    for _ in explore.explore(visit=check):
        pass


def test_a_refusal_you_dont_pay_for_brings_the_tiger():
    """The rule the player learns: whoever you refuse, the companion saw it."""
    for s in RUNS.values():
        if rules.refused(s) and not s.bribed and not rules.gun_found(s):
            assert rules.tiger(s), explore.run_label(s)


def test_no_run_is_lost_from_day_1():
    """After any forge 1 that didn't crack, some win is still possible, in both modes."""
    for mode in config.MODES:
        for forge in ("perfect", "decent", "sloppy", "exhausted"):
            assert any(e.startswith("win") for e in AFTER_FORGE[(mode, forge)]), (mode, forge)


def test_after_an_average_forge_only_normal_can_still_serve_both():
    assert "win_marked" in AFTER_FORGE[("normal", "decent")]
    assert "win_marked" not in AFTER_FORGE[("harsh", "decent")]


def test_normal_mode_is_never_harder_than_harsh():
    wins = {mode: sum(1 for s in RUNS.values() if s.mode == mode and rules.ending(s).startswith("win"))
            for mode in ("normal", "harsh")}
    assert wins["normal"] > wins["harsh"]


def test_serving_both_with_a_decent_forge_costs_a_dinner_or_a_cold_night():
    """Repairing the spare takes the coal (or the money) that keeps your family well."""
    def check(scene, s):
        if scene == "ENDING" and s.fit == "ok" and s.spare == "ok":
            assert s.unmet >= 1

    for _ in explore.explore(visit=check):
        pass


def test_hud_never_shows_more_than_two_voices_before_day_3():
    def check(scene, s):
        if scene in {"NIGHT_2", "D3_NEWS"}:
            assert len(flow.revealed_voices(s, scene)) <= 2

    for _ in explore.explore(visit=check):
        pass


def test_every_in_game_scene_has_a_clock():
    untimed = {flow.START, flow.END}
    assert {scene for scene in flow.FLOW if scene not in untimed} == set(flow.CLOCK)


def test_the_clock_never_goes_backwards():
    """Checked on every edge of the flow, so it holds on every path."""
    for scene, edges in flow.FLOW.items():
        for target, _ in edges:
            if scene in flow.CLOCK and target in flow.CLOCK:
                assert flow.CLOCK[target] >= flow.CLOCK[scene], f"{scene} -> {target}"


def test_the_rumor_line_only_repeats_voices_already_on_screen():
    """Night 2 shows two voices; the third (still hidden) must not leak into the HUD line."""
    def check(scene, s):
        if scene in flow.RUMOR_SCENES:
            shown = flow.revealed_voices(s, scene)
            if len(shown) == 2 and rules.SOLDIER not in shown:
                assert script.rumor_sentence(s, shown) == script.TWO_VOICES["army"], scene

    for _ in explore.explore(visit=check):
        pass


def test_after_a_cracked_forge_night_1_offers_no_repair():
    def check(scene, s):
        if scene == "NIGHT_1" and s.arm_cracked:
            assert "brazo usado" not in script.resolve(script.SCENES[scene].text, s)
            assert all(o.key.endswith("c0") for o in script.available_options(scene, s))

    for _ in explore.explore(visit=check):
        pass


def test_the_rebels_money_shows_on_the_quiet_morning_after_the_pistol_crosses():
    def check(scene, s):
        if scene == "QUIET":
            assert s.rebels_came == rules.gun_crossed(s)

    for _ in explore.explore(visit=check):
        pass


def test_khalil_is_executed_only_after_a_bad_mark_on_the_new_arm_without_the_pistol():
    for s in RUNS.values():
        if script.executed(s):
            assert s.mark == "bad" and s.parts != rules.ELDER and rules.ELDER not in s.infected
            assert s.first == rules.ELDER  # the state's steel; the worn spare crosses
            assert "Ejecutado" in script.d3_headline(s)


def _at_the_mark(first, parts, mark):
    """The state as the mark scene ends: both served, no bled bolts."""
    return GameState(first=first, soldier_served=True, elder_served=True, parts=parts, mark=mark)


@pytest.mark.parametrize("first, parts, mark, seized", [
    (ELDER, ELDER, "ok", False),          # a good mark: the ally waves the arm through
    (SOLDIER, "returned", "ok", False),
    (SOLDIER, "returned", "bad", False),  # the spare, no pistol: scanned, nothing to find
    (ELDER, "returned", "bad", True),     # the new arm: state steel, banned past the checkpoint
    (ELDER, ELDER, "bad", True),          # the pistol in his arm, either arm
    (SOLDIER, ELDER, "bad", True),
    (SOLDIER, SOLDIER, "bad", False),     # the pistol is in the soldier's arm: Khalil crosses
], ids=["good-new", "good-spare", "bad-spare", "bad-new", "bad-new-pistol", "bad-spare-pistol",
        "bad-spare-soldier-pistol"])
def test_the_mark_scene_leads_to_seized_only_when_the_guards_stop_khalil(first, parts, mark, seized):
    s = _at_the_mark(first, parts, mark)
    assert (flow.next_scene(s, "MARK") == "SEIZED") == seized


def test_every_path_through_seized_is_a_stopped_khalil_and_no_other():
    for _, s, _, visited in PATHS:
        if "MARK" in visited:
            assert ("SEIZED" in visited) == rules.seized(s), explore.run_label(s)


def test_a_bad_mark_on_the_spare_without_the_pistol_lets_khalil_through():
    crossed = [s for s in RUNS.values()
               if s.first == SOLDIER and s.mark == "bad" and s.parts != ELDER]
    assert crossed
    for s in crossed:
        assert not rules.elder_dead_by_mark(s) and not script.executed(s)
        assert "manipulado" not in script.d3_headline(s)


def test_when_the_pistol_is_found_in_khalils_arm_the_paper_reports_his_familys_execution():
    for s in RUNS.values():
        if rules.gun_found(s):
            in_khalils_arm = s.parts == rules.ELDER
            assert ("sus cómplices" in script.d3_headline(s)) == in_khalils_arm
            assert ("Como la de" in script.ending_text(s)) == in_khalils_arm
