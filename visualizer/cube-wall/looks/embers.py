import numpy as np

from lasers import OWNER, _dim, _front, _hash
from library import BOOTH

ABOUT = "A few cubes glow and fade slowly, like embers, wherever the fire is hottest. Goes with the simmer and furnace effects"


def draw(laser, now, a, b):
    get = now.clip.effect.data
    heat = np.asarray(get(now))[:, 0] if now.clip.name in ("simmer", "furnace") else None
    if heat is None:
        return []
    out = []
    for i in sorted((i for i in np.flatnonzero((OWNER == laser) & (heat > 0.25)) if i != BOOTH), key=lambda i: -heat[i] - _hash(i, 3))[:8]:
        glow = 0.5 + 0.5 * np.sin(now.t * (0.8 + 1.4 * _hash(i, 1)) + 6.3 * _hash(i, 2))
        if glow > 0.25:
            out += _front(i, _dim(a if i % 2 else b, min(1, heat[i]) * glow))
    return out
