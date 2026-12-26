import numpy as np

from library import BOOTH, CENTRES, N, SWARM_AXIS

ABOUT = "The wall changes gear: its three parts jolt up and down past each other, clunk into neutral, and lock in as the new picture"
SECONDS = 0.55
COLOUR = (1.5, 1.2, 0.9)


def move(x, now):
    part = np.digitize(CENTRES[:, 0], [-1.25, 1.35])
    way = np.array([1.0, -1.0, 1.0])[part] * (1 if now.b.clip.first % 2 else -1)
    out = np.clip(x / 0.38, 0, 1) ** 2
    back = 1 - np.clip((x - 0.58) / 0.36, 0, 1) ** 2.5
    s = np.where(x < 0.58, out, back)
    m = np.outer(s * way, [0, 0, 1.25]) - np.outer(s, [0, 0.35, 0])
    m[BOOTH] = [0, -0.55 * s, 0]
    return np.full(N, np.interp(x, [0, 0.38, 0.58, 0.94, 1], [0, 0.45, 0.55, 0.97, 1])), m, SWARM_AXIS, np.zeros(N)
