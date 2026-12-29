import numpy as np

from library import BOOTH, CENTRES, N, UP, quaternion

ABOUT = "Long folds of thin light hang down the wall and drift, like cloth in slow air. The stones rise and turn with the folds"
LEVEL = 0.55
LASERS = "none"
KICKS, SNARES = "x...............", ""
SETTINGS = {
    "speed": 0.5,
    "deep": 0.40,  # metres the folds stand out
    "narrow": 1.0,  # higher: more folds, closer together
    "sway": 0.5,  # metres the hem moves
    "light": (1.15, 1.2, 1.3),
    "under": (0.40, 0.25, 0.58),
}


def fold(x, z, now):
    """The folds, about -1 to 1. The same as in picture.glsl."""
    t = now.t * now.speed + now.clip.start % 53
    x = x + now.sway * (1 - z / 4.47) * np.sin(0.7 * t + 0.5 * x)
    k = now.narrow
    return 0.55 * np.sin(k * 2.3 * x + 0.8 * t + 1.1 * np.sin(k * 0.9 * x - 0.5 * t)) + 0.45 * np.sin(k * 4.1 * x - 0.6 * t + 0.35 * z)


def uniforms(now):
    return {"other": now.clip.start % 53}


def pose(now):
    x, z = CENTRES[:, 0], CENTRES[:, 2]
    f, e = fold(x, z, now), 0.05
    slope = (fold(x + e, z, now) - f) / e
    p, free = CENTRES.copy(), np.arange(N) != BOOTH
    p[:, 1] -= now.deep * (0.5 + 0.5 * f) * (1.1 - 0.35 * UP) * free
    return p, quaternion(np.tile([0, 0, 1.0], (N, 1)), -0.55 * np.arctan(slope * now.deep) * free), np.ones(N)
