import numpy as np

from library import BOOTH, CENTRES, FAR, N, RANDOM, SWARM_AXIS, quaternion

ABOUT = "There is a light behind the wall. The cubes drift apart as it breathes, or on each kick, and it leaks out between them"
LEVEL = 0.5
LASERS = "none"
KICKS = SNARES = ""
SETTINGS = {
    "gap": 0.10,  # how far they part, as a share of their distance from the middle
    "on_hits": 0.0,  # 0: they part with the breath, 1: with each hit
    "strain": 0.0,  # shaking, for a build-up
    "low_end": 1.0,  # the gap grows from this
    "high_end": 1.0,  # to this through the clip
    "light": (1.5, 1.7, 1.9),
}


def open_(now):
    k = now.breath * (1 - now.on_hits) + now.on_hits * (0.12 + float(np.exp(-now.hit_ago * 3.2)))
    return k * (now.low_end + (now.high_end - now.low_end) * now.done ** 1.6)


def uniforms(now):
    return {"open": open_(now)}


def pose(now):
    k = open_(now)
    d = CENTRES - CENTRES[BOOTH]
    p = CENTRES + d * [1, 0, 0.8] * now.gap * k
    p[:, 1] -= 0.55 * k * np.exp(-FAR * 0.5) * RANDOM[:, 0]
    shake = now.strain * now.done ** 2 * 0.03
    p[:, 0] += shake * np.sin(now.t * 71 + RANDOM[:, 1] * 40)
    p[:, 2] = np.maximum(p[:, 2] + shake * np.sin(now.t * 83 + RANDOM[:, 2] * 40), CENTRES[:, 2] * 0.9)
    p[BOOTH] = CENTRES[BOOTH] - [0, 0.5 * k, 0]
    return p, quaternion(SWARM_AXIS, (RANDOM[:, 3] - 0.5) * 0.35 * k * (np.arange(N) != BOOTH)), np.ones(N)
