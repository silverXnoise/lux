import numpy as np

from library import CENTRES, BOOTH, N, RANDOM, UP

ABOUT = "The ground gives a little: the wall drops, tilts and grinds to a stop as the new picture. Heavy, and lands on the beat"
SECONDS = 1.4
COLOUR = (0.30, 0.28, 0.26)


def move(x, now):
    w = np.clip((x * 1.3 - 0.22 * (1 - UP) - 0.08 * RANDOM[:, 0]) / 1.0, 0, 1) ** 1.6
    k = np.sin(np.pi * w) * (np.arange(N) != BOOTH)
    grind = 1 + 0.12 * np.sin(x * 60 + 9 * RANDOM[:, 1])
    drop = np.column_stack([0.10 * k * (RANDOM[:, 2] - 0.5), -0.15 * k * RANDOM[:, 3], -0.26 * k * grind * (0.6 + 0.5 * np.sin(CENTRES[:, 0] * 1.4) ** 2)])
    return w, drop, np.tile([0, 1.0, 0], (N, 1)), 0.30 * k * (RANDOM[:, 4] - 0.5)
