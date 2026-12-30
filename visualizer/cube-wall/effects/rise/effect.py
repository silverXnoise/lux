import numpy as np

from library import BOOTH, CELL, CENTRES, HEIGHT, N, SWARM_AXIS, WIDTH, quaternion

ABOUT = "Out of the dark, the wall stands up as towers. Column by column the cubes come forward from the floor up, one storey on each sixteenth, and each new one carries a light. For a build-up"
LEVEL = 0.66
LASERS = "marks"
LASER_COLOURS = ((1, 0.82, 0.55), (0.5, 0.65, 1))
SETTINGS = {
    "first": 0.0,  # how much of it stands when the clip starts, 0 to 1
    "last": 1.0,  # and when it ends
    "out": 0.75,  # metres the tallest stand out
    "light": (0.24, 0.33, 0.56),
    "work": (1.9, 0.95, 0.30),
}
COL = np.clip(((CENTRES[:, 0] + WIDTH / 2) / CELL).astype(int), 0, 18)
_rng = np.random.default_rng(1927)
START, FAST, NEAR = 0.45 * _rng.random(19), 0.75 + 0.5 * _rng.random(19), 0.35 + 0.65 * _rng.random(19)


def grown(now):
    """How far out every cube is, 0 to 1, and how new that is."""
    x = now.bar * 16
    k = np.floor(x)
    x = (k + min(1.0, (x - k) / 0.55)) / (now.bars * 16)
    x = now.first + (now.last - now.first) * x
    tall = np.clip((x - START[COL]) / (1 - START[COL]), 0, 1) * 1.12 * HEIGHT
    f = np.clip((tall - CENTRES[:, 2] + 0.5 * CELL) / CELL, 0, 1)
    new = np.exp(-np.maximum(tall - CENTRES[:, 2], 0) / 0.45) * f * (x < 0.999)
    f[BOOTH] = new[BOOTH] = 0
    return f, new


def data(now):
    return np.column_stack([*grown(now), np.zeros((N, 2))])


def pose(now):
    f, _ = grown(now)
    p = CENTRES.copy()
    p[:, 1] -= now.out * NEAR[COL] * f * f * (3 - 2 * f) * (1 + 0.15 * np.exp(-now.kick_ago * 6)) - 0.12 * (1 - f)
    p[BOOTH] = CENTRES[BOOTH]
    return p, quaternion(SWARM_AXIS, np.zeros(N)), np.ones(N)


def marks(now):
    _, new = grown(now)
    return [(int(i), float(new[i])) for i in np.argsort(-new)[:14]]
