"""Walks every possible choice, and every possible roll, through the flow.

Used by the flow tests (to prove every scene and ending is reachable by playing)
and by the debug menu (to jump to any run). No pygame here.
"""

import copy
from typing import Callable, Iterator

from game import flow, rules, script
from game.state import GameState

MAX_STEPS = 200

Choices = tuple[tuple[str, str], ...]  # (scene, option or chance key) for every branch taken


def explore(visit: Callable[[str, GameState], None] | None = None,
            full: bool = False) -> Iterator[tuple[Choices, GameState, str, frozenset]]:
    """Yield (choices, final state, last scene, scenes visited) for every path through the game.

    `visit(scene, state)` is called at every scene, after its roll and before its choice.
    Options marked `representative=False` (same outcomes, different odds) are skipped
    unless `full` is set.
    """
    def walk(scene: str, s: GameState, choices: Choices, visited: frozenset, steps: int):
        if steps > MAX_STEPS:
            raise RuntimeError(f"Possible loop near {scene}")
        if script.SCENES[scene].arrive:
            s = copy.copy(s)
            script.SCENES[scene].arrive(s)
        chance = script.SCENES[scene].chance
        if not chance:
            yield from settle(scene, s, choices, visited, steps)
            return
        for outcome in chance:
            if outcome.probability(s) <= 0:
                continue
            rolled = copy.copy(s)
            outcome.effect(rolled)
            yield from settle(scene, rolled, choices + ((scene, outcome.key),), visited, steps)

    def settle(scene: str, s: GameState, choices: Choices, visited: frozenset, steps: int):
        if visit is not None:
            visit(scene, s)
        visited = visited | {scene}
        options = [o for o in script.available_options(scene, s) if full or o.representative] or [None]
        for option in options:
            branch = copy.copy(s)
            made = choices
            if option is not None:
                option.effect(branch)
                made = choices + ((scene, option.key),)
            nxt = flow.next_scene(branch, scene)
            if nxt is None:
                yield made, branch, scene, visited
            else:
                yield from walk(nxt, branch, made, visited, steps + 1)

    yield from walk(flow.START, GameState(), (), frozenset(), 0)


def run_key(s: GameState) -> tuple:
    """What makes two runs different, as far as the rules are concerned."""
    return (s.mode, s.soldier_served, s.elder_served, s.parts, s.mark, tuple(sorted(s.infected)),
            s.bribed, s.unmet)


def distinct_runs() -> list[tuple[Choices, GameState]]:
    """One set of choices per distinct outcome, in a stable order."""
    runs: dict[tuple, tuple[Choices, GameState]] = {}
    for choices, s, _, _ in explore():
        runs.setdefault(run_key(s), (choices, s))
    return list(runs.values())


def replay(choices: Choices, stop_at: str | None = None) -> tuple[str, GameState]:
    """Play the given choices and rolls from the start. Stop at `stop_at` (before it runs) or at the end."""
    picks = {}
    for scene, key in choices:
        picks.setdefault(scene, []).append(key)
    s, scene = GameState(), flow.START
    while True:
        if scene == stop_at:
            return scene, s
        spec = script.SCENES[scene]
        queue = picks.get(scene, [])
        if spec.arrive:
            spec.arrive(s)
        if spec.chance:
            key = queue.pop(0)
            next(o for o in spec.chance if o.key == key).effect(s)
        if spec.options:
            key = queue.pop(0)
            next(o for o in spec.options if o.key == key).effect(s)
        nxt = flow.next_scene(s, scene)
        if nxt is None:
            return scene, s
        scene = nxt


WHO = {
    (False, False): "nadie (se agrietó)",
    (True, False): "solo soldado",
    (False, True): "solo anciano",
    (True, True): "los dos",
}


def run_label(s: GameState) -> str:
    parts = [("[duro] " if s.mode == "harsh" else "") + WHO[(s.soldier_served, s.elder_served)]]
    if s.parts:
        parts.append({"elder": "pistola→anciano", "soldier": "pistola→soldado", "returned": "devuelta"}[s.parts])
    if s.mark:
        parts.append(f"marca {s.mark}")
    if s.infected:
        parts.append("infección " + "+".join({"elder": "anciano", "soldier": "soldado"}[w] for w in s.infected))
    if rules.refused(s):
        parts.append("soborno" if s.bribed else "sin soborno")
    if s.unmet:
        parts.append(f"{s.unmet} noche(s) sin comida o calor")
    return ", ".join(parts) + "  ->  " + rules.ending(s)
