"""Proves the game itself (not just the rules) can reach every scene and every ending.

explore() plays every possible combination of choices and infection rolls through flow.py.
"""

from collections import Counter

from game import explore, flow, rules, script
from game.rules import ELDER, REBEL, SOLDIER

ALL_ENDINGS = {"win_marked", "win_dark", "win_bitter", "lose_caught", "lose_family", "lose_gov", "lose_kin"}
PATHS = list(explore.explore())
RUNS = {explore.run_key(s): s for _, s, _, _ in PATHS}

# Distinct outcomes per ending, computed by a separate scratch model written
# before this code (my-docs/game-flow.md, "how the rules were checked").
INDEPENDENT_MODEL = {
    "normal": {
        "lose_caught": 56, "lose_family": 27, "lose_gov": 36, "lose_kin": 17,
        "win_bitter": 8, "win_dark": 7, "win_marked": 1,
    },
    "harsh": {
        "lose_caught": 56, "lose_family": 27, "lose_gov": 36, "lose_kin": 17,
        "win_bitter": 4, "win_dark": 7, "win_marked": 1,
    },
}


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


def test_the_third_man_is_always_the_living_soldier():
    for s in RUNS.values():
        if rules.day3_morning(s) == "third_man":
            assert set(rules.voices_against(s)) == {ELDER, REBEL}
            assert s.soldier_served and not rules.soldier_dead(s)


def test_paying_is_offered_only_with_a_coin_in_hand():
    def check(scene, s):
        if scene == "REPLY":
            keys = [o.key for o in script.available_options(scene, s)]
            assert keys == (["pay", "truth"] if rules.can_pay(s) else ["truth"])

    for _ in explore.explore(visit=check):
        pass


def test_in_harsh_mode_buying_silence_always_costs_the_family_a_meal_or_heat():
    """The Papers, Please trade-off: two coins cannot cover two dinners and a bribe."""
    for s in RUNS.values():
        if s.mode == "harsh" and s.reply == "pay":
            assert s.unmet >= 1


def test_normal_mode_is_never_harder_than_harsh():
    wins = {mode: sum(1 for s in RUNS.values() if s.mode == mode and rules.ending(s).startswith("win"))
            for mode in ("normal", "harsh")}
    assert wins["normal"] > wins["harsh"]


def test_serving_both_with_a_decent_forge_costs_a_cold_house():
    """Repairing the spare takes the coal that heats your home."""
    def check(scene, s):
        if scene == "ENDING" and s.fit == "ok" and s.spare == "ok":
            assert s.unmet >= 1

    for _ in explore.explore(visit=check):
        pass


def test_hud_never_shows_more_than_two_voices_before_day_3():
    def check(scene, s):
        if scene in {"NIGHT_2", "D3_NEWS", "THIRD", "REPLY"}:
            assert len(flow.revealed_voices(s, scene)) <= 2

    for _ in explore.explore(visit=check):
        pass
