import math

import numpy as np

import ruin
from lasers import OWNER, _box, _dim, _front, _hash
from library import BOOTH, HALVES, raised

ABOUT = "Short threads of rain, and one stone in each quarter that lights as a drop lands on it. On an old wall it also outlines the stones that are falling"


def draw(laser, now, a, b):
    out = []
    p, q, solid = now.pose()
    if now.old:
        for i in [i for i in ruin.falling(now) if OWNER[i] == laser and solid[i] > 0.3][:5]:
            out += _box(p[i], HALVES[i], q[i], b)
    left = -3.7 + laser * 1.9
    for k in range(4):
        turn, x = divmod(now.t * (0.55 + 0.3 * _hash(k, laser, 2)) + _hash(k, laser, 6), 1)
        across, z = left + 1.8 * _hash(k, laser, turn, 4), 4.7 * (1 - x)
        out.append((raised([[across, z + 0.30], [across, max(0.05, z)]]), _dim(a, 0.34)))
    # A drop lands every half beat, on a stone that is still there.
    step, x = divmod(now.t / (now.BEAT / 2) + 0.25 * laser, 1)
    here = [i for i in np.flatnonzero((OWNER == laser) & (solid > 0.9)) if i != BOOTH and (not now.old or ruin.FALLS[i] > ruin.age(now))]
    if here:
        i = min(here, key=lambda i: _hash(i, step, 3))
        if not now.old:
            out += _front(i, _dim(b, 0.8 * math.exp(-x * 3.2)))
        else:
            out += _box(p[i], HALVES[i], q[i], _dim(b, 0.8 * math.exp(-x * 3.2)))
    return out
