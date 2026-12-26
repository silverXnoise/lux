import numpy as np

from library import BOOTH, CENTRES, FAR, N, half_turn

ABOUT = "A spiral winds in from the edge to the big cube, and turns every cube over on its way"
SECONDS = 1.5
COLOUR = (1.3, 0.75, 1.5)


def move(x, now):
    d = CENTRES - CENTRES[BOOTH]
    turn = (np.arctan2(d[:, 2], d[:, 0]) / (2 * np.pi)) % 1
    order = (np.floor((1 - FAR / FAR.max()) * 3 + turn) + 1 - turn) / 4
    order = np.argsort(np.argsort(order)) / N
    w = np.clip((x * 1.25 - order) / 0.24, 0, 1)
    axis = np.where(np.abs(d[:, :1]) > np.abs(d[:, 2:]), [[0, 0, 1.0]], [[1.0, 0, 0]])
    return w, np.outer(np.sin(np.pi * w), [0, -0.6, 0]), axis, half_turn(w)
