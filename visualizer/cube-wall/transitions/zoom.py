import numpy as np

from library import BOOTH, CENTRES, FAR, N, RANDOM, SWARM_AXIS

ABOUT = "A crash zoom: the wall rushes at the audience and past them, and the next one arrives from far behind"
SECONDS = 0.8
COLOUR = (1.3, 1.3, 1.5)


def move(x, now):
    s = np.clip((x - 0.12 * RANDOM[:, 0] * (1 - x)) / 1.0, 0, 1)
    out, back = np.clip(s / 0.5, 0, 1) ** 2.4, (1 - np.clip((s - 0.5) / 0.5, 0, 1)) ** 2.4
    d = (CENTRES - CENTRES[BOOTH]) * [1, 0, 1]
    m = np.where(s[:, None] < 0.5, d * out[:, None] * 1.6 - np.outer(out, [0, 2.6, 0]), -d * back[:, None] * 0.85 + np.outer(back, [0, 1.6, 0]))
    return np.where(s < 0.5, 0.5 * out, 1 - 0.5 * back), m, SWARM_AXIS, np.where(s < 0.5, out, back) * 0.6 * (RANDOM[:, 1] - 0.5) * (FAR > 0.1)
