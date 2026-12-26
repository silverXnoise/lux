import numpy as np

from lasers import OWNER, _dim, _front, _hash
from library import BOOTH, CELL, CENTRES, smooth

ABOUT = "Threads from cube to cube that grow, hold and let go"


def draw(laser, now, a, b):
    step, x = divmod(now.show_bar, 1)
    mine = [i for i in np.flatnonzero(OWNER == laser) if i != BOOTH]
    order = sorted(mine, key=lambda i: _hash(i, step, 11))[:10]
    path = [order.pop(0)]
    while order:
        order.sort(key=lambda i: np.linalg.norm(CENTRES[i] - CENTRES[path[-1]]))
        path.append(order.pop(0))
    pts = CENTRES[path] + [0, -CELL / 2, 0]
    grown = min(1.0, x / 0.6) * (len(pts) - 1)
    n = min(int(grown), len(pts) - 2)
    line = np.vstack([pts[: n + 1], pts[n] + (pts[n + 1] - pts[n]) * (grown - n)])
    k = 1 - float(smooth(x, 0.85, 1.0))
    out = [(line, _dim(a, k))]
    for i in path[: n + 1]:
        out += _front(i, _dim(b, k * 0.8), inset=CELL * 0.36)
    return out
