import functools
import heapq

import numpy as np

from library import BOOTH, CELL, CENTRES, FAR, HALVES, N, SWARM_AXIS, quaternion

ABOUT = "Thin bright impulses race along the cubes' edges from one end of the wall to the other. The cubes at both ends flicker as they pass"
LEVEL = 0.5
LASERS = "impulse"
LASER_COLOURS = ((0.7, 0.95, 1), (0.2, 0.6, 1))
KICKS = SNARES = ""
NOTES = "x.......x......."  # one impulse each
SETTINGS = {
    "seconds": 1.3,  # to cross the wall
    "trail": 0.40,  # seconds the line glows behind the tip
    "wander": 5.0,  # 0 runs straight, more takes detours
    "to_middle": 0,  # 1: they run from both ends to the big cube instead
    "spark": (0.5, 1.0, 1.8),
    "fog_level": 0.38,
}
ROWS, ENDS = 116, 8  # lines, and flickering cubes, sent to the picture


@functools.cache
def _wall():
    """Every cube edge that faces the room, as a map of corners: corner -> its neighbours."""
    near, spot = {}, {}
    for i in range(N):
        n = int(round(2 * HALVES[i, 0] / CELL))
        lo = np.round((CENTRES[i] - HALVES[i])[[0, 2]] / CELL * 2) / 2
        ring = [(k, 0) for k in range(n)] + [(n, k) for k in range(n)] + [(n - k, n) for k in range(n)] + [(0, n - k) for k in range(n)]
        ring = [(float(lo[0] + a), float(lo[1] + b)) for a, b in ring]
        for a, b in zip(ring, ring[1:] + ring[:1]):
            near.setdefault(a, set()).add(b)
            near.setdefault(b, set()).add(a)
            spot.setdefault(a, CENTRES[i, 1] - HALVES[i, 1])
            spot[a] = min(spot[a], CENTRES[i, 1] - HALVES[i, 1])
    return {k: sorted(v) for k, v in near.items()}, spot


@functools.cache
def path(number, wander, to_middle):
    """(corners in metres, first cube, last cube) for one impulse."""
    near, spot = _wall()
    r = np.random.default_rng(int(number) + 40)
    corners = sorted(near)
    left, right = min(c[0] for c in corners), max(c[0] for c in corners)
    a = [c for c in corners if c[0] == (left if number % 2 else right)]
    a = a[r.integers(len(a))]
    if to_middle:
        b = (CENTRES[BOOTH, 0] + (-1 if number % 2 else 1) * HALVES[BOOTH, 0]) / CELL, (CENTRES[BOOTH, 2] - HALVES[BOOTH, 2]) / CELL + r.integers(0, 5)
        b = min(corners, key=lambda c: abs(c[0] - b[0]) + abs(c[1] - b[1]))
    else:
        b = [c for c in corners if c[0] == (right if number % 2 else left)]
        b = b[r.integers(len(b))]
    cost = {}
    best, back, queue = {a: 0.0}, {}, [(0.0, a)]
    while queue:
        d, at = heapq.heappop(queue)
        if at == b:
            break
        for to in near[at]:
            key = (min(at, to), max(at, to))
            if key not in cost:
                cost[key] = 1 + wander * r.random() ** 2
            if d + cost[key] < best.get(to, 1e9):
                best[to], back[to] = d + cost[key], at
                heapq.heappush(queue, (d + cost[key], to))
    line = [b]
    while line[-1] != a:
        line.append(back[line[-1]])
    line = np.array(line[::-1])
    ends = [int(np.argmin(np.hypot(*(CENTRES[:, [0, 2]] / CELL - e).T))) for e in (line[0], line[-1])]
    return np.column_stack([line[:, 0], [spot[tuple(c)] / CELL for c in line], line[:, 1]]) * CELL, ends[0], BOOTH if to_middle else ends[1]


def live(now):
    """The impulses on the wall now: (path, seconds since the start)."""
    all_ = now.show.beats["notes"]
    first = np.searchsorted(all_, max(now.clip.start - 1e-6, now.seconds_in - now.seconds - 3 * now.trail - 0.5))
    return [(path(k, float(now.wander), bool(now.to_middle)), now.seconds_in - all_[k]) for k in range(first, now.notes)]


def _flicker(ago, k):
    if ago < 0 or ago > 0.75:
        return 0.0
    return float(np.exp(-ago * 4) * (1 if np.sin(ago * 95 + k * 2.1) + np.sin(ago * 41 + k) > -0.3 else 0.1))


def flares(now):
    """[(cube, how bright)] at the ends."""
    out = []
    for k, ((_, a, b), ago) in enumerate(live(now)):
        out += [(a, _flicker(ago, k)), (b, 1.3 * _flicker(ago - now.seconds, k + 5))]
    return [x for x in out if x[1] > 0.02][-ENDS:]


def data(now):
    out = np.zeros((ENDS + 2 * ROWS, 4))
    out[:, 0] = -1
    for k, (cube, level) in enumerate(flares(now)):
        out[k] = cube, level, 0, 0
    k = ENDS
    for (p, _, _), ago in live(now)[::-1]:
        when = ago - np.linspace(0, now.seconds, len(p))  # seconds since the tip was at each corner
        for i in np.flatnonzero((when[:-1] > 0) & (when[1:] < 3 * now.trail)):
            if k + 1 >= len(out):
                break
            out[k], out[k + 1] = (*p[i, [0, 2]], *p[i + 1, [0, 2]]), (when[i], when[i + 1], 1, 0)
            k += 2
    out[k:, 0] = 99
    return out[:k]


def pose(now):
    p, turn = CENTRES.copy(), np.zeros(N)
    for cube, level in flares(now):
        p[cube, 1] -= 0.22 * min(1, level)
        turn[cube] = 0.10 * level * (FAR[cube] > 0.5)
    return p, quaternion(SWARM_AXIS, turn), np.ones(N)
