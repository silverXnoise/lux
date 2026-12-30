import numpy as np

from library import N, RANDOM, SIDE, SWARM_AXIS, UP

ABOUT = "The wall gives under its own weight: it sags in the middle, folds, and pushes itself up again as the new picture"
SECONDS = 1.4
COLOUR = (1.5, 0.7, 0.15)


def move(x, now):
    middle = np.sin(np.pi * SIDE)
    s = np.clip((x - 0.22 * (1 - middle) - 0.10 * RANDOM[:, 0]) / 0.68, 0, 1)
    low = np.where(s < 0.5, (2 * s) ** 2.2, 1 - np.abs(2 * s - 1) ** 0.6)  # it goes slowly, and comes back hard
    down = -low * UP * (0.9 + 1.5 * middle)
    out = -0.9 * low * np.sin(np.pi * UP) * (0.5 + RANDOM[:, 1])
    return np.where(s < 0.5, 0.5 * (2 * s) ** 4, 1 - 0.5 * (2 - 2 * s) ** 2), np.column_stack([np.zeros(N), out, down]), SWARM_AXIS, 0.9 * low * (RANDOM[:, 2] - 0.5)
