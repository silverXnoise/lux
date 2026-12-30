import numpy as np

from library import BOOTH, CENTRES, N, RANDOM, SIDE, UP, quaternion

ABOUT = "A light comes from one side, and every cube turns its face from it. On each hit the light tries the other side, and the whole wall turns away again, column after column"
LEVEL = 0.68
LASERS = "spin"
LASER_COLOURS = ((1, 1, 1), (0.25, 0.4, 1))
SETTINGS = {
    "turn": 0.62,  # radians
    "seconds": 0.42,  # for a cube to turn
    "late": 0.22,  # seconds from the first column to the last
    "on": 0,  # 0: every hit, 1: only the kicks, 2: only the snares
    "light": (1.05, 1.11, 1.25),
    "shade": (0.13, 0.21, 0.80),
}


def _hits(now):
    return [(now.hits, now.hit_ago), (now.kicks, now.kick_ago), (now.snares, now.snare_ago)][int(now.on)]


def yaw(now):
    n, ago = _hits(now)
    way = 1 if n % 2 else -1
    x = SIDE if way > 0 else 1 - SIDE
    s = np.clip((ago - now.late * x - 0.03 * RANDOM[:, 0]) / now.seconds, 0, 1)
    s = 1 - (1 - s) ** 3 * np.cos(s * 5)  # it goes a little too far, and comes back
    return way * now.turn * (2 * s - 1) * (0.8 + 0.4 * RANDOM[:, 1])


def uniforms(now):
    n, ago = _hits(now)
    way = 1 if n % 2 else -1
    return {"from_": way * (2 * (1 - np.exp(-ago * 7)) - 1), "fresh": float(np.exp(-ago * 3))}


def pose(now):
    a = yaw(now)
    a[BOOTH] *= 0.35
    p = CENTRES.copy()
    p[:, 1] -= (0.18 + 0.22 * RANDOM[:, 2] * np.abs(np.sin(a)) + 0.10 * UP) * (np.arange(N) != BOOTH)
    return p, quaternion(np.array([0, 0, 1.0]), a), np.ones(N)
