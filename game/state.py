"""What the player has done so far. Scenes write it; rules.py reads it."""

from dataclasses import dataclass
from typing import Literal, Optional

from game import config

Who = Literal["soldier", "elder"]
MarkResult = Literal["ok", "bad"]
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
    first: Optional[Who] = None          # who got the new arm (chosen in front of everyone)
    spare: Optional[str] = None          # forge 2: "ok", "ok_slow", "crack" or "skip"
    soldier_served: bool = False
    elder_served: bool = False
    bribed: bool = False                 # paid the soldier's companion to keep quiet
    inspected: bool = False              # reassembled the rebel's "watch parts": a pistol
    parts: Optional[Parts] = None        # where the pistol parts went
    misses: int = 0                      # attach 1 (the new arm): bolts locked too tight
    misses2: int = 0                     # attach 2 (the spare): bolts locked too tight
    infected: tuple[str, ...] = ()       # whose wound got infected, rolled at the end of day 2
    mark: Optional[MarkResult] = None    # only set when the elder got an arm
    rebels_came: bool = False            # day 3: the rebels brought food and money
