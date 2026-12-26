import numpy as np

from library import BOOTH, CENTRES, FAR, N, RANDOM, SWARM_AXIS, UP, quaternion

ABOUT = "A fire simmers inside the wall. The stone is a dark crust with embers glowing under it, brighter with every breath, and the gaps between the cubes burn"
LEVEL = 0.55
LASERS = "embers"
LASER_COLOURS = ((1, 0.12, 0.02), (0.6, 0.04, 0.01))
KICKS = SNARES = ""
SETTINGS = {
    "low_end": 0.5,  # how hot it is as the clip starts, 0 to 1.2
    "high_end": 0.8,  # and as it ends
    "from_floor": 0.0,  # 0: the heat is round the big cube, 1: it rises from the floor
    "swell": 0.16,  # metres the cubes heave as it breathes
    "drifting": 0.5,  # 0 to 1: embers that drift up
    "ember": (1.7, 0.30, 0.04),
    "white": (2.0, 1.0, 0.30),  # where it is hottest
}


def warmth(now):
    """0 to 1 for each cube."""
    heat = (now.low_end + (now.high_end - now.low_end) * now.done) * (0.72 + 0.28 * now.breath + 0.22 * float(np.exp(-now.kick_ago * 3.5)))
    middle, floor = np.exp(-(FAR * 0.42) ** 2), np.exp(-(UP * 1.7) ** 2)
    return heat, np.clip(heat * (middle * (1 - now.from_floor) + floor * now.from_floor) * (0.75 + 0.5 * RANDOM[:, 0]), 0, 1.3)


def uniforms(now):
    return {"heat": warmth(now)[0]}


def data(now):
    return np.column_stack([warmth(now)[1], np.zeros((N, 3))])


def pose(now):
    w = warmth(now)[1]
    p = CENTRES.copy()
    p[:, 1] -= now.swell * w * (1 + np.sin(now.t * 1.3 + RANDOM[:, 1] * 6.3)) * (np.arange(N) != BOOTH)
    return p, quaternion(SWARM_AXIS, 0.10 * w * (RANDOM[:, 2] - 0.5) * (np.arange(N) != BOOTH)), np.ones(N)
