"""A brute-force solver for the bench, for tests and tuning (numpy, no pygame window).

It samples every tool at every progress step, hit after hit, and answers:
- the fewest hits that reach the circle from a start,
- how close k hits can get (to prove a shortcut does not exist),
- a plan (tools and progresses) that the tests can replay through BenchModel.
"""

import itertools

import numpy as np

from game.minigames import bench
from game.minigames.bench import ORDER, SIZE, TARGET, TARGET_RADIUS, TOOLS

_SHAPES = {
    bench.wave: lambda u: np.sin(2 * np.pi * u),
    bench.saw: lambda u: 2 * ((u + 0.5) % 1.0) - 1,
    bench.bolt: lambda u: np.interp((u % 1.0) * (len(bench.BOLT) - 1), np.arange(len(bench.BOLT)), bench.BOLT),
    bench.line: lambda u: np.zeros_like(u),
}


def samples(tool: str, step: float) -> np.ndarray:
    lo, hi = TOOLS[tool].reach
    return np.linspace(lo, hi, int(round((hi - lo) / step)) + 1)


def ends(points: np.ndarray, tool: str, ps: np.ndarray, start) -> np.ndarray:
    """Every end point of `tool` from each of `points` (N,2) at each progress in `ps` (S,): (N,S,2)."""
    t = TOOLS[tool]
    if t.direction is None:
        d = np.asarray(start) - points
        norm = np.hypot(d[:, 0], d[:, 1])
        keep = norm > 0.05
        points, d, norm = points[keep], d[keep], norm[keep]
        d = d / norm[:, None]
    else:
        d = np.broadcast_to(np.asarray(t.direction), points.shape)
    n = np.stack([-d[:, 1], d[:, 0]], axis=1)
    side = t.amplitude * _SHAPES[t.shape](ps / t.wavelength)
    out = points[:, None, :] + ps[None, :, None] * d[:, None, :] + side[None, :, None] * n[:, None, :]
    return np.clip(out, 0.0, SIZE)


def _dist(points: np.ndarray) -> np.ndarray:
    return np.hypot(points[..., 0] - TARGET[0], points[..., 1] - TARGET[1])


def closest(start, hits: int, step: float = 0.02, grid: float = 0.01) -> float:
    """The closest any sequence of exactly `hits` hits gets to the target's center."""
    frontier = np.array([start], dtype=float)
    best = float("inf")
    for _ in range(hits):
        reached = np.concatenate([ends(frontier, tool, samples(tool, step), start).reshape(-1, 2)
                                  for tool in ORDER])
        best = float(_dist(reached).min())
        frontier = np.unique(np.round(reached / grid), axis=0) * grid
    return best


def min_hits(start, limit: int, step: float = 0.05, grid: float = 0.02) -> int | None:
    frontier = np.array([start], dtype=float)
    for k in range(1, limit + 1):
        reached = np.concatenate([ends(frontier, tool, samples(tool, step), start).reshape(-1, 2)
                                  for tool in ORDER])
        if (_dist(reached) <= TARGET_RADIUS).any():
            return k
        frontier = np.unique(np.round(reached / grid), axis=0) * grid
    return None


def plans(origin, hits: int, step: float = 0.1, anchor=None):
    """Every tool sequence of `hits` hits from `origin` that can land, most forgiving first.

    Each entry is (share of its progress choices that land, tools, the closest landing plan).
    `anchor` is the run's start, where the file pulls toward (default: `origin`).
    """
    anchor = origin if anchor is None else anchor
    out = []
    for seq in itertools.product(ORDER, repeat=hits):
        frontier = np.array([origin], dtype=float)
        path = []
        for tool in seq:
            ps = samples(tool, step)
            frontier = ends(frontier, tool, ps, anchor).reshape(-1, 2)
            path.append(ps)
        if len(frontier) != np.prod([len(p) for p in path]):
            continue  # the file can't be used at the start, so its samples were dropped
        landed = _dist(frontier) <= TARGET_RADIUS
        if landed.any():
            idx = np.unravel_index(int(np.argmin(_dist(frontier))), [len(p) for p in path])
            best = [(tool, float(path[i][j])) for i, (tool, j) in enumerate(zip(seq, idx))]
            out.append((float(landed.mean()), seq, best))
    return sorted(out, reverse=True)


def plan(origin, hits: int, step: float = 0.1, anchor=None):
    """The tool sequence most forgiving to timing, with the progresses that land closest."""
    found = plans(origin, hits, step, anchor)
    return found[0][2] if found else None
