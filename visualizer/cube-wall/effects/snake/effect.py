import numpy as np

from library import BOOTH, CENTRES, N, ORDER, SWARM_AXIS, quaternion

ABOUT = "A chain of cubes lights up and slithers through the wall, lifting as it goes. Several can chase each other"
LASERS = "fly"
SETTINGS = {
    "speed": 0.5,  # walls a bar
    "long": 0.13,  # how much of the wall one covers
    "heads": 2,
    "lift": 0.50,
    "one": (0.2, 1.7, 0.75),
    "two": (0.35, 0.35, 1.9),
}


def tail(now):
    """How far each cube is behind a head: 0 at the head, 1 at the end of the tail, more when it is dark."""
    at = (now.show_bar * now.speed + np.arange(int(now.heads)) / now.heads) % 1
    return ((at[:, None] - ORDER) % 1).min(0) / now.long


def data(now):
    return np.column_stack([tail(now), np.zeros((N, 3))])


def pose(now):
    d = tail(now)
    k = np.where(d < 1, np.sin(np.pi * np.clip(d * 1.1 + 0.12, 0, 1)), 0)
    p = CENTRES - np.outer(k, [0, now.lift * (0.8 + 0.4 * np.exp(-now.kick_ago * 6)), 0])
    p[BOOTH] = CENTRES[BOOTH]
    turn = np.where(d < 1, (1 - (1 - np.clip(d * 1.6, 0, 1)) ** 2) * np.pi / 2, 0)
    turn[BOOTH] = 0
    return p, quaternion(np.tile([0, 0, 1.0], (N, 1)), turn), np.ones(N)
