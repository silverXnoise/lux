import numpy as np

from library import BOOTH, CENTRES, FAR, N, quaternion

ABOUT = "The wall is a gearbox: rings of cubes round the big one, and every hit turns them a notch, each ring against the next"
LEVEL = 0.68
LASERS = "spin"
SETTINGS = {
    "notch": 0.0625,  # turns on each hit
    "seconds": 0.30,  # for one notch
    "wide": 0.62,  # metres from ring to ring
    "one": (2.0, 0.55, 0.08),
    "two": (0.10, 0.50, 1.9),
}


def ring(now):
    return np.floor(np.maximum(0, FAR - 0.7) / now.wide).astype(int)


def turned(now):
    """Notches so far, and how far through the last one it is, 0 to 1."""
    s = min(1.0, now.hit_ago / now.seconds)
    first = np.searchsorted(now.show.beats["hits"], now.clip.start - 1e-6)
    over = 1 + 1.9 * (s - 1) ** 3 + 0.9 * (s - 1) ** 2  # it goes a little too far, then locks
    return max(0, now.hits - first - 1) + over if now.hits > first else 0.0, s


def uniforms(now):
    return {"moving": 1 - turned(now)[1]}


def data(now):
    return np.column_stack([ring(now), np.zeros((N, 3))])


def pose(now):
    k = ring(now)
    a = 2 * np.pi * now.notch * turned(now)[0] * np.where(k % 2, -1, 1) / (1 + 0.35 * k)
    d = CENTRES - CENTRES[BOOTH]
    c, s = np.cos(a), np.sin(a)
    p = CENTRES[BOOTH] + np.column_stack([d[:, 0] * c - d[:, 2] * s, d[:, 1], d[:, 0] * s + d[:, 2] * c])
    p[:, 1] -= 0.30 * (k % 2) + 0.18 * (1 - turned(now)[1])
    p[BOOTH] = CENTRES[BOOTH]
    a[BOOTH] = 0
    return p, quaternion(np.tile([0, -1.0, 0], (N, 1)), a), np.ones(N)
