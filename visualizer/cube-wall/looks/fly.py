import numpy as np

from lasers import OWNER, _box, _dim, _front
from library import BOOTH, CENTRES, HALVES, WIDTH, look

ABOUT = "Follows loose cubes through the air, then flashes each one as it locks. The outline when nothing moves"


def draw(laser, now, a, b):
    p, q, solid = now.pose()
    away = np.linalg.norm(p - CENTRES, axis=1)
    loose = [i for i in np.argsort(p[:, 1]) if solid[i] > 0.5 and away[i] > 0.05 and i % 3 == 0]
    slot = np.clip(((p[:, 0] + WIDTH / 2) / WIDTH * 4).astype(int), 0, 3)
    out = []
    for i in [i for i in loose if slot[i] == laser][:7]:
        out += _box(p[i], HALVES[i], q[i], a)
    if laser == OWNER[BOOTH] and solid[BOOTH] > 0.3:
        out += _front(BOOTH, _dim(b, solid[BOOTH]))
    # Cubes that landed within the last moment.
    before = now.before(0.35).pose()[0]
    fresh = (away < 0.05) & (np.linalg.norm(before - CENTRES, axis=1) > 0.05) & (solid > 0.5)
    for i in np.flatnonzero(fresh & (OWNER == laser))[:14]:
        out += _front(i, b)
    if not loose:
        out += look("contour").draw(laser, now, _dim(a, 0.8), b)
    return out
