import numpy as np

from library import CELL, CENTRES, HEIGHT, N, SWARM_AXIS, WIDTH

ABOUT = "Columns fall out of the wall, and new ones drop in from above and land one by one"
SECONDS = 1.3
COLOUR = (1.0, 0.9, 0.8)


def move(x, now):
    column = np.round((CENTRES[:, 0] + WIDTH / 2) / CELL).astype(int)
    late = np.random.default_rng(now.b.clip.first + 7).permutation(24)[column] / 24 * 0.42
    s = np.clip((x - late) / 0.55, 0, 1)
    out, back = np.clip(s / 0.5, 0, 1), np.clip((s - 0.5) / 0.5, 0, 1)
    z = np.where(s < 0.5, -HEIGHT * 1.15 * out ** 2, HEIGHT * 1.15 * (1 - back ** 2))
    return np.where(s < 0.5, 0.5 * out ** 4, 1 - 0.5 * (1 - back) ** 0.5), np.outer(z, [0, 0, 1.0]), SWARM_AXIS, np.zeros(N)
