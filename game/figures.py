"""People: the speaker's bust and the street actors. Real art when it exists, else the cape.

Every person without art is the same placeholder: a caped, hooded rebel, drawn here in code
from rectangles and polygons in palette indices (0 ink, 1 shadow, 2 mid, 3 light, 5 clear),
so each mood recolors it. Hood and capelet in mid, the long cape in shadow, the face an ink
opening, dark legs and boots under the hem, an ink outline and a light rim on the lit (left) edge.

    bust(who, mood)   -> 146x146 Surface for the bust slot (`bust_<who>.png`, fitted; else the cape)
    actor(who, mood)  -> {(clip, facing): Clip}  (`actor_<who>.png` sheet; else the cape)

Each person has a coloring (TINTS) on top of the mood's palette, on their art and on the cape alike:
the wounded soldier blue, his companion a redder blue, the rebel dark green, Khalil a lighter green.

Clips: "idle" (2 frames, a breath) and "walk" (4 frames, the cape sways, the boots alternate).
Facings: "sw" and "se" face the viewer, "nw" and "ne" face away. Only the left-facing pair
("sw" front, "nw" back) is drawn; the right-facing pair is its mirror.
Each Clip has its frames, its speed (frames per second) and the foot anchor: the frame is drawn
at (foot x - anchor x, foot y - anchor y). Results are cached per (who, mood).

Actor sheet layout (also in assets/art/README.md): frames of FRAME_W x FRAME_H, one row per
SHEET_ROWS entry (idle front, idle back, walk front, walk back), frames left to right.
"""

from dataclasses import dataclass

import numpy as np
import pygame

from game import art, config

INK, SHADOW, MID, LIGHT, ACCENT, CLEAR = range(6)

BUST_SIZE = (146, 146)          # the slot at (33, 108): it stands on the counter (y 254)
FRAME_W, FRAME_H = 32, 40       # one street frame
ANCHOR = (16, 38)               # the ground point between the feet (soles on row 37)
CLIP_FRAMES = {"idle": 2, "walk": 4}
CLIP_FPS = {"idle": 1.25, "walk": 8.0}
SHEET_ROWS = (("idle", "front"), ("idle", "back"), ("walk", "front"), ("walk", "back"))
FACINGS = ("sw", "se", "nw", "ne")
_VIEW = {"sw": ("front", False), "se": ("front", True), "nw": ("back", False), "ne": ("back", True)}

# Who is who at a glance. People not listed keep the mood's own colors.
TINTS = {
    "soldier": art.Tint((60, 100, 190), strength=0.6),                 # blue
    "companion": art.Tint((100, 72, 175), strength=0.6),               # blue leaning to red: indigo
    "rebel": art.Tint((40, 110, 60), strength=0.65, brightness=0.85),  # dark green
    "elder": art.Tint((140, 190, 120), strength=0.5, brightness=1.1),  # a lighter green
}


@dataclass(frozen=True)
class Clip:
    frames: tuple[pygame.Surface, ...]
    fps: float
    anchor: tuple[int, int]

    def frame(self, t: float) -> pygame.Surface:
        """The frame shown `t` seconds into the clip (it loops)."""
        return self.frames[int(t * self.fps) % len(self.frames)]


# Drawing in palette indices.

def blank(w: int, h: int) -> pygame.Surface:
    """An 8-bit surface filled with the clear index, with the day palette for previews."""
    surface = pygame.Surface((w, h), 0, 8)
    surface.set_palette(config.PALETTES["day"])
    surface.fill(CLEAR)
    return surface


def outline(surface: pygame.Surface, color: int = INK) -> None:
    """Paint every clear pixel that touches a drawn one (4-neighbours): an outer outline."""
    px = pygame.surfarray.pixels2d(surface)
    solid = px != CLEAR
    grown = solid.copy()
    grown[1:, :] |= solid[:-1, :]
    grown[:-1, :] |= solid[1:, :]
    grown[:, 1:] |= solid[:, :-1]
    grown[:, :-1] |= solid[:, 1:]
    px[grown & ~solid] = color
    del px


def rim(surface: pygame.Surface, top: int, bottom: int, color: int = LIGHT, over=(MID,)) -> None:
    """Light the first drawn pixel of each row in [top, bottom), if it's one of `over`."""
    px = pygame.surfarray.pixels2d(surface)
    for y in range(max(top, 0), min(bottom, px.shape[1])):
        xs = np.flatnonzero(px[:, y] != CLEAR)
        if xs.size and px[xs[0], y] in over:
            px[xs[0], y] = color
    del px


def poly(surface, color, points, dx=0, dy=0):
    pygame.draw.polygon(surface, color, [(x + dx, y + dy) for x, y in points])


# The street figure: about 32 px tall, feet on row 37.

def _legs(s: pygame.Surface, legs: tuple[tuple[int, int], tuple[int, int]]) -> None:
    """Legs under the hem and the boots; `legs` is (dx, lift) for the left and the right one."""
    for x, (dx, lift) in zip((12, 17), legs):
        s.fill(SHADOW, (x + dx, 30 - lift, 3, 6))
        s.fill(INK, (x + dx - 1, 36 - lift, 4, 2))  # the toe points left, the way the figure faces


def _cape(s: pygame.Surface, back: bool, sway: int, bob: int) -> None:
    poly(s, SHADOW, [(10, 19), (22, 19), (26 + sway, 33), (6 + sway, 33)], dy=bob)
    if back:
        pygame.draw.line(s, MID, (17, 24 + bob), (18 + sway, 32 + bob))  # the back seam
    else:
        poly(s, INK, [(13, 24), (14, 24), (17 + sway, 33), (11 + sway, 33)], dy=bob)  # the front opening
        pygame.draw.line(s, MID, (20, 24 + bob), (22 + sway, 32 + bob))              # a fold


def _capelet(s: pygame.Surface, lift: int) -> None:
    poly(s, MID, [(10, 14), (22, 14), (24, 16), (25, 22), (7, 22), (8, 16)], dy=lift)
    s.fill(SHADOW, (8, 22 + lift, 17, 1))   # its hem
    s.fill(SHADOW, (11, 16 + lift, 11, 1))  # the hood's shadow on the shoulders


def _hood(s: pygame.Surface, back: bool, lift: int) -> None:
    poly(s, MID, [(17, 4), (21, 10), (21, 15), (11, 15), (11, 11), (13, 7)], dy=lift)
    poly(s, SHADOW, [(17, 4), (21, 10), (21, 15), (19, 15), (19, 9)], dy=lift)  # away from the light
    if not back:
        poly(s, INK, [(13, 10), (15, 10), (16, 12), (16, 15), (12, 15), (12, 12)], dy=lift)  # the face


STILL = ((0, 0), (0, 0))


def street_frame(back: bool, sway: int = 0, bob: int = 0, breath: int = 0, legs=STILL) -> pygame.Surface:
    """One left-facing frame in palette indices. bob and breath are 0 or -1 (pixels up)."""
    s = blank(FRAME_W, FRAME_H)
    _legs(s, legs)
    _cape(s, back, sway, bob)
    _capelet(s, bob + breath)
    _hood(s, back, bob + breath)
    rim(s, 0, 22, LIGHT)
    rim(s, 22, 34, MID, over=(SHADOW,))
    outline(s)
    return s


# (sway, bob, breath, legs) for each frame. Walk: left boot forward, right passes, right forward, left passes.
IDLE = ((0, 0, 0, STILL), (0, 0, -1, STILL))
WALK = ((-1, 0, 0, ((-1, 0), (1, 1))), (0, -1, 0, ((0, 0), (0, 1))),
        (1, 0, 0, ((1, 1), (-1, 0))), (0, -1, 0, ((0, 1), (0, 0))))


def placeholder_frames() -> dict[tuple[str, str], list[pygame.Surface]]:
    """{(clip, "front"|"back"): frames}, left-facing, in palette indices."""
    poses = {"idle": IDLE, "walk": WALK}
    return {(clip, view): [street_frame(view == "back", *pose) for pose in poses[clip]]
            for clip in CLIP_FRAMES for view in ("front", "back")}


# The bust: hood, shoulders and capelet, turned a little to the right (toward the street).

def bust_frame() -> pygame.Surface:
    w, h = BUST_SIZE
    s = blank(w, h)
    poly(s, SHADOW, [(28, 90), (118, 90), (146, 146), (0, 146)])                  # the long cape
    poly(s, MID, [(46, 62), (100, 62), (124, 76), (138, 114), (8, 114), (22, 76)])   # the capelet
    poly(s, SHADOW, [(82, 64), (100, 62), (124, 76), (138, 114), (96, 114)])      # its side away from the light
    pygame.draw.line(s, SHADOW, (40, 84), (30, 112), 3)                           # its folds
    pygame.draw.line(s, SHADOW, (70, 86), (72, 112), 2)
    s.fill(SHADOW, (8, 108, 131, 6))                                              # its hem
    poly(s, MID, [(52, 2), (74, 12), (92, 30), (100, 52), (98, 76), (44, 76), (38, 50), (40, 22)])  # the hood
    poly(s, SHADOW, [(66, 7), (74, 12), (92, 30), (100, 52), (98, 76), (70, 76), (78, 50), (76, 24)])  # away from the light
    pygame.draw.line(s, SHADOW, (50, 8), (44, 40), 2)                             # a crease from the point
    pygame.draw.ellipse(s, SHADOW, (56, 24, 40, 48))                              # the opening's rim
    pygame.draw.ellipse(s, INK, (62, 29, 34, 42))                                 # the face, in deep shadow
    s.fill(LIGHT, (64, 78, 9, 6))                                                 # the clasp
    s.fill(INK, (66, 80, 5, 2))
    rim(s, 0, 108, LIGHT)
    rim(s, 108, h, MID, over=(SHADOW,))
    outline(s)
    outline(s)
    return s


# Fitting real art into the slot, and mirroring.

def fit(image: pygame.Surface, size: tuple[int, int] = BUST_SIZE) -> pygame.Surface:
    """Put `image` in a slot of `size` without fractional scaling (pixel art stays crisp).

    An image at least twice the slot in both sides shrinks by a whole factor. Then it is
    centered across, kept from the top when taller (the bust's bottom is behind the counter
    anyway), and stood on the slot's bottom when shorter.
    """
    w, h = image.get_size()
    k = max(1, min(w // size[0], h // size[1]))
    if k > 1:
        image = pygame.transform.scale(image, (w // k, h // k))
        w, h = image.get_size()
    alpha = bool(image.get_flags() & pygame.SRCALPHA)
    out = pygame.Surface(size, pygame.SRCALPHA if alpha else 0, 32)
    out.fill((0, 0, 0, 0) if alpha else config.TRANSPARENT_RGB)
    if not alpha:
        out.set_colorkey(config.TRANSPARENT_RGB)
    y = 0 if h >= size[1] else size[1] - h
    out.blit(image, ((size[0] - w) // 2, y))
    return out


def _mirror(clip: Clip) -> Clip:
    frames = tuple(pygame.transform.flip(f, True, False) for f in clip.frames)
    return Clip(frames, clip.fps, (FRAME_W - clip.anchor[0], clip.anchor[1]))


def _with_facings(views: dict[tuple[str, str], Clip]) -> dict[tuple[str, str], Clip]:
    clips = {}
    for clip in CLIP_FRAMES:
        for facing in FACINGS:
            view, flipped = _VIEW[facing]
            base = views[(clip, view)]
            clips[(clip, facing)] = _mirror(base) if flipped else base
    return clips


def _sheet_views(sheet: pygame.Surface) -> dict[tuple[str, str], list[pygame.Surface]] | None:
    """Slice an actor sheet, or None if it is too small for the layout."""
    columns = max(CLIP_FRAMES.values())
    if sheet.get_width() < columns * FRAME_W or sheet.get_height() < len(SHEET_ROWS) * FRAME_H:
        return None
    views = {}
    for row, (clip, view) in enumerate(SHEET_ROWS):
        views[(clip, view)] = [sheet.subsurface((n * FRAME_W, row * FRAME_H, FRAME_W, FRAME_H)).copy()
                               for n in range(CLIP_FRAMES[clip])]
    return views


_placeholder: dict | None = None
_bust_index: pygame.Surface | None = None
_actors: dict[tuple[str, str], dict] = {}
_busts: dict[tuple[str, str], pygame.Surface] = {}


def clear_cache() -> None:
    global _placeholder, _bust_index
    _placeholder = _bust_index = None
    _actors.clear()
    _busts.clear()


def _placeholder_views(mood: str, tint: art.Tint | None = None) -> dict[tuple[str, str], list[pygame.Surface]]:
    global _placeholder
    if _placeholder is None:
        _placeholder = placeholder_frames()
    return {key: [art.recolor(f, mood, tint) for f in frames] for key, frames in _placeholder.items()}


def actor(who: str, mood: str) -> dict[tuple[str, str], Clip]:
    """Every (clip, facing) for `who` in `mood`: from `actor_<who>.png`, else the cape."""
    key = (who, mood)
    if key not in _actors:
        sheet = art.load(f"actor_{who}", mood, TINTS.get(who))
        views = _sheet_views(sheet) if sheet is not None else None
        if views is None:
            views = _placeholder_views(mood, TINTS.get(who))
        clips = {k: Clip(tuple(frames), CLIP_FPS[k[0]], ANCHOR) for k, frames in views.items()}
        _actors[key] = _with_facings(clips)
    return _actors[key]


def bust(who: str, mood: str, arm: str | None = None) -> pygame.Surface:
    """The bust for `who` in `mood`, BUST_SIZE: `bust_<who>.png` fitted to the slot, else the cape.
    With `arm` ("new" or "old", once they have one), `bust_<who>_<arm>.png` if it exists."""
    global _bust_index
    key = (who, mood, arm)
    if key not in _busts:
        image = art.load(f"bust_{who}_{arm}", mood, TINTS.get(who)) if arm else None
        if image is None:
            image = art.load(f"bust_{who}", mood, TINTS.get(who))
        if image is not None:
            _busts[key] = fit(image)
        else:
            if _bust_index is None:
                _bust_index = bust_frame()
            _busts[key] = art.recolor(_bust_index, mood, TINTS.get(who))
    return _busts[key]
