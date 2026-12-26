import math

import numpy as np

from lasers import OWNER, _dim, _front, _hash
from library import BOOTH

ABOUT = "New cubes light up on each beat; the big one breathes"


def draw(laser, now, a, b):
    step, x = divmod(now.show_bar * 4, 1)
    mine = [i for i in np.flatnonzero(OWNER == laser) if i != BOOTH]
    out = []
    for back, level in ((0, 1.0), (1, 0.35 * (1 - x))):
        for i in sorted(mine, key=lambda i: _hash(i, step - back, 9))[:6]:
            out += _front(i, _dim(a if back == 0 else b, level))
    if laser == OWNER[BOOTH]:
        out += _front(BOOTH, _dim(b, 0.6 + 0.4 * math.sin(2 * math.pi * now.show_bar)))
    return out
