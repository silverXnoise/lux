import numpy as np

from library import N, RANDOM, SIDE, UP, half_turn

ABOUT = "The cubes turn over one after another, in a wave that crosses the wall. It changes direction each time"
SECONDS = 1.0
COLOUR = (1.0, 0.95, 0.85)


def move(x, now):
    way = now.b.clip.first % 4
    order = [0.8 * SIDE + 0.2 * UP, 1 - UP, 0.8 * (1 - SIDE) + 0.2 * UP, 0.5 * (SIDE + UP)][way]
    w = np.clip((x * 1.35 - 0.92 * order - 0.04 * RANDOM[:, 0]) / 0.36, 0, 1)
    axis = np.tile([[0, 0, 1.0], [1.0, 0, 0], [0, 0, -1.0], [0.7, 0, 0.7]][way], (N, 1))
    axis /= np.linalg.norm(axis, axis=1)[:, None]
    return w, np.outer(np.sin(np.pi * w), [0, -0.45, 0]), axis, half_turn(w)
