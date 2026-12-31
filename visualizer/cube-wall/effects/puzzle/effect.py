from functools import lru_cache

import numpy as np

from library import BOOTH, CENTRES, N, SWARM_AXIS, quaternion, smooth

ABOUT = "A picture in the wrong order. On every hit a few stones pull out, slide past each other and find the right place, until the whole of it is there"
LEVEL = 0.68
LASERS = "fly"
LASER_COLOURS = ((1, 0.62, 0.3), (0.35, 0.95, 0.8))
SETTINGS = {
    "first": 0.0,  # how much of it is in place as the clip starts, 0 to 1
    "last": 1.0,  # and as it ends
    "seconds": 0.42,  # for a move
    "out": 0.75,  # metres they come out to pass
    "relief": 0.30,
    "one": (1.55, 0.60, 0.22),
    "two": (0.16, 0.62, 0.54),
    "three": (1.20, 1.10, 0.92),
}


@lru_cache(maxsize=8)
def order(seed, hits, first, last):
    """Where every stone is after each hit: a list of arrays of places."""
    rng = np.random.default_rng([seed, 4])
    can = np.array([i for i in range(N) if i != BOOTH])
    at = np.arange(N)  # the place each stone is in
    loose = rng.permutation(can)[:int(round(len(can) * (1 - first)))]
    at[loose] = np.roll(at[loose], 1)
    keep = int(round(len(can) * (1 - last)))  # still out of place at the end
    todo = max(0, len(loose) - 1 - keep)
    out = [at.copy()]
    queue = list(rng.permutation(loose))
    for h in range(hits):
        many = round(todo * (h + 1) / hits) - round(todo * h / hits)
        while many > 0 and queue:
            i = queue.pop()
            if at[i] == i:
                continue
            other = int(np.flatnonzero(at == i)[0])
            at[other], at[i] = at[i], i
            many -= 1
        out.append(at.copy())
    return out


def state(now):
    """(places before the last hit, places after, how far between)."""
    all_ = now.show.beats["hits"]
    lo = int(np.searchsorted(all_, now.clip.start - 1e-6))
    hi = int(np.searchsorted(all_, now.clip.start + now.span - 1e-6))
    steps = order(now.clip.first, max(1, hi - lo), now.first, now.last)
    k = max(0, min(now.hits - lo, len(steps) - 1))
    return steps[max(0, k - 1)], steps[k], float(smooth(now.hit_ago, 0, now.seconds)) if k else 1.0


def pose(now):
    a, b, s = state(now)
    p = CENTRES[a] * (1 - s) + CENTRES[b] * s
    moving = a != b
    side = np.where(np.arange(N) % 2, 1.0, 0.55)
    p[:, 1] -= now.out * np.sin(np.pi * s) * moving * side
    home = np.where(b == np.arange(N), s if s < 1 else 1.0, 0.0) if s < 1 else (b == np.arange(N)).astype(float)
    p[:, 1] -= now.relief * (1 - np.where(moving, home, (b == np.arange(N)))) * (np.arange(N) != BOOTH)
    return p, quaternion(SWARM_AXIS, np.zeros(N)), np.ones(N)


def data(now):
    a, b, s = state(now)
    own = np.arange(N)
    return np.column_stack([b == own, (a != b) * np.sin(np.pi * s), np.full(N, s), own])
