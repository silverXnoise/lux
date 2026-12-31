import numpy as np

from lasers import _dim
from library import HEIGHT, WIDTH, effect

ABOUT = "Draws the stars that the notes have lit, with their eight points. Goes with the lattice effect"
A = 0.335
STAR = []
for _k in range(8):  # its points, and the corners between them
    _a = np.pi / 4 * _k
    STAR += [(A * 1.41421 * np.cos(_a), A * 1.41421 * np.sin(_a)), (A * 1.0824 * np.cos(_a + np.pi / 8), A * 1.0824 * np.sin(_a + np.pi / 8))]
STAR = np.array(STAR + STAR[:1])


def draw(laser, now, a, b):
    if now.clip.name != "lattice":
        return []
    e, out = effect("lattice"), []
    lo, hi = -WIDTH / 2 + laser * WIDTH / 4, -WIDTH / 2 + (laser + 1) * WIDTH / 4
    x, z, size, turn = e.lamp(now)
    c, s = np.cos(turn), np.sin(turn)
    back = np.array([[c, s], [-s, c]])  # undoes the turn of the picture
    for col, row, level in e.lit(now):
        q = (np.array([col, row]) + STAR - np.array([x, z]) * 0.42 / size) * size
        p = q @ back + [x, z]
        if level < 0.06 or not lo <= p[:, 0].mean() < hi or np.abs(p[:, 0]).max() > WIDTH / 2 or p[:, 1].min() < 0 or p[:, 1].max() > HEIGHT:
            continue
        out.append((np.column_stack([p[:, 0], np.full(len(p), -0.3), p[:, 1]]), _dim(a if (col + row) % 2 else b, level)))
    return out[-3:]
