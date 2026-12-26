import numpy as np

from library import BOOTH, CENTRES, N, SWARM_AXIS, quaternion

ABOUT = "Cubes open like furnace doors. Each has a fire inside, with real depth, and every hit opens others. The rest of the wall is lit only by what they give off"
LEVEL = 0.65
LASERS = "embers"
LASER_COLOURS = ((1, 0.12, 0.02), (0.6, 0.04, 0.01))
SETTINGS = {
    "share": 0.16,  # of the cubes that are open at once
    "big": 1,  # 1: the big cube burns too
    "seconds": 0.5,  # for a door to open or close
    "out": 0.35,  # metres an open cube comes forward
    "ember": (1.7, 0.30, 0.04),
    "white": (2.0, 1.0, 0.30),
}


def burning(now):
    """0 shut to 1 open, for each cube."""
    def which(n):
        r = np.random.default_rng(int(max(0, n)) + 300).random(N)
        return np.where(r < now.share, 1.0, 0.0)
    s = min(1.0, now.hit_ago / now.seconds)
    s = s * s * (3 - 2 * s)
    k = which(now.hits - 1) * (1 - s) + which(now.hits) * s
    k[BOOTH] = 0.75 * now.big + 0.25 * now.big * float(np.exp(-now.kick_ago * 4))
    return k


def data(now):
    k = burning(now)
    d = np.linalg.norm(CENTRES[:, None] - CENTRES[None], axis=2)
    size = np.where(np.arange(N) == BOOTH, 2.2, 1.0)
    glow = (np.exp(-d * 2.4) * (k * size)[None] * (1 - np.eye(N))).sum(1)
    return np.column_stack([k, np.minimum(glow, 1.4), np.zeros((N, 2))])


def pose(now):
    p = CENTRES.copy()
    p[:, 1] -= now.out * burning(now) * (np.arange(N) != BOOTH)
    return p, quaternion(SWARM_AXIS, np.zeros(N)), np.ones(N)
