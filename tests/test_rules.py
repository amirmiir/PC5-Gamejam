"""Rules tests: hand-checked rows of the outcomes table in my-docs/game-flow.md."""

import pytest

from game import config, rules
from game.rules import ELDER, REBEL, SOLDIER
from game.state import GameState


def path(soldier=False, elder=False, parts=None, mark=None, infected=None, reply=None, cracked=False, unmet=0):
    return GameState(
        soldier_served=soldier,
        elder_served=elder,
        parts=parts,
        mark=mark,
        infected=infected,
        reply=reply,
        arm_cracked=cracked,
        unmet=unmet,
    )


# (name, state, voices against, day 3 morning, ending)
OUTCOMES = [
    ("both, pistol returned, mark ok",
     path(True, True, "returned", "ok"), [REBEL], "quiet", "win_marked"),
    ("both, pistol to the elder, mark ok",
     path(True, True, ELDER, "ok"), [SOLDIER], "quiet", "win_dark"),
    ("elder only, pistol to the elder, mark ok",
     path(elder=True, parts=ELDER, mark="ok"), [SOLDIER], "quiet", "win_dark"),
    ("elder only, pistol returned, mark ok",
     path(elder=True, parts="returned", mark="ok"), [SOLDIER], "quiet", "win_bitter"),
    ("soldier only, pistol returned, pays",
     path(soldier=True, parts="returned", reply="pay"), [ELDER, REBEL], "third_man", "win_bitter"),
    ("soldier only, pistol returned, tells the truth",
     path(soldier=True, parts="returned", reply="truth"), [ELDER, REBEL], "third_man", "lose_kin"),
    ("both, pistol returned, mark bad, pays",
     path(True, True, "returned", "bad", reply="pay"), [ELDER, REBEL], "third_man", "win_bitter"),
    ("both, pistol returned, mark bad, tells the truth",
     path(True, True, "returned", "bad", reply="truth"), [ELDER, REBEL], "third_man", "lose_kin"),
    ("elder only, pistol returned, mark bad",
     path(elder=True, parts="returned", mark="bad"), [ELDER, REBEL, SOLDIER], "empty", "lose_gov"),
    ("forge 1 cracked, nobody served",
     path(cracked=True), [ELDER, REBEL, SOLDIER], "interrogation", "lose_gov"),
    ("pistol hidden in the soldier's arm",
     path(soldier=True, parts=SOLDIER), [ELDER, REBEL], "found", "lose_caught"),
    ("pistol in the elder's arm, mark bad",
     path(True, True, ELDER, "bad"), [], "found", "lose_caught"),
    ("both, pistol returned, the soldier's wound gets infected",
     path(True, True, "returned", "ok", infected=SOLDIER), [SOLDIER], "quiet", "win_bitter"),
    ("both, pistol to the elder, the soldier's wound gets infected",
     path(True, True, ELDER, "ok", infected=SOLDIER), [SOLDIER], "quiet", "win_dark"),
    ("both, pistol to the elder, the elder's wound gets infected",
     path(True, True, ELDER, "ok", infected=ELDER), [ELDER, REBEL, SOLDIER], "empty", "lose_gov"),
    ("soldier only, pistol returned, his wound gets infected",
     path(soldier=True, parts="returned", infected=SOLDIER), [ELDER, REBEL, SOLDIER], "empty", "lose_gov"),
    ("both, pistol returned, mark ok, two nights without food or heat",
     path(True, True, "returned", "ok", unmet=2), [REBEL], "quiet", "lose_family"),
    ("the rebels' food rescues a starving family",
     path(True, True, ELDER, "ok", unmet=2), [SOLDIER], "quiet", "win_dark"),
    ("soldier only, skipped a meal to buy his silence",
     path(soldier=True, parts="returned", reply="pay", unmet=1), [ELDER, REBEL], "third_man", "win_bitter"),
    ("the tiger comes before the winter",
     path(soldier=True, parts="returned", reply="truth", unmet=2), [ELDER, REBEL], "third_man", "lose_kin"),
]


@pytest.mark.parametrize(
    "state, voices, morning, ending",
    [row[1:] for row in OUTCOMES],
    ids=[row[0] for row in OUTCOMES],
)
def test_outcomes_table(state, voices, morning, ending):
    assert rules.voices_against(state) == voices
    assert rules.day3_morning(state) == morning
    assert rules.ending(state) == ending


def test_infection_risk_grows_per_bad_bolt_and_is_capped():
    assert [rules.infection_risk(m) for m in range(5)] == [0, 25, 50, 75, 75]


def test_family_health():
    assert rules.family_health(path()) == config.FAMILY_HEALTH
    assert rules.family_health(path(unmet=2)) == config.FAMILY_HEALTH - 2
    crossed = path(elder=True, parts=ELDER, mark="ok", unmet=2)
    assert rules.family_health(crossed) == config.FAMILY_HEALTH - 2 + config.REBEL_RELIEF


def test_spare_needs_two_coal():
    assert rules.can_refurbish(2)
    assert not rules.can_refurbish(1)


def test_a_dead_soldier_reads_as_sabotage_not_as_collaboration():
    """The army blames you for his death; the rebel drops 'you arm their soldiers'."""
    s = path(True, True, "returned", "ok", infected=SOLDIER)
    assert SOLDIER in rules.voices_against(s)
    assert REBEL not in rules.voices_against(s)
    assert rules.rumor_side(s) == "rebel"
