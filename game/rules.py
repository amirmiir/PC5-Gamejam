"""The rules of the tiger. No pygame here, so every ending is testable in milliseconds.

Mirrors my-docs/game-design.md (Rules) and my-docs/game-flow.md (diagram 2).
"""

from game import config
from game.state import GameState

SOLDIER, ELDER, REBEL = "soldier", "elder", "rebel"


# What happened to each man.

def soldier_dead(s: GameState) -> bool:
    """Died of an infection from your attach. Outsiders read it as sabotage."""
    return s.soldier_served and s.infected == SOLDIER


def elder_dead_by_infection(s: GameState) -> bool:
    return s.elder_served and s.infected == ELDER


def elder_dead_by_mark(s: GameState) -> bool:
    """A bad mark: the guards take the state's steel off him, and he can't work."""
    return s.elder_served and s.mark == "bad" and s.parts != ELDER


def elder_dead(s: GameState) -> bool:
    return elder_dead_by_infection(s) or elder_dead_by_mark(s)


# The rebel's pistol.

def gun_crossed(s: GameState) -> bool:
    """The pistol reached the rebels: it was in the elder's arm and the mark worked."""
    return s.parts == ELDER and s.mark == "ok"


def gun_found(s: GameState) -> bool:
    """Caught: the soldier finds it in his arm, or the guards find it after a bad mark."""
    return s.parts == SOLDIER or (s.parts == ELDER and s.mark == "bad")


# The three voices.

def voices_against(s: GameState) -> list[str]:
    """Who speaks against you, in the order they are revealed.

    Night 2 shows the first two; the third always arrives on day 3.
    The soldier goes last: when he is a voice, the army hears and the government knocks.
    """
    voices = []
    if not s.elder_served or elder_dead(s):
        voices.append(ELDER)
    if (not s.elder_served or elder_dead(s)
            or (s.soldier_served and not soldier_dead(s) and s.parts == "returned")):
        voices.append(REBEL)  # "prefers the powerful" / "failed us" / "arms their soldiers"
    if not s.soldier_served or soldier_dead(s) or gun_crossed(s):
        voices.append(SOLDIER)  # "denied state steel" / "kills soldiers" / "a gun crossed"
    return voices


def night2_voices(s: GameState) -> list[str]:
    return voices_against(s)[:2]


def day3_morning(s: GameState) -> str:
    """'found' (caught), 'interrogation' (forge 1 cracked: the state's steel is gone),
    'quiet' (0-1 voices), 'third_man' (2: a guard on duty repeats it), 'empty' (3)."""
    if gun_found(s):
        return "found"
    if s.arm_cracked:
        return "interrogation"
    n = len(voices_against(s))
    if n <= 1:
        return "quiet"
    if n == 2:
        return "third_man"
    return "empty"


# Money, family and risk.

def coins(s: GameState) -> int:
    return s.coins


def can_pay(s: GameState) -> bool:
    return s.coins >= config.SILENCE_COST


def family_health(s: GameState) -> int:
    """Each night without food or heat costs one; the rebels' food heals one."""
    relief = config.REBEL_RELIEF if gun_crossed(s) else 0
    return config.FAMILY_HEALTH - s.unmet + relief


def family_lost(s: GameState) -> bool:
    return family_health(s) <= 0


def infection_risk(misses: int) -> int:
    """Percent chance that the first man's wound gets infected."""
    return min(config.INFECTION_PER_MISS * misses, config.INFECTION_MAX)


def can_refurbish(coal_left: int) -> bool:
    return coal_left >= config.SPARE_COAL_NEEDED


# How it ends.

def tiger(s: GameState) -> bool:
    """Three voices agree: all three were against you, or two were and the third repeated it."""
    if gun_found(s):
        return False  # no rumor needed: there is evidence
    morning = day3_morning(s)
    return morning in ("empty", "interrogation") or (morning == "third_man" and s.reply != "pay")


def knocker(s: GameState) -> str:
    if gun_found(s):
        return "army"
    return "government" if SOLDIER in voices_against(s) else "kin"


def rumor_side(s: GameState) -> str:
    """What the rumor calls you: 'rebel' if the army is talking, otherwise 'army'."""
    return "rebel" if SOLDIER in voices_against(s) else "army"


def ending(s: GameState) -> str:
    if gun_found(s):
        return "lose_caught"
    if tiger(s):
        return "lose_gov" if knocker(s) == "government" else "lose_kin"
    if family_lost(s):
        return "lose_family"
    if gun_crossed(s):
        return "win_dark"
    if s.soldier_served and s.elder_served and not (soldier_dead(s) or elder_dead(s)):
        return "win_marked"
    return "win_bitter"
