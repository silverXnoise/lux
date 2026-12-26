import numpy as np

from lasers import OWNER, _front, _hash
from library import CENTRES

ABOUT = "Cubes draw themselves, one stroke at a time, like a plotter"


def draw(laser, now, a, b):
    step, x = divmod(now.show_bar, 1)
    mine = [i for i in np.flatnonzero(OWNER == laser)]
    chosen = sorted(mine, key=lambda i: _hash(i, step, 5))[:12]
    chosen.sort(key=lambda i: CENTRES[i][2] + 0.3 * CENTRES[i][0])
    out = []
    for k, i in enumerate(chosen):
        part = float(np.clip((x - 0.045 * k) / 0.16, 0, 1))
        if part > 0.02 and x < 0.97:
            out += _front(i, a if part < 1 else b, part)
    return out
