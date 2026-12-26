import numpy as np

from library import BOOTH, CENTRES, N, SWARM_AXIS, WIDTH, CELL, quaternion

ABOUT = "Every hit drives the columns in and out like pistons. The ones in front burn, the rest stay dark"
LEVEL = 0.8  # brightness when there is no track to follow
LASERS = "hits"
LASER_COLOURS = ((1, 1, 1), (1, 0.35, 0.05))
FLASH = 0.5
KICKS = "x...x..........."
SNARES = "........x......."
SETTINGS = {
    "travel": 0.8,  # metres, from the back to the front
    "seconds": 0.16,  # how long a stroke takes
    "cold": (0.02, 0.07, 0.40), "hot": (1.7, 0.42, 0.03),  # colours at the back and in front
}
COLUMN = np.round((CENTRES[:, 0] + WIDTH / 2) / CELL).astype(int)


def stroke(turn, travel):
    """How far out each cube is after this many hits."""
    r = np.random.default_rng(int(turn) + 900)
    column = r.random(40)[COLUMN]
    out = np.where(column > 0.62, 0.55 + 0.45 * r.random(N), 0.0)
    out[BOOTH] = 0.35 * (turn % 2)
    return out * travel


def pose(now):
    x = np.clip(now.hit_ago / now.seconds, 0, 1)
    ease = 1 - (1 - x) ** 3 + 0.22 * np.sin(np.pi * x) * (x < 1)  # it overshoots, then locks
    a, b = stroke(now.hits - 1, now.travel), stroke(now.hits, now.travel)
    p = CENTRES - np.array([0, 1.0, 0]) * (a + (b - a) * ease)[:, None]
    return p, quaternion(SWARM_AXIS, np.zeros(N)), np.ones(N)
