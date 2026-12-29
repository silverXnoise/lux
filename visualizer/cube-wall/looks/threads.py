import numpy as np

from lasers import _dim
from library import WIDTH, raised

ABOUT = "Lies along the threads and trembles with them. Goes with the lament effect"


def draw(laser, now, a, b):
    if now.clip.name != "lament":
        return []
    from library import effect
    e, out = effect("lament"), []
    x = np.linspace(-WIDTH / 2 + laser * WIDTH / 4, -WIDTH / 2 + (laser + 1) * WIDTH / 4, 14)
    for k, one in enumerate(e.lines(now)):
        if k % 2 == 0 or one[3] > 0.6:
            out.append((raised(np.column_stack([x, e.at(x, one, now)])), _dim(a if k % 2 == 0 else b, 0.85 * one[3])))
    return out
