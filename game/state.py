"""What the player has done so far. Scenes write it; rules.py reads it."""

from dataclasses import dataclass
from typing import Literal, Optional

from game import config

Who = Literal["soldier", "elder"]
MarkResult = Literal["ok", "bad"]
Reply = Literal["pay", "truth"]
Fit = Literal["good", "ok", "poor"]
Parts = Literal["soldier", "elder", "returned"]


@dataclass
class GameState:
    mode: str = config.DEFAULT_MODE      # "normal" or "harsh", chosen on the title screen
    coins: int = config.MODES[config.DEFAULT_MODE]
    unmet: int = 0                       # nights the family went without food or heat
    coal: int = config.FORGE1_COAL
    fit: Optional[Fit] = None            # forge 1 result
    arm_cracked: bool = False            # forge 1 ran out of coal outside the zone
    first: Optional[Who] = None          # who got the new arm (and the risky attach)
    spare: Optional[str] = None          # forge 2: "ok", "crack" or "skip" (coal kept for the house)
    soldier_served: bool = False
    elder_served: bool = False
    inspected: bool = False              # reassembled the rebel's "watch parts": a pistol
    parts: Optional[Parts] = None        # where the pistol parts went
    misses: int = 0                      # attach 1: bolts locked too tight
    infected: Optional[Who] = None       # rolled at the end of day 2
    mark: Optional[MarkResult] = None    # only set when the elder got an arm
    reply: Optional[Reply] = None        # day 3, only when the soldier returns
