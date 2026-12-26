import numpy as np

from lasers import _box, _front, _hash
from library import BOOTH, CENTRES, HALVES, N, WIDTH

ABOUT = "Boxes in the cubes that are turning, in 3D, and flashes each one as it lands"


def draw(laser, now, a, b):
    p, q, solid = now.pose()
    away = CENTRES[:, 1] - p[:, 1]
    slot = np.clip(((p[:, 0] + WIDTH / 2) / WIDTH * 4).astype(int), 0, 3)
    mine = [i for i in np.argsort(-away) if slot[i] == laser and solid[i] > 0.5 and away[i] > 0.04]
    if ((away > 0.04) & (solid > 0.5)).sum() > N * 0.5:  # they all turn: follow a third of them
        mine = [i for i in mine if i == BOOTH or _hash(i, now.hits, 41) < 0.33]
    out = []
    for i in mine[:7]:
        out += _box(p[i], HALVES[i], q[i], a)
    before = CENTRES[:, 1] - now.before(0.2).pose()[0][:, 1]
    for i in np.flatnonzero((away <= 0.04) & (before > 0.04) & (solid > 0.3) & (slot == laser))[:max(0, 9 - len(mine))]:
        out += _front(i, b)
    return out
