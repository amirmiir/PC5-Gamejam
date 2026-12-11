"""The isometric street behind the dialogue: who is outside the workshop, and the speaker's bust.

    stage = Stage()
    stage.enter(scene, state)             # on every scene change: who is there; walk-ins start
    stage.update(dt)                      # seconds; capped at config.MAX_FRAME_SECONDS
    stage.draw(canvas, scene, state)      # the street (0,0 480x254), its figures, then the bust

`draw` is `draw_street` followed by `draw_bust`, if you need something in between. Everything is
clipped to STAGE_RECT, which ends at the counter's top (y 254), where the bust's slot ends too.
`draw` with a scene other than the last one entered calls `enter`.

Projection: 2:1 isometric, tiles 32x16. Tile (i, j) covers [i, i+1) x [j, j+1); its top corner
is at `to_screen(i, j)`. i grows down-right on screen, j down-left.

The street (code-drawn; `assets/art/bg_street.png`, 480x254, replaces it and its props):
- the workshop's corner: footprint SHOP, the front door on its street face, the back door on its
  alley face;
- the main street in front (STREET_J), running up-left to the checkpoint's gate;
- the alley along the workshop's side (ALLEY_I), behind a low wall, with crates;
- a lamp at the corner;
- far back, the checkpoint's fence posts and wire (FENCE), with the gate and a guard booth.
Colors are palette indices, so each mood (script.resolve(spec.mood, state)) restyles it.

Staging: STAGING maps scene -> spots (who, tile, facing, route, condition). The speaker shown as
the bust (bust_person of the scene's speaker label) is left out of the street; the rest walk in
from the street's edge along their route, then idle. Unknown scenes get an empty street, and
labels that aren't people ("Periódico", "Noche", ...) or are unknown get no bust.
"""

from dataclasses import dataclass, field
from typing import Callable

import numpy as np
import pygame

from game import art, config, figures, rules, script
from game.figures import ACCENT, INK, LIGHT, MID, SHADOW
from game.rules import COMPANION, ELDER, REBEL, SOLDIER
from game.state import GameState

OFFICER, GUARD = "officer", "guard"
PEOPLE = (ELDER, SOLDIER, COMPANION, REBEL, OFFICER, GUARD)

# The wide layout: the street gets 254 of the 360 rows. 254 x 4 = 1016, so a 1920x1080 screenshot
# shrunk 4x covers it with rows to spare.
STAGE_RECT = pygame.Rect(0, 0, config.VIRTUAL_W, 254)  # the counter starts at y 254
BUST_POS = (33, 108)                                     # the bust slot, 146x146, standing on the counter

TILE_W, TILE_H = 32, 16
ORIGIN = (344, -12)  # the screen position of tile (0, 0)'s top corner

SHOP = (8, 8, 12, 12)          # i0, j0, i1, j1: the workshop's footprint
SHOP_HEIGHT = 34
FRONT_DOOR = (9.6, 10.6)       # along i, on the shop's street face (j = 12)
BACK_DOOR = (8.7, 9.5)         # along j, on the shop's alley face (i = 12)
STREET_J = (12, 15)            # the main street runs along i, between these j
ALLEY_I = (12, 14)             # the alley runs along j, between these i
FENCE = 3                      # the checkpoint's fence: the lines i = 3 and j = 3
GATE_J = (12, 15)              # where the street crosses the fence

WALK_SPEED = 2.4               # tiles per second
ENTRY_GAP = 0.5                # seconds between two people entering
ROUTES = ("town", "gate", "alley", "shop")  # where a walk-in starts: see route_start


def to_screen(i: float, j: float, origin: tuple[int, int] = ORIGIN) -> tuple[float, float]:
    return origin[0] + (i - j) * TILE_W / 2, origin[1] + (i + j) * TILE_H / 2


def to_tile(x: float, y: float) -> tuple[float, float]:
    u, v = (x - ORIGIN[0]) / (TILE_W / 2), (y - ORIGIN[1]) / (TILE_H / 2)
    return (u + v) / 2, (v - u) / 2


def pt(i: float, j: float, h: float = 0, origin: tuple[int, int] = ORIGIN) -> tuple[int, int]:
    """Screen pixel of the world point (i, j) raised h pixels."""
    x, y = to_screen(i, j, origin)
    return round(x), round(y - h)


# The street, painted once in palette indices.

def iso_box(s, i0, j0, i1, j1, h, top, left, right, edge=INK, origin=ORIGIN):
    """A box on the ground: its top and the two faces that look at the viewer, outlined."""
    a, b, c, d = (pt(i, j, h, origin) for i, j in ((i0, j0), (i1, j0), (i1, j1), (i0, j1)))
    b0, c0, d0 = (pt(i, j, 0, origin) for i, j in ((i1, j0), (i1, j1), (i0, j1)))
    pygame.draw.polygon(s, left, [d0, c0, c, d])
    pygame.draw.polygon(s, right, [c0, b0, b, c])
    pygame.draw.polygon(s, top, [a, b, c, d])
    pygame.draw.lines(s, edge, True, [a, b, b0, c0, d0, d])
    pygame.draw.lines(s, edge, False, [d, c, b])
    pygame.draw.line(s, edge, c, c0)


def wall_quad(s, color, face, a, b, h0, h1, edge=INK):
    """A rectangle on a wall: face "j" (the street face, along i) or "i" (the alley face, along j)."""
    if face == "j":
        p0, p1 = (a, SHOP[3]), (b, SHOP[3])
    else:
        p0, p1 = (SHOP[2], a), (SHOP[2], b)
    quad = [pt(*p0, h0), pt(*p1, h0), pt(*p1, h1), pt(*p0, h1)]
    pygame.draw.polygon(s, color, quad)
    if edge is not None:
        pygame.draw.lines(s, edge, True, quad)


def paint_ground(s: pygame.Surface) -> None:
    """Plain ground; beyond the fence and the workshop's shade on the alley in shadow; the paving."""
    w, h = s.get_size()
    xs, ys = np.meshgrid(np.arange(w) + 0.5, np.arange(h) + 0.5, indexing="ij")
    i, j = to_tile(xs, ys)
    px = pygame.surfarray.pixels2d(s)
    px[:] = MID
    shade = (i >= SHOP[2]) & (i < SHOP[2] + 0.6) & (j >= SHOP[1] + 0.3) & (j < SHOP[3])
    px[shade] = SHADOW
    px[(i < FENCE) | (j < FENCE)] = SHADOW
    del px
    for j in STREET_J:  # the curbs
        pygame.draw.line(s, SHADOW, pt(FENCE, j), pt(24, j))
    for i in range(FENCE + 1, 24):  # slabs across the street
        pygame.draw.line(s, SHADOW, pt(i, STREET_J[0]), pt(i, STREET_J[1]))


def paint_fence(s: pygame.Surface) -> None:
    """Posts every tile along i = 3 and j = 3, two wires, and the gate across the street."""
    # The arms start 3 tiles from their corner, which is behind the HUD: nothing pokes above it.
    posts = [(FENCE, j) for j in range(FENCE + 3, 26) if not GATE_J[0] < j < GATE_J[1]]
    posts += [(i, FENCE) for i in range(FENCE + 3, 16)]
    for line in ([p for p in posts if p[0] == FENCE and p[1] <= GATE_J[0]],
                 [p for p in posts if p[0] == FENCE and p[1] >= GATE_J[1]],
                 [p for p in posts if p[1] == FENCE]):
        line.sort(key=lambda p: p[0] - p[1])
        for height in (7, 14):
            if len(line) > 1:
                pygame.draw.lines(s, INK, False, [pt(i, j, height) for i, j in line])
    for i, j in posts:
        x, y = pt(i, j)
        s.fill(INK, (x - 1, y - 17, 2, 18))
    for j in GATE_J:  # the gate posts and the barrier
        iso_box(s, FENCE - 0.2, j - 0.2, FENCE + 0.2, j + 0.2, 22, LIGHT, MID, SHADOW)
    pygame.draw.line(s, LIGHT, pt(FENCE, GATE_J[0], 12), pt(FENCE, GATE_J[1], 12), 3)
    pygame.draw.lines(s, INK, False, [pt(FENCE, GATE_J[0], 14), pt(FENCE, GATE_J[1], 14)])
    pygame.draw.lines(s, INK, False, [pt(FENCE, GATE_J[0], 10), pt(FENCE, GATE_J[1], 10)])
    iso_box(s, 1.0, 10.2, 2.4, 11.6, 26, MID, MID, SHADOW)  # the guard booth, beyond the fence
    wall = pt(1.0, 11.6, 16)
    s.fill(INK, (wall[0] + 6, wall[1] - 1, 8, 5))             # its window


def paint_shop(s: pygame.Surface) -> None:
    """The workshop's corner: walls, roof, the front door with its sign, the back door."""
    i0, j0, i1, j1 = SHOP
    iso_box(s, i0, j0, i1, j1, SHOP_HEIGHT, SHADOW, LIGHT, MID)
    # A low parapet: the roof's lit edges.
    pygame.draw.line(s, LIGHT, pt(i0, j1, SHOP_HEIGHT + 1), pt(i1, j1, SHOP_HEIGHT + 1))
    pygame.draw.line(s, MID, pt(i1, j1, SHOP_HEIGHT + 1), pt(i1, j0, SHOP_HEIGHT + 1))
    wall_quad(s, SHADOW, "j", *FRONT_DOOR, 0, 22)                       # the front door
    wall_quad(s, INK, "j", FRONT_DOOR[0] + 0.15, FRONT_DOOR[0] + 0.3, 10, 12, edge=None)  # its handle
    wall_quad(s, SHADOW, "j", FRONT_DOOR[0] - 0.1, FRONT_DOOR[1] + 0.1, 25, 31)  # the sign
    wall_quad(s, LIGHT, "j", FRONT_DOOR[0] + 0.3, FRONT_DOOR[1] - 0.3, 27, 29, edge=None)
    wall_quad(s, INK, "j", 8.5, 9.2, 10, 22)                             # the shop window
    wall_quad(s, MID, "j", 8.5, 9.2, 15, 16, edge=None)
    wall_quad(s, INK, "j", 11.0, 11.6, 12, 22)                           # a small window
    wall_quad(s, SHADOW, "i", *BACK_DOOR, 0, 20)                         # the back door


def paint_alley_wall(s: pygame.Surface) -> None:
    """The low stone wall on the alley's far side."""
    iso_box(s, ALLEY_I[1], FENCE + 2, ALLEY_I[1] + 0.5, STREET_J[0] - 0.4, 14, MID, LIGHT, SHADOW)


def street_index() -> tuple[pygame.Surface, pygame.Surface]:
    """(ground, fence): the fence is its own layer, drawn over anyone beyond it."""
    ground = figures.blank(STAGE_RECT.width, STAGE_RECT.height)
    paint_ground(ground)
    paint_alley_wall(ground)
    paint_shop(ground)
    fence = figures.blank(STAGE_RECT.width, STAGE_RECT.height)
    paint_fence(fence)
    return ground, fence


def beyond_fence(tile: tuple[float, float]) -> bool:
    return tile[0] < FENCE or tile[1] < FENCE


# Props: drawn as sprites, so they sort by depth with the people.

@dataclass(frozen=True)
class Prop:
    tile: tuple[float, float]       # its ground point, in tiles
    surface: pygame.Surface         # palette indices
    anchor: tuple[int, int]         # where the ground point is in the surface


def crate_prop(tile, size=0.55, height=10) -> Prop:
    """A wooden crate, drawn around its own ground point (16, 26)."""
    s, here, r = figures.blank(32, 32), (16, 26), size / 2
    iso_box(s, -r, -r, r, r, height, LIGHT, MID, SHADOW, origin=here)
    pygame.draw.line(s, SHADOW, pt(-r, r, height // 2, here), pt(r, r, height // 2, here))  # a slat
    return Prop(tile, s, here)


def lamp_prop(tile) -> Prop:
    s = figures.blank(16, 48)
    s.fill(SHADOW, (6, 43, 4, 3))      # the foot
    s.fill(INK, (7, 10, 2, 34))        # the post
    s.fill(INK, (4, 8, 8, 2))          # the arm
    s.fill(INK, (3, 10, 6, 8))         # the lantern
    s.fill(ACCENT, (4, 11, 4, 6))      # its light
    s.fill(INK, (5, 6, 2, 2))          # its cap
    figures.outline(s, INK)
    return Prop(tile, s, (8, 46))


def street_props() -> list[Prop]:
    return [
        crate_prop((13.6, 6.6)),
        crate_prop((13.55, 7.4)),
        crate_prop((14.85, 12.75), size=0.6, height=12),
        lamp_prop((13.35, 11.9)),
    ]


# Who is there.

def _always(s: GameState) -> bool:
    return True


@dataclass(frozen=True)
class Spot:
    who: str
    tile: tuple[float, float]   # where they stand, in tiles
    facing: str                 # "sw", "se" (toward the viewer), "nw", "ne" (away)
    route: str = "town"         # where the walk-in starts: one of ROUTES
    when: Callable[[GameState], bool] = field(default=_always, compare=False)


def soldier_brings_pistol(s: GameState) -> bool:
    return s.parts == SOLDIER and not rules.soldier_dead(s)


def elder_back(s: GameState) -> bool:
    return s.elder_served and not rules.elder_dead(s)


# Spots. Sources: the scene's text in script.py, or game-design.md (Story facts, Cast).
AT_DOOR = (9.9, 13.4)
WITNESSES = (
    Spot(ELDER, (7.7, 14.0), "sw", "gate"),      # Khalil came first, from past the checkpoint
    Spot(SOLDIER, (10.4, 14.4), "sw"),           # the soldier, held up by...
    Spot(COMPANION, (11.3, 13.8), "sw"),         # ...his companion, who watches everything
)
STAGING: dict[str, tuple[Spot, ...]] = {
    "D1_ELDER": (Spot(ELDER, AT_DOOR, "sw", "gate"),),
    "D1_SOLDIER": (Spot(SOLDIER, (10.4, 14.0), "sw"), Spot(COMPANION, (11.4, 13.4), "sw")),
    "D2_REBEL": (Spot(REBEL, (12.6, 9.1), "nw", "alley"),),
    "BOTH_REFUSED": WITNESSES,
    "DECISION": WITNESSES,
    "REFUSAL": WITNESSES,
    "SEIZED": (                                  # the guards take Khalil at the checkpoint
        Spot(ELDER, (5.75, 12.25), "nw", "shop"),
        Spot(GUARD, (3.6, 12.3), "se", "gate"),
        Spot(GUARD, (3.5, 14.5), "se", "gate"),
    ),
    "FOUND": (Spot(SOLDIER, AT_DOOR, "sw", when=soldier_brings_pistol),),
    "INTERROGATION": (Spot(OFFICER, AT_DOOR, "sw"),),
    "QUIET": (
        Spot(ELDER, AT_DOOR, "sw", "gate", when=elder_back),
        Spot(REBEL, (12.6, 9.1), "nw", "alley", when=rules.gun_crossed),
    ),
    "NIGHT_3": (
        Spot(GUARD, (9.2, 12.8), "ne", when=rules.gun_found),   # "Golpes en la puerta. Son soldados."
        Spot(GUARD, (11.1, 13.0), "nw", when=rules.gun_found),
    ),
}


def present(scene: str, s: GameState) -> list[Spot]:
    """Everyone the scene puts outside the workshop, the speaker included."""
    return [spot for spot in STAGING.get(scene, ()) if spot.when(s)]


# The bust: the scene's speaker label, if it names a person.

BUSTS = {
    "anciano": ELDER, "el anciano": ELDER, script.ELDER_NAME.lower(): ELDER,
    "soldado": SOLDIER, "el soldado": SOLDIER,
    "compañero": COMPANION, "el compañero": COMPANION,
    "rebelde": REBEL, "el rebelde": REBEL, "???": REBEL,   # the rebel, before he has a name
    "oficial": OFFICER, "el oficial": OFFICER,
    "guardia": GUARD,
}
# Labels in script.py that are places, things or times: no bust. Listed for the tests and readers;
# any label not in BUSTS gets no bust anyway (the ending titles too).
NOT_PEOPLE = {"fixer", "periódico", "forja", "noche", "taller", "decisión", "la cajita",
              "puesto de control", "mañana", "el tigre", "la pistola"}


def bust_person(label: str | None) -> str | None:
    return BUSTS.get((label or "").strip().lower())


def arm_of(who: str | None, s: GameState) -> str | None:
    """Which arm the person wears now: "new" if they got the new one, "old" if they got the
    repaired spare, None before they have one (their bust shows the missing arm)."""
    served = {SOLDIER: s.soldier_served, ELDER: s.elder_served}.get(who, False)
    if not served:
        return None
    return "new" if s.first == who else "old"


def speaker(scene: str, s: GameState) -> str | None:
    spec = script.SCENES.get(scene)
    return bust_person(script.resolve(spec.speaker, s)) if spec else None


def mood_of(scene: str, s: GameState) -> str:
    spec = script.SCENES.get(scene)
    return script.resolve(spec.mood, s) if spec else "day"


# Walking.

def route_start(route: str, tile: tuple[float, float]) -> list[tuple[float, float]]:
    """Waypoints from the street's edge to just before `tile`."""
    i, j = tile
    if route == "gate":                      # from past the checkpoint, down the street
        return [(1.0, j)]
    if route == "alley":                     # down the alley from the fence's end
        return [(13.0, 1.0), (13.0, j)]
    if route == "shop":                      # out of the front door, up the street
        return [(sum(FRONT_DOOR) / 2, STREET_J[0] + 0.4), (sum(FRONT_DOOR) / 2, j)]
    return [(18.0, j)]                       # "town": up the street from the bottom right


def facing_for(di: float, dj: float, current: str) -> str:
    """The facing for a step of (di, dj) tiles."""
    dx, dy = di - dj, di + dj
    if abs(dx) < 1e-9 and abs(dy) < 1e-9:
        return current
    if dy > 1e-9:
        return "sw" if dx < 0 else "se"
    if dy < -1e-9:
        return "nw" if dx < 0 else "ne"
    return "se" if dx > 0 else "sw"


class Actor:
    """Someone in the street: walks a path of tiles, then idles at the spot's facing."""

    def __init__(self, spot: Spot, start: tuple[float, float], path: list[tuple[float, float]], delay: float):
        self.spot = spot
        self.who = spot.who
        self.pos = start
        self.path = list(path)
        while self.path and self.path[0] == start:  # already there
            self.path.pop(0)
        self.delay = delay
        self.t = 0.0
        self.facing = spot.facing
        if self.path:
            self.facing = facing_for(self.path[0][0] - start[0], self.path[0][1] - start[1], spot.facing)

    @property
    def walking(self) -> bool:
        return bool(self.path)

    @property
    def visible(self) -> bool:
        return self.delay <= 0

    def update(self, dt: float) -> None:
        if self.delay > 0:
            self.delay -= dt
            if self.delay > 0:
                return
            dt = -self.delay
            self.delay = 0.0
        self.t += dt
        self._walk(WALK_SPEED * dt)

    def _walk(self, distance: float) -> None:
        while self.path and distance > 0:
            (i, j), (ti, tj) = self.pos, self.path[0]
            di, dj = ti - i, tj - j
            length = (di * di + dj * dj) ** 0.5
            self.facing = facing_for(di, dj, self.facing)
            if length <= distance:
                self.pos = (ti, tj)
                self.path.pop(0)
                distance -= length
            else:
                self.pos = (i + di * distance / length, j + dj * distance / length)
                distance = 0
        if not self.path:
            self.facing = self.spot.facing

    def depth(self) -> float:
        return self.pos[0] + self.pos[1]

    def clip(self, mood: str) -> figures.Clip:
        return figures.actor(self.who, mood)[("walk" if self.walking else "idle", self.facing)]


# The stage.

_street_cache: dict[str, tuple[pygame.Surface, pygame.Surface | None]] = {}
_prop_cache: dict[str, list[tuple[Prop, pygame.Surface]]] = {}
_street_index: tuple[pygame.Surface, pygame.Surface] | None = None
_props_index: list[Prop] | None = None


def painted_street(mood: str) -> pygame.Surface | None:
    """bg_street.png in `mood`, if it exists and is STAGE_RECT's size (an old 480x196 one is ignored)."""
    painted = art.load("bg_street", mood)
    return painted if painted is not None and painted.get_size() == STAGE_RECT.size else None


def street_layers(mood: str) -> tuple[pygame.Surface, pygame.Surface | None]:
    """(ground, fence) without people: bg_street.png (no fence layer) if it fits, else code-drawn."""
    global _street_index
    if mood not in _street_cache:
        painted = painted_street(mood)
        if painted is not None:
            _street_cache[mood] = (painted, None)
        else:
            if _street_index is None:
                _street_index = street_index()
            _street_cache[mood] = tuple(art.recolor(layer, mood) for layer in _street_index)
    return _street_cache[mood]


def props(mood: str) -> list[tuple[Prop, pygame.Surface]]:
    """The props in `mood`; none when bg_street.png is used (the painting has its own)."""
    global _props_index
    if mood not in _prop_cache:
        if painted_street(mood) is not None:
            _prop_cache[mood] = []
        else:
            if _props_index is None:
                _props_index = street_props()
            _prop_cache[mood] = [(p, art.recolor(p.surface, mood)) for p in _props_index]
    return _prop_cache[mood]


def clear_cache() -> None:
    global _street_index, _props_index
    _street_cache.clear()
    _prop_cache.clear()
    _street_index = _props_index = None


class Stage:
    def __init__(self):
        self.scene: str | None = None
        self.actors: list[Actor] = []

    def enter(self, scene: str, state: GameState) -> None:
        """Who is in the street now. People already there walk to their new spot; others walk in."""
        self.scene = scene
        bust = speaker(scene, state)
        spots = [spot for spot in present(scene, state) if spot.who != bust]
        staying = list(self.actors)
        self.actors = []
        for n, spot in enumerate(spots):
            old = next((a for a in staying if a.who == spot.who), None)
            if old is not None:
                staying.remove(old)
                actor = Actor(spot, old.pos, [spot.tile], 0.0)
                actor.t = old.t
            else:
                waypoints = route_start(spot.route, spot.tile)
                actor = Actor(spot, waypoints[0], waypoints[1:] + [spot.tile], n * ENTRY_GAP)
            self.actors.append(actor)

    def update(self, dt: float) -> None:
        dt = min(max(dt, 0.0), config.MAX_FRAME_SECONDS)
        for actor in self.actors:
            actor.update(dt)

    def draw(self, canvas: pygame.Surface, scene: str, state: GameState, mood: str | None = None) -> None:
        """The street, its people and the bust. `mood` overrides the scene's palette."""
        self.draw_street(canvas, scene, state, mood)
        self.draw_bust(canvas, scene, state, mood)

    def draw_street(self, canvas: pygame.Surface, scene: str, state: GameState, mood: str | None = None) -> None:
        if scene != self.scene:
            self.enter(scene, state)
        mood = mood or mood_of(scene, state)
        clip = canvas.get_clip()
        canvas.set_clip(STAGE_RECT.clip(clip) if clip else STAGE_RECT)
        ground, fence = street_layers(mood)
        canvas.blit(ground, STAGE_RECT.topleft)
        people = [a for a in self.actors if a.visible]
        far = [a for a in people if beyond_fence(a.pos)]
        self._blit_sorted(canvas, [self._sprite(a, mood) for a in far])
        if fence is not None:
            canvas.blit(fence, STAGE_RECT.topleft)
        near = [self._sprite(a, mood) for a in people if a not in far]
        near += [(p.tile[0] + p.tile[1], surface, p.tile, p.anchor) for p, surface in props(mood)]
        self._blit_sorted(canvas, near)
        canvas.set_clip(clip)

    @staticmethod
    def _sprite(actor: "Actor", mood: str):
        c = actor.clip(mood)
        return actor.depth(), c.frame(actor.t), actor.pos, c.anchor

    @staticmethod
    def _blit_sorted(canvas: pygame.Surface, sprites) -> None:
        """Back to front by iso depth (i + j of the ground point)."""
        for _, surface, tile, anchor in sorted(sprites, key=lambda s: (s[0], s[2][0])):
            x, y = to_screen(*tile)
            canvas.blit(surface, (round(x) - anchor[0], round(y) - anchor[1]))

    def draw_bust(self, canvas: pygame.Surface, scene: str, state: GameState, mood: str | None = None) -> None:
        who = speaker(scene, state)
        if who is None:
            return
        clip = canvas.get_clip()
        canvas.set_clip(STAGE_RECT.clip(clip) if clip else STAGE_RECT)
        canvas.blit(figures.bust(who, mood or mood_of(scene, state), arm_of(who, state)), BUST_POS)
        canvas.set_clip(clip)
