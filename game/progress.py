"""The player's progress across games: which endings they reached, and how many times.

Saved as a small JSON file next to settings.json when the game runs for real (main.py passes the
path; tests pass None and nothing is written):

    {"endings": {"lose_caught": 2, "win_bitter": 1}}

An ending counts only in a game played from the title: main.py doesn't record the ones reached by
--scene or the dev jumps (F1, F2). A missing or broken file just means nothing reached yet.
"""

import json
from pathlib import Path

# Every ending rules.ending() can return, in the order the "Finales alcanzados" page shows them:
# the three wins, then the four losses.
WINS = ("win_marked", "win_dark", "win_bitter")
LOSSES = ("lose_caught", "lose_family", "lose_gov", "lose_kin")
ENDINGS = WINS + LOSSES


def load(path: Path | None) -> dict[str, int]:
    """{ending: times reached} for the endings reached at least once. Unknown keys and bad counts
    are dropped."""
    if not path or not path.is_file():
        return {}
    try:
        saved = json.loads(path.read_text()).get("endings", {})
        return {end: int(saved[end]) for end in ENDINGS if end in saved and int(saved[end]) > 0}
    except (OSError, ValueError, TypeError, AttributeError):
        return {}


def save(path: Path | None, reached: dict[str, int]) -> None:
    """Written to a temporary file first, so a crash mid-write never leaves half a file."""
    if not path:
        return
    try:
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"endings": {end: reached[end] for end in ENDINGS if end in reached}}, indent=2))
        tmp.replace(path)
    except OSError:
        pass  # a read-only folder: the progress lasts until the game closes


def record(reached: dict[str, int], ending: str) -> dict[str, int]:
    """A copy of `reached` with `ending` counted once more."""
    if ending not in ENDINGS:
        raise ValueError(f"unknown ending: {ending}")
    return {**reached, ending: reached.get(ending, 0) + 1}
