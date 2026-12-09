"""The game's state machine: the flow diagram in my-docs/game-flow.md, as data.

Each scene lists where it can go next, each with a guard (a test on GameState).
The first guard that passes decides. Scenes change the state (see script.py);
this file only reads it. No pygame here, so the whole flow can be tested.
"""

from typing import Callable

from game import rules
from game.rules import ELDER, REBEL, SOLDIER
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
    return rules.infection_risk(s.misses) > 0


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
    "DECISION": [("FORGE_2", lambda s: rules.can_refurbish(s.coal)), ("REFUSAL", always)],
    "FORGE_2": [("PARTS", both_served), ("REFUSAL", always)],
    "REFUSAL": [("PARTS", always)],
    "PARTS": [("PARTS_OPEN", lambda s: s.parts is None), ("ATTACH_1", always)],
    "PARTS_OPEN": [("ATTACH_1", always)],
    "ATTACH_1": [("ATTACH_2", both_served), ("MARK", elder_served), ("WOUND", has_risk), ("NIGHT_2", always)],
    "ATTACH_2": [("MARK", always)],
    "MARK": [("SEIZED", lambda s: s.mark == "bad"), ("WOUND", has_risk), ("NIGHT_2", always)],
    "SEIZED": [("WOUND", has_risk), ("NIGHT_2", always)],
    "WOUND": [("NIGHT_2", always)],
    # Night 2 and day 3
    "NIGHT_2": [("D3_NEWS", always)],
    "D3_NEWS": [
        ("FOUND", morning("found")),
        ("INTERROGATION", morning("interrogation")),
        ("QUIET", morning("quiet")),
        ("THIRD", morning("third_man")),
        ("EMPTY", always),
    ],
    "FOUND": [("NIGHT_3", always)],
    "INTERROGATION": [("NIGHT_3", always)],
    "QUIET": [("NIGHT_3", always)],
    "THIRD": [("REPLY", always)],
    "REPLY": [("TIGER_BORN", lambda s: s.reply == "truth"), ("NIGHT_3", always)],
    "TIGER_BORN": [("NIGHT_3", always)],
    "EMPTY": [("NIGHT_3", always)],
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

INTRO_SCENES = {"TITLE", "D1_NEWS", "D1_ELDER"}
_NIGHT2_PHASE = {"NIGHT_2", "D3_NEWS", "THIRD", "REPLY", "FOUND"}
_DAY3_ON = {"QUIET", "TIGER_BORN", "EMPTY", "INTERROGATION", "NIGHT_3", "ENDING"}
VOICE_SCENES = _NIGHT2_PHASE | _DAY3_ON


def revealed_voices(s: GameState, scene: str) -> list[str]:
    """The voice bubbles on screen. Night 2 shows up to two; day 3 brings the third."""
    if scene in _NIGHT2_PHASE:
        return rules.night2_voices(s)
    if scene in _DAY3_ON:
        return [ELDER, REBEL, SOLDIER] if rules.tiger(s) else rules.night2_voices(s)
    return []
