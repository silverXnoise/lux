import numpy as np

from library import BOOTH, CENTRES, FAR, N, RANDOM, SWARM_AXIS

ABOUT = "The whole wall is sucked into the big cube, then bursts out again as the new picture"
SECONDS = 1.4
COLOUR = (1.4, 0.9, 0.5)


def move(x, now):
    late = 0.25 * FAR / FAR.max()
    into = np.clip((x - 0.0 - late) / 0.45, 0, 1) ** 2
    back = 1 - np.clip((x - 0.72 - 0.10 * RANDOM[:, 0]) / 0.18, 0, 1) ** 0.6
    s = np.where(x < 0.72, into, back)
    s[BOOTH] = 0
    w = np.where(x < 0.72, 0.5 * into, 1 - 0.5 * back)
    w[BOOTH] = np.clip((x - 0.55) / 0.3, 0, 1)
    d = CENTRES[BOOTH] + (RANDOM[:, 3:] - 0.5) * 0.7 - CENTRES
    swirl = np.column_stack([-d[:, 2], np.zeros(N), d[:, 0]]) * 0.55 * (np.sin(np.pi * s) * (x < 0.72))[:, None]
    return w, d * s[:, None] + swirl - np.outer(np.sin(np.pi * s), [0, 0.6, 0]), SWARM_AXIS, s * (1 - s) * 7
