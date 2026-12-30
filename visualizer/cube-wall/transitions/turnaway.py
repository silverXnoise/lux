import numpy as np

from library import N, RANDOM, SIDE

ABOUT = "Column after column, the cubes turn their backs. What comes round is the new picture"
SECONDS = 1.1
COLOUR = (0.5, 0.65, 1.4)


def move(x, now):
    way = 1 if now.b.clip.first % 2 else -1
    late = SIDE if way > 0 else 1 - SIDE
    s = np.clip((x - 0.48 * late - 0.06 * RANDOM[:, 0]) / 0.46, 0, 1)
    s = s * s * (3 - 2 * s)
    turn = np.pi / 2 * np.where(s < 0.5, 2 * s, 2 * s - 2) * way  # it changes over edge-on
    return s, np.outer(np.sin(np.pi * s), [0, -0.35, 0]), np.array([0, 0, 1.0]), turn
