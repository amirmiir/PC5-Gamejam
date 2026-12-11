"""The minigames, by the name a scene uses in script.py (SceneSpec.minigame)."""

from game import config
from game.minigames.attach import AttachGame
from game.minigames.bench import BenchGame
from game.minigames.fit import FitGame
from game.minigames.forge import ForgeGame
from game.minigames.ledger import LedgerGame
from game.minigames.mark import MarkGame


def make_forge(state, scene):
    """The bench (curves, hold and release) or the old grid, by config.FORGE_STYLE."""
    return ForgeGame(state, scene) if config.FORGE_STYLE == "grid" else BenchGame(state, scene)


def make_attach(state, scene):
    """The fitting (studs, seat, wrench) or the old needle, by config.ATTACH_STYLE."""
    return AttachGame(state, scene) if config.ATTACH_STYLE == "needle" else FitGame(state, scene)


MINIGAMES = {"forge": make_forge, "attach": make_attach, "mark": MarkGame, "ledger": LedgerGame}
