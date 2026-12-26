import math

import numpy as np

from lasers import OWNER, _box, _front, _hash
from library import BOOTH, CENTRES, HALVES, N, quaternion, smooth

ABOUT = "On every other beat a few cubes swing right round and drop back in"


def draw(laser, now, a, b):
    step, x = divmod(now.beat / 2, 1)
    mine = np.flatnonzero((OWNER == laser) & (np.arange(N) != BOOTH))
    chosen = sorted(mine, key=lambda i: _hash(i, step))[:7]
    out = []
    for k, i in enumerate(chosen):
        s = float(smooth(x, 0.04 * k, 0.55 + 0.04 * k))
        axis = np.eye(3)[2 if _hash(i, step, 3) > 0.5 else 0]
        q = quaternion(axis[None], np.array([math.pi / 2 * s]))[0]
        lift = math.sin(math.pi * s)
        out += _box(CENTRES[i] + [0, -0.45 * lift, 0], HALVES[i], q, a if s in (0.0, 1.0) else b)
    if laser == OWNER[BOOTH]:
        out += _front(BOOTH, a)
    return out
