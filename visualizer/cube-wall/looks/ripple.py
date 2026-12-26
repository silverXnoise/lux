import math

import numpy as np

from lasers import OWNER, _dim, _front, _hash
from library import BOOTH, CENTRES

_FAR = np.hypot(CENTRES[:, 0] - CENTRES[BOOTH, 0], CENTRES[:, 2] - CENTRES[BOOTH, 2])
ABOUT = "A ring of outlined cubes runs out from the big one after each kick, and the snare answers at the edges"


def draw(laser, now, a, b):
    ago = now.kick_ago
    out = []
    if laser == OWNER[BOOTH]:
        out += _front(BOOTH, _dim(a, 0.35 + math.exp(-ago * 4)))
    front = 0.9 + ago * 5.0
    near = [(abs(_FAR[i] - front), i) for i in np.flatnonzero(OWNER == laser) if i != BOOTH and abs(_FAR[i] - front) < 0.5]
    for gap, i in sorted(near)[:11]:
        out += _front(i, _dim(a if _FAR[i] < front else b, 1.15 - gap * 1.6))
    # The snare answers with cubes at the edge of the set.
    n, ago = now.snares, now.snare_ago
    if ago < 0.45:
        far = sorted(np.flatnonzero((OWNER == laser) & (_FAR > 1.6)), key=lambda i: _hash(i, n, 21))[:6]
        for i in far:
            out += _front(i, _dim(b, 1.1 - ago * 2.2))
    return out
