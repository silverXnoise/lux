import numpy as np

from lasers import _box, _dim
from library import HALVES, WIDTH

ABOUT = "Soft boxes that stay with a few floating cubes and turn with them. Needs cubes that move"


def draw(laser, now, a, b):
    p, q, solid = now.pose()
    slot = np.clip(((p[:, 0] + WIDTH / 2) / WIDTH * 4).astype(int), 0, 3)
    glow = 0.45 + 0.55 * np.exp(-now.kick_ago * 4)
    out = []
    for i in [i for i in range(len(p)) if (i * 7) % 5 == 0 and slot[i] == laser and solid[i] > 0.5][:7]:
        out += _box(p[i], HALVES[i], q[i], _dim(a if i % 2 else b, glow))
    return out
