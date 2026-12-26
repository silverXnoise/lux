import numpy as np

from library import BOOTH, CELL, CENTRES, N, SWARM_AXIS, quaternion

ABOUT = "A chessboard. On each hit the other half of the cubes punches out and lights up"
LASERS = "hits"
SETTINGS = {"depth": 0.42, "one": (0.1, 0.55, 1.8), "two": (1.8, 0.12, 0.45), "size": 1}
KICKS, SNARES = "x.......x.......", "....x.......x..."


def board(size):
    k = np.floor(CENTRES[:, 0] / CELL / size + 40) + np.floor(CENTRES[:, 2] / CELL / size)
    return k.astype(int) % 2


def data(now):
    return np.column_stack([board(now.size), np.zeros((N, 3))])


def pose(now):
    on = board(now.size) == now.hits % 2
    k = 1 - np.exp(-now.hit_ago * 26) if now.hit_ago < 9 else 1.0
    p = CENTRES.copy()
    p[:, 1] -= now.depth * np.where(on, k * (0.55 + 0.45 * np.exp(-now.hit_ago * 5)), (1 - k) * 0.55)
    p[BOOTH] = CENTRES[BOOTH]
    return p, quaternion(SWARM_AXIS, np.zeros(N)), np.ones(N)
