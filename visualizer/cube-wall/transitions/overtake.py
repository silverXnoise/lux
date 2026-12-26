import numpy as np

from library import BOOTH, CELL, CENTRES, N, SWARM_AXIS, WIDTH

ABOUT = "Rows shoot past each other, all the same way, some much faster than others, and pull in as the new picture"
SECONDS = 0.8
COLOUR = (1.7, 0.7, 0.3)


def move(x, now):
    row = np.round(CENTRES[:, 2] / CELL - 0.5).astype(int)
    r = np.random.default_rng(now.b.clip.first + 3).random(16)[row]
    s = np.clip((x - 0.30 * r) / 0.70, 0, 1)
    way = 1 if now.b.clip.first % 2 else -1
    far = WIDTH * 1.1
    gone = np.where(s < 0.5, (2 * s) ** 2.2, -((2 - 2 * s) ** 2.2)) * far * way
    m = np.column_stack([gone, -0.5 * np.sin(np.pi * s) * (0.4 + r), np.zeros(N)])
    m[BOOTH] = [0, -0.7 * np.sin(np.pi * x), 0]
    w = np.where(s < 0.5, 0.5 * (2 * s) ** 3, 1 - 0.5 * (2 - 2 * s) ** 3)
    w[BOOTH] = x
    return w, m, SWARM_AXIS, np.zeros(N)
