"""The rules of the tiger. No pygame here, so every ending is testable in milliseconds.

Mirrors my-docs/game-design.md (Rules) and my-docs/game-flow.md (diagram 2).
"""

from game import config
from game.state import GameState

SOLDIER, ELDER, REBEL = "soldier", "elder", "rebel"
COMPANION, PAPER = "companion", "paper"  # the soldier's companion, and the State's newspaper


# What happened to each man.

def soldier_dead(s: GameState) -> bool:
    """Died of an infection from your attach. Outsiders read it as sabotage."""
    return s.soldier_served and SOLDIER in s.infected


def elder_dead_by_infection(s: GameState) -> bool:
    return s.elder_served and ELDER in s.infected


def elder_dead_by_mark(s: GameState) -> bool:
    """A bad mark: the ally doesn't wave the arm through, so the guards scan it. The new arm is
    state steel, banned past the checkpoint (the day-1 paper): they take it and him. The worn
    spare is not state steel: with no pistol inside, there is nothing to find and he crosses.
    (With the pistol inside, either arm, that's gun_found.)"""
    return s.elder_served and s.mark == "bad" and s.parts != ELDER and s.first == ELDER


def elder_dead(s: GameState) -> bool:
    return elder_dead_by_infection(s) or elder_dead_by_mark(s)


# The rebel's pistol.

def gun_crossed(s: GameState) -> bool:
    """The pistol reached the rebels: it was in the elder's arm and the mark worked."""
    return s.parts == ELDER and s.mark == "ok"


def gun_found(s: GameState) -> bool:
    """Caught: the soldier finds it in his arm, or the guards find it after a bad mark."""
    return s.parts == SOLDIER or (s.parts == ELDER and s.mark == "bad")


def seized(s: GameState) -> bool:
    """The guards stop Khalil at the checkpoint: they took the state's steel, or found the pistol in his arm.
    (A pistol in the soldier's arm is found later, by the soldier: Khalil isn't stopped for it.)"""
    return elder_dead_by_mark(s) or (s.parts == ELDER and s.mark == "bad")


# The voices: people who tell their version. Three make the tiger.

def refused(s: GameState) -> bool:
    """Someone left without an arm, in front of everyone (the forge didn't crack: you decided)."""
    return s.first is not None and not (s.soldier_served and s.elder_served)


def companion_talks(s: GameState) -> bool:
    """The soldier's companion saw where the arm went. He talks unless you paid him."""
    return refused(s) and not s.bribed


def voices_against(s: GameState) -> list[str]:
    """Who speaks against you, in the order they are revealed.

    Night 2 shows the first two; the third arrives on day 3.
    When the soldier is a voice, the army hears it and the government knocks.
    """
    voices = []
    if not s.elder_served or elder_dead(s):
        voices.append(ELDER)
    if (not s.elder_served or elder_dead(s)
            or (s.soldier_served and not soldier_dead(s) and s.parts == "returned")):
        voices.append(REBEL)  # "prefers the powerful" / "failed us" / "arms their soldiers"
    if not s.soldier_served or soldier_dead(s) or gun_crossed(s):
        voices.append(SOLDIER)  # "denied state steel" / "kills soldiers" / "a gun crossed"
    if companion_talks(s):
        voices.append(COMPANION)  # he repeats what he saw
        if not s.soldier_served:
            voices.append(PAPER)  # two soldiers' word: the State's newspaper prints it
    return voices


def night2_voices(s: GameState) -> list[str]:
    return voices_against(s)[:2]


def day3_morning(s: GameState) -> str:
    """'found' (caught), 'interrogation' (forge 1 cracked: the state's steel is gone),
    'quiet' (fewer than 3 voices) or 'tiger' (3 or more)."""
    if gun_found(s):
        return "found"
    if s.arm_cracked:
        return "interrogation"
    return "tiger" if len(voices_against(s)) >= 3 else "quiet"


# Money, family and risk.

def coins(s: GameState) -> int:
    return s.coins


def can_bribe(s: GameState) -> bool:
    return s.coins >= config.BRIBE_COST


def family_health(s: GameState) -> int:
    """Each night without food or heat costs one; the rebels' food heals one."""
    relief = config.REBEL_RELIEF if gun_crossed(s) else 0
    return config.FAMILY_HEALTH - s.unmet + relief


def family_lost(s: GameState) -> bool:
    return family_health(s) <= 0


def infection_risk(misses: int) -> int:
    """Percent chance that a wound with this many tight bolts gets infected."""
    return min(config.INFECTION_PER_MISS * misses, config.INFECTION_MAX)


def can_refurbish(coal_left: int) -> bool:
    return coal_left >= config.SPARE_COAL_NEEDED


# How it ends.

def tiger(s: GameState) -> bool:
    """Three voices agree (or the state's steel is missing: the officer needs no rumor)."""
    if gun_found(s):
        return False  # no rumor needed: there is evidence
    return day3_morning(s) in ("tiger", "interrogation")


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
