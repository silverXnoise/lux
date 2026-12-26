import functools

import numpy as np

from library import BOOTH, CENTRES, HALVES, MID, N, RANDOM, SWARM_AXIS, flat, quaternion, smooth

ABOUT = "The big cube is a sun, and loose cubes circle it as planets. The rest of the wall stays dark"
LEVEL = 0.65
LASERS = "orbits"
LASER_COLOURS = ((1, 0.75, 0.35), (0.35, 0.7, 1))
SETTINGS = {
    "planets": 0.24,  # share of the cubes that fly
    "speed": 1.0,  # 2 is twice as fast
    "gather": 1.0,  # seconds to take their places
    "sun": (2.0, 0.75, 0.16),
    "world": (0.25, 0.6, 1.6),
    "collapse": 0.0,  # 1: the orbits shrink into the sun by the end
}
RINGS = [(1.35, 0.30), (2.15, -0.22), (3.05, 0.14), (3.75, -0.08)]  # metres, and how each orbit leans
SQUASH = 0.42


def ring(now, k, angle):
    """Points on orbit k."""
    r, lean = RINGS[k]
    r = r * (1 - now.collapse * float(smooth(now.done, 0.35, 1)) ** 2 * 0.96)
    x, z = r * np.cos(angle), r * np.sin(angle) * SQUASH
    c = CENTRES[BOOTH]
    y = -1.05 + 0.75 * np.sin(angle)  # the far side passes behind the sun
    return np.stack([c[0] + x * np.cos(lean) - z * np.sin(lean), c[1] + y, np.clip(c[2] + 0.35 + x * np.sin(lean) + z * np.cos(lean), 0.25, 4.4)], -1)


@functools.cache
def crew(share):
    r = np.random.default_rng(12).random(N)
    r[BOOTH] = 9
    ids = np.argsort(r)[:max(4, int(share * N))]
    return ids, np.array([(0, 1, 1, 2, 2, 2, 3, 3, 3, 3)[k % 10] for k in range(len(ids))])


def uniforms(now):
    return {"swallow": now.collapse * float(smooth(now.done, 0.35, 1))}


def data(now):
    fly = np.zeros((N, 4))
    fly[crew(now.planets)[0], 0] = 1
    return fly


def pose(now):
    p, turn = CENTRES.copy(), np.zeros(N)
    ids, on = crew(now.planets)
    k = smooth(now.t - 0.3 * now.gather * RANDOM[ids, 0], 0, 0.7 * now.gather)
    for j in range(4):
        mine = np.flatnonzero(on == j)
        a = 2 * np.pi * (np.arange(len(mine)) / len(mine) + 0.09 * RANDOM[ids[mine], 1]) + now.t * now.speed * (1.7, 1.15, 0.8, 0.6)[j] * (1 + 2.5 * now.collapse * now.done ** 2)
        to = ring(now, j, a)
        p[ids[mine]] += (to - p[ids[mine]]) * k[mine][:, None]
    turn[ids] = k * now.t * (1 + 2 * RANDOM[ids, 2])
    return p, quaternion(SWARM_AXIS, turn), np.ones(N)


def lines(now):
    a = np.linspace(0, 2 * np.pi, 49)
    return [flat(ring(now, k, a)) for k in range(4)]
