import numpy as np

from lasers import _dim, _hash
from library import MID, raised

ABOUT = "Streaks that race out from the middle of the wall, faster in the brightest moments"


def draw(laser, now, a, b):
    out = []
    quick = 1.0 + 1.3 * now.done
    for k in range(9):
        run = now.t * quick * (0.7 + 0.5 * _hash(k, laser, 3)) + _hash(k, laser, 8)
        turn, x = divmod(run, 1)
        way = 2 * np.pi * (_hash(k, laser, turn) + laser) / 4
        r = 0.35 + 5.2 * x ** 2
        line = MID + np.outer(np.linspace(r, r * 1.22 + 0.12, 6), [np.cos(way), np.sin(way)])
        if abs(line[-1, 0]) < 4.2 and 0 < line[-1, 1] < 4.7:
            out.append((raised(line), _dim(a if k % 3 else b, min(1, 4 * x) * (0.45 + 0.55 * np.exp(-now.kick_ago * 5)))))
    return out
