import numpy as np

from library import BOOTH, CENTRES, FAR, N, RANDOM, quaternion, smooth

ABOUT = "The light in the middle is shut in. From the edges inward the cubes come forward, turn their backs and lean over it, until there is only a slit left, and then nothing. For a build-up"
LEVEL = 0.68
LASERS = "rim"
LASER_COLOURS = ((1, 1, 1), (0.25, 0.4, 1))
SETTINGS = {
    "first": 0.0,  # how far shut as it starts, 0 to 1
    "last": 1.0,  # and as it ends
    "forward": 0.9,  # metres they come out
    "over": 0.5,  # metres they lean in
    "light": (1.75, 1.8, 1.9),
    "shade": (0.13, 0.21, 0.80),
}


def shut(now):
    """0 to 1 for each cube."""
    k = now.first + (now.last - now.first) * (now.done ** 1.15 + 0.02 * np.exp(-now.hit_ago * 6))
    edge = 4.6 - 4.6 * k  # metres from the middle: beyond this they have turned
    return smooth(FAR + 0.5 * (RANDOM[:, 0] - 0.5), edge - 0.1, edge + 0.9), k


def uniforms(now):
    k = shut(now)[1]
    return {"left": float(np.clip(1.08 - k, 0, 1)) * (0.8 + 0.5 * np.exp(-now.kick_ago * 5))}


def data(now):
    return np.column_stack([shut(now)[0], np.zeros((N, 3))])


def pose(now):
    s = shut(now)[0] * (np.arange(N) != BOOTH)
    d = CENTRES[BOOTH] - CENTRES
    d = d / np.maximum(np.hypot(d[:, 0], d[:, 2]), 1e-6)[:, None]
    p = CENTRES + d * [1, 0, 1] * (now.over * s * smooth(FAR, 0.4, 1.6))[:, None]
    p[:, 1] -= now.forward * s * (0.7 + 0.5 * RANDOM[:, 1]) + 0.05 * np.exp(-now.hit_ago * 6)
    axis = np.column_stack([-d[:, 2], np.zeros(N), d[:, 0]])
    axis /= np.maximum(np.linalg.norm(axis, axis=1), 1e-6)[:, None]
    return p, quaternion(axis, 1.15 * s), np.ones(N)
