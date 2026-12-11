"""The game's state machine: the flow diagram in my-docs/game-flow.md, as data.

Each scene lists where it can go next, each with a guard (a test on GameState).
The first guard that passes decides. Scenes change the state (see script.py);
this file only reads it. No pygame here, so the whole flow can be tested.
"""

from typing import Callable

from game import rules
from game.state import GameState

Guard = Callable[[GameState], bool]

START = "TITLE"
END = "ENDING"


def always(s: GameState) -> bool:
    return True


def elder_served(s: GameState) -> bool:
    return s.elder_served


def both_served(s: GameState) -> bool:
    return s.soldier_served and s.elder_served


def has_risk(s: GameState) -> bool:
    return rules.infection_risk(s.misses) > 0 or rules.infection_risk(s.misses2) > 0


def morning(kind: str) -> Guard:
    return lambda s: rules.day3_morning(s) == kind


FLOW: dict[str, list[tuple[str, Guard]]] = {
    # Day 1
    "TITLE": [("D1_NEWS", always)],
    "D1_NEWS": [("D1_ELDER", always)],
    "D1_ELDER": [("FORGE_1", always)],
    "FORGE_1": [("D1_SOLDIER", always)],  # evening: the soldier arrives once the arm is made
    "D1_SOLDIER": [("NIGHT_1", always)],
    "NIGHT_1": [("D2_NEWS", always)],
    # Day 2
    "D2_NEWS": [("D2_REBEL", always)],
    "D2_REBEL": [("BOTH_REFUSED", lambda s: s.arm_cracked), ("DECISION", always)],
    "BOTH_REFUSED": [("NIGHT_2", always)],
    # Khalil, the soldier and his companion are all there: everyone sees where the arm goes.
    "DECISION": [("FORGE_2", lambda s: rules.can_refurbish(s.coal)), ("REFUSAL", always)],
    "FORGE_2": [("PARTS", both_served), ("REFUSAL", always)],
    "REFUSAL": [("PARTS", always)],  # someone leaves without an arm: pay the companion or not
    "PARTS": [("PARTS_OPEN", lambda s: s.parts is None), ("ATTACH_1", always)],
    "PARTS_OPEN": [("ATTACH_1", always)],
    "ATTACH_1": [("ATTACH_2", both_served), ("MARK", elder_served), ("WOUND", has_risk), ("NIGHT_2", always)],
    "ATTACH_2": [("MARK", always)],  # the spare, 2 bolts; the elder always has an arm here
    # A bad mark gets the arm scanned: the state's steel or the pistol stops him; the bare spare crosses.
    "MARK": [("SEIZED", rules.seized), ("WOUND", has_risk), ("NIGHT_2", always)],
    "SEIZED": [("WOUND", has_risk), ("NIGHT_2", always)],
    "WOUND": [("NIGHT_2", always)],
    # Night 2 and day 3
    "NIGHT_2": [("D3_NEWS", always)],
    "D3_NEWS": [
        ("FOUND", morning("found")),
        ("INTERROGATION", morning("interrogation")),
        ("QUIET", morning("quiet")),
        ("TIGER", always),
    ],
    "FOUND": [("NIGHT_3", always)],
    "INTERROGATION": [("NIGHT_3", always)],
    "QUIET": [("NIGHT_3", always)],
    "TIGER": [("NIGHT_3", always)],
    # Night 3
    "NIGHT_3": [("ENDING", always)],
    "ENDING": [],
}


def next_scene(s: GameState, current: str) -> str | None:
    for target, guard in FLOW[current]:
        if guard(s):
            return target
    if current != END:
        raise RuntimeError(f"Dead end: no transition out of {current}")
    return None


# What the screen shows, by scene.

NO_HUD_SCENES = {"TITLE"}  # from day 1 on: coins, coal, family, the clock and the (empty) voices
_NIGHT2_PHASE = {"NIGHT_2", "D3_NEWS", "FOUND"}
_DAY3_ON = {"QUIET", "TIGER", "INTERROGATION", "NIGHT_3", "ENDING"}
RUMOR_SCENES = _NIGHT2_PHASE | _DAY3_ON  # the rumor line appears with the first notes, on night 2

# The clock: like Papers, Please, but it moves scene by scene, not in real time.
CLOCK: dict[str, tuple[int, str]] = {
    "D1_NEWS": (1, "07:00"), "D1_ELDER": (1, "09:00"), "FORGE_1": (1, "13:00"),
    "D1_SOLDIER": (1, "19:00"), "NIGHT_1": (1, "23:00"),
    "D2_NEWS": (2, "07:00"), "D2_REBEL": (2, "08:00"), "BOTH_REFUSED": (2, "10:00"),
    "DECISION": (2, "10:00"), "FORGE_2": (2, "11:00"), "REFUSAL": (2, "12:00"),
    "PARTS": (2, "13:00"), "PARTS_OPEN": (2, "13:30"), "ATTACH_1": (2, "15:00"),
    "ATTACH_2": (2, "16:00"), "MARK": (2, "17:00"), "SEIZED": (2, "18:30"),
    "WOUND": (2, "22:00"), "NIGHT_2": (2, "23:00"),
    "D3_NEWS": (3, "07:00"), "FOUND": (3, "09:00"), "INTERROGATION": (3, "09:00"),
    "QUIET": (3, "09:00"), "TIGER": (3, "12:00"), "NIGHT_3": (3, "23:00"),
}


def clock(scene: str) -> str:
    day_time = CLOCK.get(scene)
    return f"Día {day_time[0]} · {day_time[1]}" if day_time else ""


def revealed_voices(s: GameState, scene: str) -> list[str]:
    """The voice bubbles on screen, in order. Night 2 shows up to two; day 3 brings the third."""
    if scene in _NIGHT2_PHASE:
        return rules.night2_voices(s)
    if scene in _DAY3_ON:
        return rules.voices_against(s)[:3] if rules.tiger(s) else rules.night2_voices(s)
    return []
