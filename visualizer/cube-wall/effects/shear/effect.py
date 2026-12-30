import numpy as np

from library import BOOTH, CELL, CENTRES, N, SWARM_AXIS, quaternion

ABOUT = "The wall slips along its courses. On every hit whole layers grind sideways past each other, and light shows where they rub"
LEVEL = 0.68
LASERS = "slice"
LASER_COLOURS = ((1, 0.5, 0.08), (0.2, 0.9, 0.85))
SETTINGS = {
    "slip": 0.45,  # metres
    "seconds": 0.28,  # for a slip
    "thick": 2,  # courses in a layer
    "out": 0.25,  # metres some layers stand out
    "light": (0.44, 1.02, 1.06),
    "heat": (2.2, 0.85, 0.10),
}
ROW = np.round((CENTRES[:, 2] - 0.2) / CELL).astype(int)


def layers(n, now):
    r = np.random.default_rng([int(n), 31])
    m = 14
    side = np.where(np.arange(m) % 2 == int(n) % 2, 1, -1) * r.uniform(0.35, 1.0, m)
    return side * now.slip, r.random(m) * now.out


def rub(now):
    """How far each cube has slipped, how far it stands out, and how fast its layer rubs on the ones beside it."""
    s = 1 - (1 - min(1.0, now.hit_ago / now.seconds)) ** 4
    (a, u), (b, v) = layers(now.hits - 1, now), layers(now.hits, now)
    k = (ROW + int(now.hits) % 2) // int(now.thick)  # the cuts move up and down a course
    j = (ROW + (int(now.hits) - 1) % 2) // int(now.thick)
    x, y = a[j] + (b[k] - a[j]) * s, u[j] + (v[k] - u[j]) * s
    edge = np.stack([(ROW + int(now.hits) % 2) % int(now.thick) == 0, (ROW + int(now.hits) % 2) % int(now.thick) == int(now.thick) - 1], 1)
    return x, y, edge * np.exp(-now.hit_ago * 3.2)


def data(now):
    x, y, e = rub(now)
    return np.column_stack([e, x, y])


def pose(now):
    x, y, _ = rub(now)
    free = np.arange(N) != BOOTH
    p = CENTRES.copy()
    p[:, 0] += x * free
    p[:, 1] -= y * free
    return p, quaternion(SWARM_AXIS, np.zeros(N)), np.ones(N)
