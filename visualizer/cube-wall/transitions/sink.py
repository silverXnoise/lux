import numpy as np

from library import N, RANDOM, SWARM_AXIS, UP, smooth

ABOUT = "Cubes let go at random and sink away, and the new picture floats up out of the dark. For going quiet"
SECONDS = 2.2
COLOUR = (0.12, 0.2, 0.45)


def move(x, now):
    s = np.clip((x - 0.42 * RANDOM[:, 0] - 0.1 * UP) / 0.48, 0, 1)
    down = np.where(s < 0.5, smooth(s, 0, 0.5), 1 - smooth(s, 0.5, 1))
    return s, np.column_stack([np.zeros(N), 0.9 * down, -0.5 * down]), SWARM_AXIS, 0.7 * down * (RANDOM[:, 1] - 0.5)
