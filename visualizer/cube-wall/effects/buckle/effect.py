import numpy as np

from library import BOOTH, CENTRES, N, SIDE, UP, quaternion

ABOUT = "The wall carries too much from above, and bows. Each kick drives it further out of line and it springs part of the way back, with light in the folds"
LEVEL = 0.65
LASERS = "rim"
LASER_COLOURS = ((1, 0.55, 0.1), (0.2, 0.9, 0.85))
SETTINGS = {
    "bow": 0.25,  # metres as the clip starts
    "bow_end": 0.8,  # and as it ends
    "folds": 1.0,  # 1 is one belly, 2 an S, 3 more
    "twist": 0.8,  # how much the bend changes from side to side
    "jolt": 0.35,  # metres each kick adds
    "light": (0.46, 1.08, 1.12),
    "heat": (2.1, 0.80, 0.10),
}


def shape(now, up, side):
    k = now.bow + (now.bow_end - now.bow) * now.done ** 1.3
    kick = np.exp(-now.kick_ago * 3.2) * np.cos(now.kick_ago * 13)
    a = np.pi * now.folds * up + now.twist * np.sin(side * 5.2 + now.clip.first + 0.25 * now.t)
    return (k + now.jolt * kick) * np.sin(a), a, k + now.jolt * abs(kick)


def heat(now):
    out, _, k = shape(now, UP, SIDE)
    return np.clip(np.abs(out) / 0.8, 0, 1.0) ** 2 * (0.55 + 0.9 * np.exp(-now.kick_ago * 4))


def data(now):
    return np.column_stack([heat(now), np.zeros((N, 3))])


def pose(now):
    out, _, k = shape(now, UP, SIDE)
    d = (shape(now, UP + 0.02, SIDE)[0] - out) / (0.02 * 4.47)
    free = np.arange(N) != BOOTH
    p = CENTRES.copy()
    p[:, 1] -= (out + 0.25) * free
    p[:, 2] -= 0.10 * k * UP * free  # it gets shorter as it bends
    return p, quaternion(np.array([1.0, 0, 0]), np.arctan(d) * 0.9 * free), np.ones(N)
