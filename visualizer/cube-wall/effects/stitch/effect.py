from functools import lru_cache

import numpy as np

from library import BOOTH, CENTRES, HEIGHT, N, SWARM_AXIS, WIDTH, quaternion

ABOUT = "A bright thread sews the wall together. The needle dips in and out between the stones, and on every kick the thread is pulled tight and draws them in"
LEVEL = 0.66
LASERS = "stitch"
LASER_COLOURS = ((1, 0.72, 0.42), (0.35, 0.95, 0.8))
SETTINGS = {
    "threads": 2,  # 1 to 3
    "bars_each": 4.0,  # how long the needle takes to cross the wall
    "first": 0.0,  # how much is sewn already as the clip starts, in crossings
    "loops": 1.0,  # how far the thread swings up and down
    "tug": 0.22,  # metres
    "one": (1.75, 0.95, 0.42),
    "two": (0.22, 0.85, 0.70),
    "cloth": (0.17, 0.12, 0.13),
}
POINTS = 80


@lru_cache(maxsize=16)
def path(seed, thread, loops):
    """(x, z) of a thread, and how far along each point is in metres."""
    r = np.random.default_rng([seed, thread, 21])
    u = np.linspace(0, 1, POINTS)
    if thread % 2:
        u = u[::-1]
    x = (u - 0.5) * (WIDTH + 0.5) + 0.30 * np.sin(u * 2 * np.pi * r.integers(4, 7) + r.random() * 6)
    z = HEIGHT * (0.30 + 0.38 * r.random()) + loops * (0.95 * np.sin(u * 2 * np.pi * (1.3 + r.random()) + 6 * r.random()) + 0.35 * np.sin(u * 2 * np.pi * (3.6 + r.random()) + 6 * r.random()))
    q = np.column_stack([x, np.clip(z, 0.25, HEIGHT - 0.25)])
    return q, np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])


def sewn(now, thread):
    """How far along the needle is, 0 to 1 and on."""
    return now.first + now.bar / now.bars_each * (1 - 0.18 * thread)


def data(now):
    out = []
    for k in range(int(now.threads)):
        q, s = path(now.clip.first, k, now.loops)
        out.append(np.column_stack([q, s, np.full(POINTS, min(1.0, sewn(now, k)) * s[-1])]))
    return np.concatenate(out)


def pose(now):
    p = CENTRES.copy()
    tight = now.tug * np.exp(-now.kick_ago * 5) * min(1.0, now.kick_ago / 0.03)
    for k in range(int(now.threads)):
        q, s = path(now.clip.first, k, now.loops)
        done = s <= min(1.0, sewn(now, k)) * s[-1]
        if not done.any():
            continue
        d = p[:, None, [0, 2]] - q[None, done]
        far = np.linalg.norm(d, axis=2)
        j = far.argmin(1)
        near = np.exp(-(far.min(1) / 0.55) ** 2)
        near[BOOTH] = 0
        p[:, [0, 2]] -= d[np.arange(N), j] * (0.6 * tight * near)[:, None]
        p[:, 1] += tight * near * 1.2 - 0.10 * near
        tip = q[done][-1]
        lift = np.exp(-(np.linalg.norm(CENTRES[:, [0, 2]] - tip, axis=1) / 0.42) ** 2) * (np.arange(N) != BOOTH) * (sewn(now, k) < 1)
        p[:, 1] -= 0.42 * lift
    return p, quaternion(SWARM_AXIS, np.zeros(N)), np.ones(N)
