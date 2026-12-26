import numpy as np

from library import BOOTH, CELL, CENTRES, N, SWARM_AXIS, WIDTH

ABOUT = "Rows slide out to the left and right, like drawers, and slide back with the new picture"
SECONDS = 1.0
COLOUR = (0.9, 1.0, 1.3)


def move(x, now):
    row = np.round(CENTRES[:, 2] / CELL).astype(int)
    s = np.clip((x - 0.035 * row) / 0.62, 0, 1)
    side = np.where(row % 2, 1, -1)
    away = np.where(s < 0.5, (2 * s) ** 2, -((2 - 2 * s) ** 2))  # out one side, in from the other
    away[BOOTH] = 0
    m = np.column_stack([side * away * WIDTH * 1.05, np.zeros(N), np.zeros(N)])
    m[BOOTH] = [0, -0.6 * np.sin(np.pi * s[BOOTH]), 0]
    return np.where(s < 0.5, 0.5 * (2 * s) ** 3, 1 - 0.5 * (2 - 2 * s) ** 3), m, SWARM_AXIS, np.zeros(N)
