"""Rules tests: hand-checked rows of the outcomes table in my-docs/game-flow.md."""

import pytest

from game import config, rules
from game.rules import COMPANION, ELDER, PAPER, REBEL, SOLDIER
from game.state import GameState


def path(soldier=False, elder=False, parts=None, mark=None, infected=(), bribed=False, cracked=False,
         unmet=0, first=None):
    if first is None and not cracked:
        first = ELDER if elder else SOLDIER if soldier else None
    return GameState(
        soldier_served=soldier,
        elder_served=elder,
        first=first,
        parts=parts,
        mark=mark,
        infected=infected,
        bribed=bribed,
        arm_cracked=cracked,
        unmet=unmet,
    )


# (name, state, voices against, day 3 morning, ending)
OUTCOMES = [
    ("both, pistol returned, mark ok",
     path(True, True, "returned", "ok"), [REBEL], "quiet", "win_marked"),
    ("both, pistol to the elder, mark ok",
     path(True, True, ELDER, "ok"), [SOLDIER], "quiet", "win_dark"),
    ("elder only, pistol to the elder, mark ok, companion paid",
     path(elder=True, parts=ELDER, mark="ok", bribed=True), [SOLDIER], "quiet", "win_dark"),
    ("elder only, pistol to the elder, mark ok, companion not paid",
     path(elder=True, parts=ELDER, mark="ok"), [SOLDIER, COMPANION, PAPER], "tiger", "lose_gov"),
    ("elder only, pistol returned, companion paid",
     path(elder=True, parts="returned", mark="ok", bribed=True), [SOLDIER], "quiet", "win_bitter"),
    ("elder only, pistol returned, companion not paid",
     path(elder=True, parts="returned", mark="ok"), [SOLDIER, COMPANION, PAPER], "tiger", "lose_gov"),
    ("soldier only, pistol returned, companion paid",
     path(soldier=True, parts="returned", bribed=True), [ELDER, REBEL], "quiet", "win_bitter"),
    ("soldier only, pistol returned, companion not paid",
     path(soldier=True, parts="returned"), [ELDER, REBEL, COMPANION], "tiger", "lose_kin"),
    ("both, pistol returned, mark bad: two voices, nobody refused",
     path(True, True, "returned", "bad"), [ELDER, REBEL], "quiet", "win_bitter"),
    ("elder only, pistol returned, mark bad, companion paid",
     path(elder=True, parts="returned", mark="bad", bribed=True), [ELDER, REBEL, SOLDIER], "tiger", "lose_gov"),
    ("forge 1 cracked, nobody served, no companion to pay",
     path(cracked=True), [ELDER, REBEL, SOLDIER], "interrogation", "lose_gov"),
    ("pistol hidden in the soldier's arm",
     path(soldier=True, parts=SOLDIER, bribed=True), [ELDER, REBEL], "found", "lose_caught"),
    ("pistol in the elder's arm, mark bad",
     path(True, True, ELDER, "bad"), [], "found", "lose_caught"),
    # A bad mark on the spare (not state steel): the guards scan it.
    ("both, Khalil on the spare, mark bad, pistol returned: nothing to find, he crosses",
     path(True, True, "returned", "bad", first=SOLDIER), [REBEL], "quiet", "win_marked"),
    ("both, Khalil on the spare, mark bad, pistol in his arm: found",
     path(True, True, ELDER, "bad", first=SOLDIER), [], "found", "lose_caught"),
    ("both, Khalil on the spare, mark bad, pistol in the soldier's arm: the soldier finds it",
     path(True, True, SOLDIER, "bad", first=SOLDIER), [], "found", "lose_caught"),
    ("both, pistol returned, the soldier's wound gets infected",
     path(True, True, "returned", "ok", infected=(SOLDIER,)), [SOLDIER], "quiet", "win_bitter"),
    ("both, pistol to the elder, the soldier's wound gets infected",
     path(True, True, ELDER, "ok", infected=(SOLDIER,)), [SOLDIER], "quiet", "win_dark"),
    ("both, pistol to the elder, the elder's wound gets infected",
     path(True, True, ELDER, "ok", infected=(ELDER,)), [ELDER, REBEL, SOLDIER], "tiger", "lose_gov"),
    ("both, the spare's wound (Khalil) gets infected: two voices",
     path(True, True, "returned", "ok", infected=(ELDER,), first=SOLDIER), [ELDER, REBEL], "quiet", "win_bitter"),
    ("both, both wounds get infected",
     path(True, True, "returned", "ok", infected=(SOLDIER, ELDER)), [ELDER, REBEL, SOLDIER], "tiger", "lose_gov"),
    ("soldier only, companion paid, his wound gets infected",
     path(soldier=True, parts="returned", infected=(SOLDIER,), bribed=True),
     [ELDER, REBEL, SOLDIER], "tiger", "lose_gov"),
    ("both, pistol returned, mark ok, two nights without food or heat",
     path(True, True, "returned", "ok", unmet=2), [REBEL], "quiet", "lose_family"),
    ("the rebels' food rescues a starving family",
     path(True, True, ELDER, "ok", unmet=2), [SOLDIER], "quiet", "win_dark"),
    ("soldier only, skipped a meal to pay the companion",
     path(soldier=True, parts="returned", bribed=True, unmet=1), [ELDER, REBEL], "quiet", "win_bitter"),
    ("the tiger comes before the winter",
     path(soldier=True, parts="returned", unmet=2), [ELDER, REBEL, COMPANION], "tiger", "lose_kin"),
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
    s = path(True, True, "returned", "ok", infected=(SOLDIER,))
    assert SOLDIER in rules.voices_against(s)
    assert REBEL not in rules.voices_against(s)
    assert rules.rumor_side(s) == "rebel"


def test_the_companion_only_talks_about_a_decision_he_saw():
    assert not rules.refused(GameState())              # before day 2, nobody was refused
    assert not rules.refused(path(cracked=True))       # a cracked forge: there was no decision
    assert not rules.refused(path(True, True, "returned", "ok"))  # both got an arm
    assert rules.companion_talks(path(soldier=True))
    assert not rules.companion_talks(path(soldier=True, bribed=True))


def test_paying_the_companion_needs_the_coins():
    assert rules.can_bribe(GameState(coins=config.BRIBE_COST))
    assert not rules.can_bribe(GameState(coins=config.BRIBE_COST - 1))


# The mark at the checkpoint: the ally waves a marked arm through; without the mark the guards scan it.
MARK_CASES = [
    # (name, state, Khalil dies at the checkpoint, the guards stop him, the pistol is found)
    ("good mark, new arm, pistol inside: waved through", path(True, True, ELDER, "ok"), False, False, False),
    ("good mark, spare, no pistol", path(True, True, "returned", "ok", first=SOLDIER), False, False, False),
    ("bad mark, spare, no pistol: nothing to find", path(True, True, "returned", "bad", first=SOLDIER),
     False, False, False),
    ("bad mark, new arm, no pistol: state steel", path(True, True, "returned", "bad"), True, True, False),
    ("bad mark, new arm alone, no pistol: state steel", path(elder=True, parts="returned", mark="bad"),
     True, True, False),
    ("bad mark, new arm, pistol inside", path(True, True, ELDER, "bad"), False, True, True),
    ("bad mark, spare, pistol inside", path(True, True, ELDER, "bad", first=SOLDIER), False, True, True),
    ("bad mark, spare, pistol in the soldier's arm: Khalil crosses",
     path(True, True, SOLDIER, "bad", first=SOLDIER), False, False, True),
    ("bad mark, new arm, pistol in the soldier's arm: the steel stops Khalil",
     path(True, True, SOLDIER, "bad"), True, True, True),
]


@pytest.mark.parametrize("state, dies, stopped, found", [row[1:] for row in MARK_CASES],
                         ids=[row[0] for row in MARK_CASES])
def test_what_the_mark_does_at_the_checkpoint(state, dies, stopped, found):
    assert rules.elder_dead_by_mark(state) == dies
    assert rules.seized(state) == stopped
    assert rules.gun_found(state) == found
