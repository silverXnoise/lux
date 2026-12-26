import math

import numpy as np

from lasers import OWNER, _dim, _front, _hash
from library import BOOTH

ABOUT = "A few cubes flash on each drum hit, and nothing in between"


def draw(laser, now, a, b):
    n, ago = now.hits, now.hit_ago
    level = math.exp(-max(0.0, ago - 0.08) * 2.2)
    if level < 0.05:
        return []
    mine = [i for i in np.flatnonzero(OWNER == laser) if i != BOOTH]
    out = []
    for i in sorted(mine, key=lambda i: _hash(i, n, 13))[:8]:
        out += _front(i, _dim(a, level))
    if laser == OWNER[BOOTH]:
        out += _front(BOOTH, _dim(b, level))
    return out
