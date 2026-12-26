import math

import numpy as np

from lasers import OWNER, _dim, _front, _hash
from library import BOOTH, CENTRES

ABOUT = "Outlines the few cubes that stand out furthest, and flares on each hit. Needs cubes that move"


def draw(laser, now, a, b):
    out = CENTRES[:, 1] - now.pose()[0][:, 1]
    level = 0.30 + 0.9 * math.exp(-now.hit_ago * 5)
    mine = [i for i in np.flatnonzero((OWNER == laser) & (out > 0.25)) if i != BOOTH]
    got = []
    for i in sorted(mine, key=lambda i: -out[i] - 0.3 * _hash(i, now.hits))[:7]:
        got += _front(i, _dim(b if now.snare_ago < now.kick_ago else a, level))
    return got
