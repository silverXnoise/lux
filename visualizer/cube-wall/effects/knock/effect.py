import numpy as np

from library import BOOTH, CENTRES, N, RANDOM, SWARM_AXIS, quaternion

ABOUT = "Something knocks on one place, again and again. Every hit drives the same cubes in a little deeper, the ones around them jump, and one hard light goes off there. Then it tries another place"
LEVEL = 0.7
LASERS = "hits"
LASER_COLOURS = ((1, 1, 1), (0.25, 0.4, 1))
SETTINGS = {
    "every": 5,  # hits in one place
    "deep": 0.75,  # metres the dent gets
    "wide": 0.75,  # metres across
    "jump": 0.5,  # metres the cubes around it jump
    "light": (1.7, 1.8, 1.95),
    "shade": (0.13, 0.21, 0.78),
}


def spot(n):
    return np.random.default_rng([int(n), 41]).uniform([-2.9, 0.9], [2.9, 3.3])


def place(now):
    """The spot, the last one, and how many hits it has had."""
    n, k = divmod(max(0, now.hits - 1), int(now.every))
    return spot(n), spot(n - 1), k + 1


def dent(now):
    a, b, k = place(now)
    f = CENTRES[:, [0, 2]]
    r, old = np.linalg.norm(f - a, axis=1), np.linalg.norm(f - b, axis=1)
    s = 1 - np.exp(-now.hit_ago * 26)
    deep = now.deep * ((1 - 0.62 ** (k - 1)) + ((1 - 0.62 ** k) - (1 - 0.62 ** (k - 1))) * s) + 0.25 * np.exp(-now.hit_ago * 9) * s
    heal = now.deep * (1 - 0.62 ** int(now.every)) * (np.exp(-now.hit_ago * 7) if k == 1 else 0)
    ring = np.exp(-((r - 0.75 - 4.6 * now.hit_ago) / 0.42) ** 2) * np.exp(-now.hit_ago * 3)
    return deep * np.exp(-(r / now.wide) ** 2) + heal * np.exp(-(old / now.wide) ** 2) - now.jump * ring * (0.5 + 0.8 * RANDOM[:, 0]), r


def uniforms(now):
    a, _, k = place(now)
    return {"at": tuple(a), "flare": float(np.exp(-now.hit_ago * 5.5)) * (0.75 + 0.1 * k)}


def pose(now):
    d, r = dent(now)
    d[BOOTH] = min(0.15, max(-0.15, d[BOOTH]))
    p = CENTRES.copy()
    p[:, 1] += d
    return p, quaternion(SWARM_AXIS, 0.5 * np.clip(-d, 0, 0.6) * (RANDOM[:, 1] - 0.5)), np.ones(N)
