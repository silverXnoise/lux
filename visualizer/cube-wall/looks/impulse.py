import numpy as np

from lasers import OWNER, _dim, _front
from library import WIDTH, effect

ABOUT = "Rides on the tips of the impulses, and rings the cubes at both ends. Goes with the impulse effect"


def draw(laser, now, a, b):
    e = effect("impulse")
    if now.clip.name != "impulse":
        return []
    out = []
    for (p, _, _), ago in e.live(now)[-4:]:
        when = ago - np.linspace(0, now.seconds, len(p))
        lit = np.flatnonzero((when > -now.seconds / len(p)) & (when < 0.7 * now.trail))
        for i in lit[:-1]:
            if int(np.clip((p[i, 0] + WIDTH / 2) / WIDTH * 4, 0, 3)) == laser:
                out.append((p[[i, i + 1]] - [0, 0.0, 0.014], _dim(a, 1 - 0.8 * max(0, when[i]) / (0.7 * now.trail))))
    for cube, level in e.flares(now):
        if OWNER[cube] == laser:
            out += _front(cube, _dim(b, level))
    return out
