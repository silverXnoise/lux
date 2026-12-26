import numpy as np

from library import BOOTH, CENTRES, N, SWARM_AXIS, quaternion

ABOUT = "The wall is a few huge blocks. Every hit drives one or two of them out, heavy and slow to stop, and red light spills from the gaps"
LEVEL = 0.7
LASERS = "rim"
SETTINGS = {
    "blocks": 9,
    "travel": 1.0,  # metres
    "seconds": 0.30,  # for a move
    "gap_light": (1.9, 0.10, 0.03),
    "light": (1.5, 1.7, 1.9),
}


def block(now):
    """Which block each cube is part of."""
    r = np.random.default_rng(now.clip.first + 3)
    spots = np.column_stack([np.linspace(-3.4, 3.4, int(now.blocks))[r.permutation(int(now.blocks))], r.random(int(now.blocks)) * 3.6 + 0.3])
    d = np.maximum(np.abs(CENTRES[:, None, 0] - spots[:, 0]), np.abs(CENTRES[:, None, 2] - spots[:, 1]))  # square blocks
    return d.argmin(1)


def stands(n, now):
    r = np.random.default_rng(int(n) + 70).random(int(now.blocks))
    return np.where(r > 0.6, 0.45 + 0.55 * (r - 0.6) / 0.4, 0.0)


def pose(now):
    s = min(1.0, now.hit_ago / now.seconds)
    s = 1 - (1 - s) ** 4
    a, b = stands(now.hits - 1, now), stands(now.hits, now)
    p = CENTRES.copy()
    p[:, 1] -= now.travel * (a + (b - a) * s)[block(now)]
    return p, quaternion(SWARM_AXIS, np.zeros(N)), np.ones(N)
