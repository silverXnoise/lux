import numpy as np

from lasers import _dim
from library import WIDTH, effect

ABOUT = "The shuttle: a short bright line that runs across the row it is making, with the thread behind it. Goes with the weave effect"


def draw(laser, now, a, b):
    if now.clip.name != "weave":
        return []
    lo, hi = -WIDTH / 2 + laser * WIDTH / 4, -WIDTH / 2 + (laser + 1) * WIDTH / 4
    e = effect("weave")
    x, z = e.shuttle(now)
    way = 1 if int(e.scene(now)[2]) % 2 else -1
    out = []
    for p, q, colour in ((x, x - 0.45 * way, a), (x - 0.5 * way, -way * WIDTH / 2, _dim(b, 0.45))):
        u, v = max(lo, min(p, q)), min(hi, max(p, q))
        if v - u > 0.03 and (p - q) * way > 0:
            out.append((np.array([[u, -0.5, z], [v, -0.5, z]]), colour))
    return out
