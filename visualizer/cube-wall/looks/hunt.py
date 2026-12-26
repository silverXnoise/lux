import numpy as np

from lasers import OWNER, _dim, _front
from library import BOOTH, CENTRES, effect

ABOUT = "Marks the cubes the light has found. Goes with the hunt effect"


def draw(laser, now, a, b):
    if now.clip.name != "hunt":
        return []
    f, out = CENTRES[:, [0, 2]], []
    for s in effect("hunt").spots(now)[:int(now.lights)]:
        d = np.linalg.norm(f - s, axis=1)
        out += [x for i in np.argsort(d)[:7] if OWNER[i] == laser and i != BOOTH and d[i] < now.wide * 1.1
                for x in _front(i, _dim(a, 0.35 + 0.8 * np.exp(-now.kick_ago * 4)))]
    return out[:8]
